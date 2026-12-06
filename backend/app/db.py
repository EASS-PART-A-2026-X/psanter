import os
from collections.abc import Iterator
from pathlib import Path
from typing import Annotated

from fastapi import Depends
from sqlalchemy import Engine, inspect, text
from sqlmodel import Session, SQLModel, create_engine

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./data/app.db")


def make_engine(url: str) -> Engine:
    # FastAPI runs def routes in a thread pool, so a connection can change threads.
    # max_overflow=-1 removes the default limit of 15 connections, which can stall a
    # busy server: requests waiting for a connection block the ones that hold one.
    return create_engine(
        url, connect_args={"check_same_thread": False}, max_overflow=-1
    )


engine = make_engine(DATABASE_URL)


def create_db_and_tables() -> None:
    db_file = engine.url.database  # e.g. "./data/app.db"; None for in-memory
    if db_file:
        Path(db_file).parent.mkdir(parents=True, exist_ok=True)
    SQLModel.metadata.create_all(engine)
    add_owner_column()
    add_instrument_columns()


def add_owner_column() -> None:
    """A database made before accounts has no preset.owner_id. create_all adds
    missing tables but never changes an existing one, so this adds the column. The
    presets already there get no owner: they become demo presets, which guests see
    and no account can change. Take a backup before upgrading (README, Run)."""
    columns = {column["name"] for column in inspect(engine).get_columns("preset")}
    if "owner_id" in columns:
        return
    with engine.begin() as connection:
        connection.execute(
            text("ALTER TABLE preset ADD COLUMN owner_id INTEGER REFERENCES user (id)")
        )
        connection.execute(text("CREATE INDEX ix_preset_owner_id ON preset (owner_id)"))


# The columns a preset got when presets began to save their instrument, and what a
# preset saved before then gets: the Classical piano with no layer, the sound it
# played unless the player had chosen another in their own browser.
INSTRUMENT_COLUMNS = {
    "instrument": "VARCHAR NOT NULL DEFAULT 'piano'",
    "layer": "VARCHAR NOT NULL DEFAULT 'none'",
    "layer_level": "INTEGER NOT NULL DEFAULT 50",
}


def add_instrument_columns() -> None:
    """A database made before presets saved their instrument has none of these
    columns: add each one that is missing, as add_owner_column does."""
    columns = {column["name"] for column in inspect(engine).get_columns("preset")}
    with engine.begin() as connection:
        for name, definition in INSTRUMENT_COLUMNS.items():
            if name not in columns:
                connection.execute(
                    text(f"ALTER TABLE preset ADD COLUMN {name} {definition}")
                )


def get_session() -> Iterator[Session]:
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]
