"""The backend's only way to reach the AI service: explicit timeouts, typed errors,
a check of every reply, and bounded retries at this one layer."""

import logging
import os
from collections.abc import Iterator
from typing import Annotated

import httpx
from fastapi import Depends
from pydantic import BaseModel, Field, ValidationError
from tenacity import (
    before_sleep_log,
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

from app.models import Key, Mode, PresetCreate

AI_SERVICE_URL = os.getenv("AI_SERVICE_URL", "http://localhost:8001")
logger = logging.getLogger(__name__)

# Every call gets a limit per phase. Connect fast; give the model time to think.
TIMEOUT = httpx.Timeout(connect=2.0, read=30.0, write=5.0, pool=2.0)

# Retry at ONE layer. The agent already retries invalid output (its 502), and the
# model provider's SDK retries its own hiccups (500), so only "busy" (503) and
# "timed out" (504) are worth another try here. A spent budget (429) is not: the
# same description would most likely spend a fresh budget again.
TRANSIENT_STATUS = {503, 504}


def _is_transient(exc: BaseException) -> bool:
    # Not delivered (refused, unknown name, connect timeout) or no answer in time.
    # Safe to repeat, because asking for a suggestion stores nothing; but a repeat
    # after a read timeout is paid model work, and may overlap the first attempt.
    if isinstance(exc, (httpx.TimeoutException, httpx.ConnectError)):
        return True
    return (
        isinstance(exc, httpx.HTTPStatusError)
        and exc.response.status_code in TRANSIENT_STATUS
    )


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

    @retry(
        retry=retry_if_exception(_is_transient),
        stop=stop_after_attempt(3),  # bounded: 1 try + 2 retries
        wait=wait_exponential(multiplier=0.5, max=4),  # 0.5 s, then 1 s
        reraise=True,  # give up with the real httpx error, not tenacity's RetryError
        # Each retry gets a log line with the error and the wait: never the text.
        before_sleep=before_sleep_log(logger, logging.WARNING),
    )
    def _post_suggest(self, description: str) -> httpx.Response:
        response = self._http.post("/suggest", json={"description": description})
        response.raise_for_status()
        return response

    def suggest_preset(self, description: str) -> PresetCreate:
        try:
            response = self._post_suggest(description)
        # HTTPStatusError is a kind of HTTPError, so it must be caught first.
        except httpx.HTTPStatusError as exc:  # it answered, with an error status
            code = exc.response.status_code
            # 502: still invalid after the agent's retries. Another 4xx: the two
            # sides disagree about the contract (our bug).
            if code == 502 or (code < 500 and code != 429):
                raise AIServiceBadOutput(f"AI service returned {code}") from exc
            # 429 (AI budget spent), 500, or 503/504 after our retries.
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
