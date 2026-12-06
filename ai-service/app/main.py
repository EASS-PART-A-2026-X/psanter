import asyncio
import logging
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, status
from pydantic_ai import (
    ModelAPIError,
    ModelHTTPError,
    UnexpectedModelBehavior,
    UsageLimitExceeded,
)

from app.agent import LIMITS, Deps, suggest_agent
from app.guard import guard
from app.schemas import PresetSuggestion, SuggestRequest

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ai-service")

# A wall-clock cap per request, below the backend's 30 s wait for one attempt, so
# the backend hears a 504 instead of giving up first.
MODEL_TIMEOUT_SECONDS = 25.0

app = FastAPI(title="Psanter AI service")


def get_deps() -> Deps:
    return Deps()


DepsDep = Annotated[Deps, Depends(get_deps)]


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/suggest")
async def suggest(body: SuggestRequest, deps: DepsDep) -> PresetSuggestion:
    # The model reads only the feeling: instructions in the description are removed.
    guarded = guard(body.description)
    if guarded.removed:  # how many, never what: the description stays private
        logger.info("suggest: left out %d instruction(s)", guarded.removed)
    # Each failure gets its own status, which tells the backend whether to retry.
    try:
        async with asyncio.timeout(MODEL_TIMEOUT_SECONDS):
            result = await suggest_agent.run(
                guarded.prompt, deps=deps, usage_limits=LIMITS
            )
    except UsageLimitExceeded as exc:  # a retry would spend a fresh budget again
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS, detail="AI budget exceeded"
        ) from exc
    except UnexpectedModelBehavior as exc:  # still invalid after the agent's retries
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY, detail="AI returned invalid output"
        ) from exc
    # ModelHTTPError is a kind of ModelAPIError, so it must come first.
    except ModelHTTPError as exc:  # the provider answered 4xx/5xx; its SDK retried
        logger.warning("model provider error: status_code=%d", exc.status_code)
        if exc.status_code in (401, 403):  # a wrong key or no access: fix the setup
            detail = "AI model misconfigured"
        else:
            detail = "AI provider failed"
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR, detail=detail
        ) from exc
    except ModelAPIError as exc:  # no answer at all, for example Ollama is not running
        logger.warning("model provider unreachable: %s", exc.model_name)
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR, detail="AI provider failed"
        ) from exc
    except TimeoutError as exc:
        raise HTTPException(
            status.HTTP_504_GATEWAY_TIMEOUT, detail="AI model timed out"
        ) from exc
    usage = result.usage  # counts only: never the user's description or a key
    logger.info(
        "suggest ok: requests=%d tool_calls=%d tokens=%d",
        usage.requests,
        usage.tool_calls,
        usage.total_tokens,
    )
    return result.output
