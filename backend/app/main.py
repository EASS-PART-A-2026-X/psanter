import json
import logging
import math
import os
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query, Request, Response, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import IntegrityError, InvalidRequestError
from sqlalchemy.orm.exc import StaleDataError
from sqlmodel import Session, select

from app import auth, chords, db
from app.ai_client import AIClientDep, AIServiceBadOutput, AIServiceUnavailable
from app.models import (
    Account,
    ChordMap,
    ChordMapQuery,
    Credentials,
    Preset,
    PresetCreate,
    PresetPublic,
    PresetUpdate,
    SuggestedPreset,
    SuggestRequest,
    User,
    UserSession,
)
from app.seed import (
    IN_SEED_ORDER,
    copies_of_the_demos,
    seed_the_demos,
    update_the_demos,
)

SQLITE_INT_MAX = 2**63 - 1  # past this, SQLite raises OverflowError
# What SQLAlchemy raises when another request deletes a row while we are writing it.
ROW_DELETED_MEANWHILE = (StaleDataError, InvalidRequestError)
# The one web page whose JavaScript may read our replies: scheme + host + port.
FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.create_db_and_tables()
    with Session(db.engine) as session:
        seed_the_demos(session)
        update_the_demos(session)
    yield
    db.engine.dispose()


app = FastAPI(title="Psanter API", lifespan=lifespan)

# The frontend's JavaScript calls this API from the browser, and a browser only hands
# over a reply that names the page's origin. This is not a login: curl ignores it.
# allow_credentials lets that one page send the sign-in cookie along (in development,
# where the page and the API are on different ports).
app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_ORIGIN],
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_credentials=True,
    # A browser hides most reply headers from another origin's JavaScript. The page
    # reads this one to say how long to wait after too many sign-ins.
    expose_headers=["Retry-After"],
)


@app.exception_handler(RequestValidationError)
async def validation_error(_: Request, exc: RequestValidationError) -> Response:
    # Python's JSON parser accepts NaN, Infinity and lone surrogates. FastAPI's own
    # handler echoes the bad value back, which can't be sent as JSON: a 500, not a 422.
    errors = [{k: v for k, v in e.items() if k != "input"} for e in exc.errors()]
    return Response(
        json.dumps({"detail": jsonable_encoder(errors)}),
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        media_type="application/json",
    )


def save(session: Session, preset: Preset) -> Preset:
    session.add(preset)
    session.commit()
    session.refresh(preset)
    return preset


def not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, detail="Preset not found")


def owner_id(user: User | None) -> int | None:
    """The one rule for who sees which presets: a guest sees the demo presets (no
    owner), and an account sees exactly its own."""
    return user.id if user else None


def get_or_404(session: Session, preset_id: int, user: User | None) -> Preset:
    # An id too big for SQLite can't exist, and asking for it would crash.
    in_range = abs(preset_id) <= SQLITE_INT_MAX
    preset = session.get(Preset, preset_id) if in_range else None
    # Someone else's preset is "not found", not "forbidden": a 403 would tell a
    # stranger that the id exists.
    if preset is None or preset.owner_id != owner_id(user):
        raise not_found()
    return preset


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


# --- accounts ---------------------------------------------------------------------
@app.post("/auth/register", status_code=status.HTTP_201_CREATED)
def register(body: Credentials, session: db.SessionDep, response: Response) -> Account:
    user = User(
        username=body.username.lower(),  # "Yam" and "yam" are the same account
        password_hash=auth.password_hash.hash(body.password),
    )
    session.add(user)
    try:
        session.flush()  # the unique username is checked here, and the id is set
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status.HTTP_409_CONFLICT, detail="That username is taken"
        ) from None
    session.add_all(copies_of_the_demos(user.id))
    token = auth.create_session(session, user)  # commits the account, all at once
    auth.set_cookie(response, token)
    return Account(username=user.username)


@app.post("/auth/login")
def login(body: Credentials, session: db.SessionDep, response: Response) -> Account:
    username = body.username.lower()
    # 5 sign-ins per username in 15 minutes: at most 480 password guesses a day,
    # instead of as many as the server can check. It counts usernames that don't
    # exist the same way, so a 429 doesn't tell which ones do.
    wait_s = auth.SIGN_IN_LIMIT.attempt(username)
    if wait_s > 0:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many sign-ins for this username",
            headers={"Retry-After": str(math.ceil(wait_s))},  # in seconds
        )
    query = select(User).where(User.username == username)
    user = session.exec(query).first()
    stored = user.password_hash if user else auth.DUMMY_HASH
    # One message for both mistakes: it must not tell which usernames exist.
    if not auth.password_hash.verify(body.password, stored) or user is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, detail="Wrong username or password"
        )
    auth.SIGN_IN_LIMIT.forget(username)
    auth.set_cookie(response, auth.create_session(session, user))
    return Account(username=user.username)


