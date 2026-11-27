from typing import Literal

from pydantic import ConfigDict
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


class PresetBase(SQLModel):
    """Fields shared by every preset schema."""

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


class Preset(PresetBase, table=True):
    """The database table. Preset(...) skips validation: use model_validate."""

    # Without this, SQLite gives a deleted preset's id to the next new one.
    __table_args__ = {"sqlite_autoincrement": True}

    id: int | None = Field(default=None, primary_key=True)


class PresetCreate(PresetBase):
    """POST body. Unknown fields -> 422 instead of being silently ignored."""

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


class PresetPublic(PresetBase):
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
    notes: list[int]  # exactly `density` notes, low to high
    next_chords: list[NextChord]


class ChordMap(SQLModel):
    """Every chord for one mode, key, density and spread."""

    mode: Mode
    key: Key
    density: int
    spread: int
    scale: str  # for example "D Lydian"
    chords: list[Chord]  # one per key from C2 to C7


class SuggestRequest(SQLModel):
    """POST /presets/suggest body: a feeling, in the user's words, for the AI."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    # Trimmed before the length check, so a description of only spaces is a 422
    # and never costs a model call.
    description: str = Field(min_length=1, max_length=300)
