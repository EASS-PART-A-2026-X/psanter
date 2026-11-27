from typing import Annotated

from fastapi import Depends, FastAPI

from app.agent import Deps, suggest_agent
from app.schemas import PresetSuggestion, SuggestRequest

app = FastAPI(title="Psanter AI service")


def get_deps() -> Deps:
    return Deps()


DepsDep = Annotated[Deps, Depends(get_deps)]


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/suggest")
async def suggest(body: SuggestRequest, deps: DepsDep) -> PresetSuggestion:
    # Lecture 9 adds limits: what if the model never gives valid output, or hangs?
    result = await suggest_agent.run(body.description, deps=deps)
    return result.output
