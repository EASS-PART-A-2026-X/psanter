"""The backend's only way to reach the AI service: explicit timeouts, typed errors,
and a check of every reply. No retries yet (Lecture 9)."""

import os
from collections.abc import Iterator
from typing import Annotated

import httpx
from fastapi import Depends
from pydantic import BaseModel, Field, ValidationError

from app.models import Key, Mode, PresetCreate

AI_SERVICE_URL = os.getenv("AI_SERVICE_URL", "http://localhost:8001")

# Every call gets a limit per phase. Connect fast; give the model time to think.
TIMEOUT = httpx.Timeout(connect=2.0, read=30.0, write=5.0, pool=2.0)


class PresetSuggestion(BaseModel):
    """The AI service's contract: what POST /suggest must return. Our own copy,
    because the two services are deployed separately. Unknown fields are ignored,
    so the AI service may add an optional field without breaking us."""

    name: str = Field(min_length=1, max_length=60)
    mode: Mode
    key: Key
    density: int = Field(ge=1, le=6)
    spread: int = Field(ge=1, le=3)
    velocity: int = Field(ge=1, le=127)
    tone: int = Field(ge=0, le=100)
    space: int = Field(ge=0, le=100)
    strum_ms: int = Field(ge=0, le=200)
    attack_ms: int = Field(ge=0, le=2000)
    ring_s: float = Field(ge=0.5, le=10)
    sustain_pedal: bool


class AIServiceUnavailable(Exception):
    """The AI service is unreachable, too slow, or failed with a 5xx."""


class AIServiceBadOutput(Exception):
    """The AI service answered, but not with something we can use."""


class AIClient:
    def __init__(
        self,
        base_url: str = AI_SERVICE_URL,
        transport: httpx.BaseTransport | None = None,  # tests pass a MockTransport
    ) -> None:
        self._http = httpx.Client(
            base_url=base_url, timeout=TIMEOUT, transport=transport
        )

    def close(self) -> None:
        self._http.close()

    def suggest_preset(self, description: str) -> PresetCreate:
        try:
            response = self._http.post("/suggest", json={"description": description})
            response.raise_for_status()
        # HTTPStatusError is a kind of HTTPError, so it must be caught first.
        except httpx.HTTPStatusError as exc:  # it answered, with an error status
            code = exc.response.status_code
            if code < 500:  # it refused what we sent: the two sides disagree
                raise AIServiceBadOutput(f"AI service returned {code}") from exc
            raise AIServiceUnavailable(f"AI service returned {code}") from exc
        except httpx.HTTPError as exc:  # refused, timed out, unknown host
            raise AIServiceUnavailable(f"AI service unreachable: {exc!r}") from exc
        try:
            suggestion = PresetSuggestion.model_validate_json(response.content)
            # Their contract, then ours: the same checks as a preset typed by hand
            # (PresetCreate also trims the name, so a name of only spaces fails).
            return PresetCreate.model_validate(suggestion.model_dump())
        except ValidationError as exc:
            raise AIServiceBadOutput(
                f"AI service reply broke the contract: {exc}"
            ) from exc


def get_ai_client() -> Iterator[AIClient]:
    client = AIClient()
    try:
        yield client
    finally:
        client.close()


AIClientDep = Annotated[AIClient, Depends(get_ai_client)]
