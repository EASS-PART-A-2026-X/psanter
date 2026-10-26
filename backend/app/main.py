from dataclasses import dataclass, field
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, status

from app.models import PresetCreate, PresetPublic, PresetUpdate


@dataclass
class PresetStore:
    """A dict standing in for a database. Restart the server: data is gone."""

    rows: dict[int, PresetPublic] = field(default_factory=dict)
    last_id: int = 0


store = PresetStore()


def get_store() -> PresetStore:
    return store  # tests swap in a fresh store via app.dependency_overrides


StoreDep = Annotated[PresetStore, Depends(get_store)]

app = FastAPI(title="Psanter API")


def get_or_404(store: PresetStore, preset_id: int) -> PresetPublic:
    if preset_id not in store.rows:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Preset not found")
    return store.rows[preset_id]


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/presets")
def list_presets(
    store: StoreDep,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[PresetPublic]:
    return list(store.rows.values())[offset : offset + limit]


@app.post("/presets", status_code=status.HTTP_201_CREATED)
def create_preset(body: PresetCreate, store: StoreDep) -> PresetPublic:
    store.last_id += 1
    preset = PresetPublic(id=store.last_id, **body.model_dump())
    store.rows[preset.id] = preset
    return preset


@app.get("/presets/{preset_id}")
def get_preset(preset_id: int, store: StoreDep) -> PresetPublic:
    return get_or_404(store, preset_id)


@app.patch("/presets/{preset_id}")
def update_preset(preset_id: int, body: PresetUpdate, store: StoreDep) -> PresetPublic:
    preset = get_or_404(store, preset_id)
    # Only fields the client sent; null means "leave unchanged".
    changes = body.model_dump(exclude_unset=True, exclude_none=True)
    store.rows[preset_id] = preset.model_copy(update=changes)  # already validated
    return store.rows[preset_id]


@app.delete("/presets/{preset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_preset(preset_id: int, store: StoreDep) -> None:
    get_or_404(store, preset_id)
    del store.rows[preset_id]
