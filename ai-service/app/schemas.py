from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# The same choices and limits as the backend's PresetCreate. The two services are
# deployed separately, so each keeps its own copy of the contract.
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


class SuggestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    # Trimmed before the length check, so a description of only spaces is a 422.
    description: str = Field(min_length=1, max_length=300)


class PresetSuggestion(BaseModel):
    """One Psanter preset whose chords and sound fit the feeling the user described."""

    # The docstring above and every `description` below are read by the model.
    name: str = Field(
        min_length=1, max_length=60, description="A short, evocative preset name"
    )
    mode: Mode = Field(description="The mood. Call list_moods to see what each one is")
    key: Key = Field(description="The home note, spelled as standard_key returns it")
    density: int = Field(ge=1, le=6, description="Notes per key press: 1 thin, 6 full")
    spread: int = Field(ge=1, le=3, description="Octaves the chord reaches: 1 close")
    velocity: int = Field(ge=1, le=127, description="Loudness: 1 soft, 127 loud")
    tone: int = Field(ge=0, le=100, description="0 warm, 100 bright")
    space: int = Field(ge=0, le=100, description="Echo: 0 small room, 100 large hall")
    strum_ms: int = Field(
        ge=0, le=200, description="0 plays the notes together; more rolls them upward"
    )
    attack_ms: int = Field(
        ge=0, le=2000, description="0 is a hammer hit; more is a slow swell"
    )
    ring_s: float = Field(ge=0.5, le=10, description="Seconds a held note rings")
    sustain_pedal: bool = Field(description="True keeps notes ringing after release")
