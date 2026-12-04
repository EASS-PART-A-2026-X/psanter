"""Who is asking: accounts and sign-ins (authentication). Which presets someone may
see and change (authorization) is decided in main.py, by owner."""

import hashlib
import os
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import Cookie, Depends, HTTPException, Response, status
from pwdlib import PasswordHash
from sqlmodel import Session

from app import db
from app.models import User, UserSession

COOKIE = "psanter_session"
SESSION_DAYS = 30
# Send the cookie over HTTPS only. Off by default, because the local stack runs on
# plain http; a deployment behind HTTPS sets it to true.
COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true"

# argon2id, the algorithm pwdlib recommends: slow and memory-hungry on purpose, so
# guessing passwords from a stolen database costs a lot.
password_hash = PasswordHash.recommended()
# Checked when a username doesn't exist, so a wrong username takes as long as a
# wrong password and the timing doesn't tell which accounts exist.
DUMMY_HASH = password_hash.hash("no account has this password")


def utcnow() -> datetime:
    return datetime.now(UTC)  # with its time zone: SQLModel refuses naive times


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_session(session: Session, user: User) -> str:
    """Store a new sign-in for `user` and return its token, for the cookie only."""
    token = secrets.token_urlsafe(32)  # 256 random bits
    session.add(
        UserSession(
            token_hash=token_hash(token),
            user_id=user.id,
            expires_at=utcnow() + timedelta(days=SESSION_DAYS),
        )
    )
    session.commit()
    return token


def set_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        COOKIE,
        token,
        max_age=SESSION_DAYS * 24 * 60 * 60,
        httponly=True,  # page JavaScript can't read it, so injected script can't steal it
        samesite="lax",  # not sent with requests that other sites start
        secure=COOKIE_SECURE,
        path="/",
    )


def clear_cookie(response: Response) -> None:
    response.delete_cookie(
        COOKIE, path="/", httponly=True, samesite="lax", secure=COOKIE_SECURE
    )


def end_session(session: Session, token: str | None) -> None:
    """Sign-out ends the sign-in on the server too: the token stops working at once."""
    row = session.get(UserSession, token_hash(token)) if token else None
    if row is not None:
        session.delete(row)
        session.commit()


SessionToken = Annotated[str | None, Cookie(alias=COOKIE)]


def current_user(session: db.SessionDep, token: SessionToken = None) -> User | None:
    """The signed-in user, or None for a guest. An unknown or expired token is a
    guest too: the page then simply shows the demo presets."""
    if not token:
        return None
    row = session.get(UserSession, token_hash(token))
    if row is None:
        return None
    if row.expires_at <= utcnow():
        session.delete(row)
        session.commit()
        return None
    return session.get(User, row.user_id)


OptionalUser = Annotated[User | None, Depends(current_user)]


def require_user(user: OptionalUser) -> User:
    # 401 means "who are you?": sign in, and try again.
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Sign in first")
    return user


UserDep = Annotated[User, Depends(require_user)]