@app.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    session: db.SessionDep, response: Response, token: auth.SessionToken = None
) -> None:
    auth.end_session(session, token)
    auth.clear_cookie(response)


@app.get("/auth/me")
def me(user: auth.UserDep) -> Account:
    return Account(username=user.username)


@app.delete("/auth/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(
    user: auth.UserDep, session: db.SessionDep, response: Response
) -> None:
    """The account, its presets and every sign-in: nothing of it is kept."""
    for preset in session.exec(select(Preset).where(Preset.owner_id == user.id)):
        session.delete(preset)
    for sign_in in session.exec(
        select(UserSession).where(UserSession.user_id == user.id)
    ):
        session.delete(sign_in)
    session.delete(user)
    session.commit()
    auth.clear_cookie(response)


# --- presets: everyone reads their own list; only an account writes ----------------
@app.get("/presets", response_model=list[PresetPublic])
def list_presets(
    session: db.SessionDep,
    user: auth.OptionalUser,
    offset: Annotated[int, Query(ge=0, le=SQLITE_INT_MAX)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[Preset]:
    # A guest sees the demo presets in their order in the code; an account sees its
    # own in the order they were made. The page opens on the first.
    order = (IN_SEED_ORDER, Preset.id) if user is None else (Preset.id,)
    query = (
        select(Preset)
        .where(Preset.owner_id == owner_id(user))
        .order_by(*order)
        .offset(offset)
        .limit(limit)
    )
    return list(session.exec(query).all())


@app.post("/presets", response_model=PresetPublic, status_code=status.HTTP_201_CREATED)
def create_preset(
    body: PresetCreate, session: db.SessionDep, user: auth.UserDep
) -> Preset:
    return save(session, Preset.model_validate(body, update={"owner_id": user.id}))


@app.post("/presets/suggest")
def suggest_preset(
    body: SuggestRequest, ai: AIClientDep, user: auth.UserDep
) -> SuggestedPreset:
    # Signed-in users only: on a public site, a stranger must not spend the model's
    # budget. Nothing is saved: the page puts the suggestion on the table with the
    # player's own instrument, and the player decides whether to keep it.
    try:
        return ai.suggest_preset(body.description)
    # The cause goes to our log. The reply says only what the user can act on: an
    # error's own text could show internal addresses.
    except AIServiceUnavailable as exc:
        logger.warning("Ask AI failed: %s", exc)
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, detail="AI service unavailable"
        ) from exc
    except AIServiceBadOutput as exc:
        logger.warning("Ask AI failed: %s", exc)
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY, detail="AI service returned invalid output"
        ) from exc


@app.get("/presets/{preset_id}", response_model=PresetPublic)
def get_preset(
    preset_id: int, session: db.SessionDep, user: auth.OptionalUser
) -> Preset:
    return get_or_404(session, preset_id, user)


@app.patch("/presets/{preset_id}", response_model=PresetPublic)
def update_preset(
    preset_id: int, body: PresetUpdate, session: db.SessionDep, user: auth.UserDep
) -> Preset:
    preset = get_or_404(session, preset_id, user)
    # Only fields the client sent; null means "leave unchanged".
    preset.sqlmodel_update(body.model_dump(exclude_unset=True, exclude_none=True))
    try:
        return save(session, preset)
    except ROW_DELETED_MEANWHILE:
        raise not_found() from None


@app.delete("/presets/{preset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_preset(preset_id: int, session: db.SessionDep, user: auth.UserDep) -> None:
    session.delete(get_or_404(session, preset_id, user))
    session.commit()


@app.get("/chord-map")
def get_chord_map(query: Annotated[ChordMapQuery, Query()]) -> ChordMap:
    # Worked out from the four values alone, so it also answers for a preset that
    # is not saved yet. Nothing is read from or written to the database.
    return chords.chord_map(query.mode, query.key, query.density, query.spread)
