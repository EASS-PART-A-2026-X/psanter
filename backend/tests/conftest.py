from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine
from sqlmodel.pool import StaticPool

from app import auth
from app.db import get_session
from app.main import app
from app.models import User


@pytest.fixture(autouse=True)
def fresh_sign_in_limit(monkeypatch):
    """No sign-ins counted yet, as after a restart: one test's wrong passwords must
    never refuse another test's sign-in."""
    monkeypatch.setattr(auth, "SIGN_IN_LIMIT", auth.SignInLimit())


@pytest.fixture
def session() -> Iterator[Session]:
    # A fresh, empty in-memory database for every test. StaticPool keeps one
    # connection, because each new connection to "sqlite://" would be a new database.
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    engine.dispose()  # else: ResourceWarning (an error under filterwarnings)


def signed_in_as(session: Session, username: str) -> TestClient:
    """A client signed in as a new account made straight in the database: no
    password (it is never checked here) and no copies of the demos."""
    user = User(username=username, password_hash="!")
    session.add(user)
    session.commit()
    client = TestClient(app)
    client.cookies.set(auth.COOKIE, auth.create_session(session, user))
    return client


@pytest.fixture
def client(session: Session) -> Iterator[TestClient]:
    """Signed in, with no presets yet. Most tests are about what an account does."""
    app.dependency_overrides[get_session] = lambda: session
    yield signed_in_as(session, "tester")  # no `with`: the lifespan does not run
    app.dependency_overrides.clear()


@pytest.fixture
def other(session: Session, client: TestClient) -> TestClient:
    """A second account on the same database, to try to touch the first one's."""
    return signed_in_as(session, "stranger")


@pytest.fixture
def guest(session: Session, client: TestClient) -> TestClient:
    """No cookie at all: someone who hasn't signed in."""
    return TestClient(app)
