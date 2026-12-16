from datetime import datetime
from typing import Annotated, Literal

from pydantic import ConfigDict, StringConstraints
from sqlalchemy import String
from sqlmodel import Field, SQLModel

Mode = Literal[
    "dreamy",
    "bright",
    "hopeful",
    "lofi",
    "jazzy",
    "dark",
    "mysterious",
    "tense",
    "cinematic",
]
Key = Literal["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
# What plays the chords: recordings of a real piano, harp, string section, nylon-string
# guitar or steel-string guitar, or the page's own synth. A layer is a second one under
# it, or none.
Instrument = Literal["piano", "harp", "strings", "nylon", "steel", "synth"]
Layer = Literal["none", "piano", "harp", "strings", "nylon", "steel", "synth"]


class PresetBase(SQLModel):
    """Fields shared by every preset schema: its name, its chords and how they are
    played. Ask AI suggests all of these."""

    name: str = Field(min_length=1, max_length=60)
    # SQLModel can't pick a column type for a Literal, so sa_type says it's text.
    mode: Mode = Field(sa_type=String)  # the feeling, which sets the scale
    key: Key = Field(sa_type=String)  # the home note
    density: int = Field(default=4, ge=1, le=6)  # notes played per key press
    spread: int = Field(default=2, ge=1, le=3)  # octaves the chord covers
    velocity: int = Field(default=80, ge=1, le=127)  # soft to loud
    tone: int = Field(default=50, ge=0, le=100)  # warm to bright
    space: int = Field(default=40, ge=0, le=100)  # small room to hall
    strum_ms: int = Field(default=0, ge=0, le=200)  # together to rolled upward
    attack_ms: int = Field(default=0, ge=0, le=2000)  # hammer hit to slow swell
    ring_s: float = Field(default=4.0, ge=0.5, le=10)  # how long a held note sounds
    sustain_pedal: bool = False  # notes keep ringing after the key is released


class PresetWithInstrument(PresetBase):
    """Every field a player saves: the above, and the instrument that plays it."""

    instrument: Instrument = Field(default="piano", sa_type=String)
    layer: Layer = Field(default="none", sa_type=String)  # a second instrument
    # The layer's level, in percent of the instrument's: 10 to 100, in steps of 10.
    layer_level: int = Field(default=50, ge=10, le=100, multiple_of=10)


class User(SQLModel, table=True):
    """An account. Only the password's argon2 hash is stored, never the password."""

    id: int | None = Field(default=None, primary_key=True)
    username: str = Field(unique=True, index=True)  # always lower case
    password_hash: str


class UserSession(SQLModel, table=True):
    """One sign-in. The browser holds a random token in a cookie; the database holds
    only the token's SHA-256, so a copy of the database signs nobody in."""

    token_hash: str = Field(primary_key=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    expires_at: datetime  # UTC


class Preset(PresetWithInstrument, table=True):
    """The database table. Preset(...) skips validation: use model_validate."""

    # Without this, SQLite gives a deleted preset's id to the next new one.
    __table_args__ = {"sqlite_autoincrement": True}

    id: int | None = Field(default=None, primary_key=True)
    # Whose preset this is. None: a demo preset, the one guests see.
    owner_id: int | None = Field(default=None, foreign_key="user.id", index=True)


class PresetCreate(PresetWithInstrument):
    """POST body. Unknown fields -> 422 instead of being silently ignored."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class SuggestedPreset(PresetBase):
    """What Ask AI gives back: a preset without an instrument, which stays the
    player's own choice. The same checks as a preset typed by hand."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class PresetUpdate(SQLModel):
    """PATCH body: every field optional; send only what changes."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str | None = Field(default=None, min_length=1, max_length=60)
    mode: Mode | None = None
    key: Key | None = None
    density: int | None = Field(default=None, ge=1, le=6)
    spread: int | None = Field(default=None, ge=1, le=3)
    velocity: int | None = Field(default=None, ge=1, le=127)
    tone: int | None = Field(default=None, ge=0, le=100)
    space: int | None = Field(default=None, ge=0, le=100)
    strum_ms: int | None = Field(default=None, ge=0, le=200)
    attack_ms: int | None = Field(default=None, ge=0, le=2000)
    ring_s: float | None = Field(default=None, ge=0.5, le=10)
    sustain_pedal: bool | None = None
    instrument: Instrument | None = None
    layer: Layer | None = None
    layer_level: int | None = Field(default=None, ge=10, le=100, multiple_of=10)


class PresetPublic(PresetWithInstrument):
    """Response body: what clients see (always has an id)."""

    id: int


class ChordMapQuery(SQLModel):
    """The query of GET /chord-map: the four preset fields that decide the notes."""

    model_config = ConfigDict(extra="forbid")

    mode: Mode
    key: Key
    density: int = Field(default=4, ge=1, le=6)
    spread: int = Field(default=2, ge=1, le=3)


class NextChord(SQLModel):
    """A good chord to play next."""

    press: int  # the key to press for it, as a MIDI number (C4 is 60)
    numeral: str  # its place in the scale, such as "V"
    reason: str  # a few words, such as "resolves home"


class Chord(SQLModel):
    """What one key of the keyboard plays."""

    pressed: int  # the key, as a MIDI number
    root: int  # the scale note the chord is built on: `pressed`, or the one below it
    numeral: str
    role: str  # what the chord does in its scale, in a word, such as "tension"
    notes: list[int]  # exactly `density` notes, low to high
    next_chords: list[NextChord]


class ChordMap(SQLModel):
    """Every chord for one mode, key, density and spread."""

    mode: Mode
    key: Key
    density: int
    spread: int
    scale: str  # for example "D Lydian"
    # What each of the 12 notes is called in this scale, from C: in D Lydian, 8 is
    # "G#", not "Ab".
    note_names: list[str]
    chords: list[Chord]  # one per key from C2 to C7


class SuggestRequest(SQLModel):
    """POST /presets/suggest body: a feeling, in the user's words, for the AI."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    # Trimmed before the length check, so a description of only spaces is a 422
    # and never costs a model call.
    description: str = Field(min_length=1, max_length=300)


class Credentials(SQLModel):
    """Sign-up and sign-in body. No str_strip_whitespace: spaces in a password are
    part of it. A username is a short name, not an email: we keep no personal data."""

    model_config = ConfigDict(extra="forbid")

    # SQLModel's Field quietly ignores a pattern here, so Pydantic's own type says it.
    username: Annotated[
        str, StringConstraints(min_length=3, max_length=30, pattern=r"^[A-Za-z0-9_-]+$")
    ]
    # At least 8 (as NIST asks); at most 128, so hashing a huge one costs nothing.
    password: str = Field(min_length=8, max_length=128)


class Account(SQLModel):
    """Who is signed in, as the page sees it."""

    username: str
