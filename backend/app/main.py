import json
import logging
import os
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query, Request, Response, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import InvalidRequestError
from sqlalchemy.orm.exc import StaleDataError
from sqlmodel import Session, select

from app import chords, db
from app.ai_client import AIClientDep, AIServiceBadOutput, AIServiceUnavailable
from app.models import (
    ChordMap,
    ChordMapQuery,
    Preset,
    PresetCreate,
    PresetPublic,
    PresetUpdate,
    SuggestRequest,
)
from app.seed import seed_if_empty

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
        seed_if_empty(session)
    yield
    db.engine.dispose()


app = FastAPI(title="Psanter API", lifespan=lifespan)

# The frontend's JavaScript calls this API from the browser, and a browser only hands
# over a reply that names the page's origin. This is not a login: curl ignores it.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_ORIGIN],
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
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


def get_or_404(session: Session, preset_id: int) -> Preset:
    # An id too big for SQLite can't exist, and asking for it would crash.
    in_range = abs(preset_id) <= SQLITE_INT_MAX
    preset = session.get(Preset, preset_id) if in_range else None
    if preset is None:
        raise not_found()
    return preset


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/presets", response_model=list[PresetPublic])
def list_presets(
    session: db.SessionDep,
    offset: Annotated[int, Query(ge=0, le=SQLITE_INT_MAX)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[Preset]:
    query = select(Preset).order_by(Preset.id).offset(offset).limit(limit)
    return list(session.exec(query).all())


@app.post("/presets", response_model=PresetPublic, status_code=status.HTTP_201_CREATED)
def create_preset(body: PresetCreate, session: db.SessionDep) -> Preset:
    return save(session, Preset.model_validate(body))


@app.post("/presets/suggest")
def suggest_preset(body: SuggestRequest, ai: AIClientDep) -> PresetCreate:
    # Nothing is saved: the page fills its add form with the suggestion, and the
    # user decides whether to keep it (POST /presets). So no database session here.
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
def get_preset(preset_id: int, session: db.SessionDep) -> Preset:
    return get_or_404(session, preset_id)


@app.patch("/presets/{preset_id}", response_model=PresetPublic)
def update_preset(preset_id: int, body: PresetUpdate, session: db.SessionDep) -> Preset:
    preset = get_or_404(session, preset_id)
    # Only fields the client sent; null means "leave unchanged".
    preset.sqlmodel_update(body.model_dump(exclude_unset=True, exclude_none=True))
    try:
        return save(session, preset)
    except ROW_DELETED_MEANWHILE:
        raise not_found() from None


@app.delete("/presets/{preset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_preset(preset_id: int, session: db.SessionDep) -> None:
    session.delete(get_or_404(session, preset_id))
    session.commit()


@app.get("/chord-map")
def get_chord_map(query: Annotated[ChordMapQuery, Query()]) -> ChordMap:
    # Worked out from the four values alone, so it also answers for a preset that
    # is not saved yet. Nothing is read from or written to the database.
    return chords.chord_map(query.mode, query.key, query.density, query.spread)
