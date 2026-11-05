from fastapi.testclient import TestClient

from app import db
from app.main import app
from app.models import PresetCreate
from app.seed import SEED, seed_if_empty


def test_data_survives_restart(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'app.db'}"
    new_preset = {"name": "Sunday morning", "mode": "hopeful", "key": "G", "density": 3}

    monkeypatch.setattr(db, "engine", db.make_engine(url))  # "process" 1
    with TestClient(app) as client:  # `with` runs lifespan startup + shutdown
        assert len(client.get("/presets").json()) == len(SEED)  # seeded
        created = client.post("/presets", json=new_preset).json()

    monkeypatch.setattr(db, "engine", db.make_engine(url))  # "process" 2
    with TestClient(app) as client:
        names = [p["name"] for p in client.get("/presets").json()]
        reloaded = client.get(f"/presets/{created['id']}").json()
    assert names == [row["name"] for row in SEED] + ["Sunday morning"]  # no double seed
    assert reloaded == created  # every field came back from the file


def test_edits_and_deletes_survive_restart(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'app.db'}"

    monkeypatch.setattr(db, "engine", db.make_engine(url))
    with TestClient(app) as client:
        client.patch("/presets/1", json={"density": 2})
        client.delete("/presets/2")

    monkeypatch.setattr(db, "engine", db.make_engine(url))
    with TestClient(app) as client:
        assert client.get("/presets/1").json()["density"] == 2
        assert client.get("/presets/2").status_code == 404


def test_empty_table_gets_the_demo_presets_back(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'app.db'}"

    monkeypatch.setattr(db, "engine", db.make_engine(url))
    with TestClient(app) as client:
        for preset in client.get("/presets").json():
            client.delete(f"/presets/{preset['id']}")
        assert client.get("/presets").json() == []

    monkeypatch.setattr(db, "engine", db.make_engine(url))
    with TestClient(app) as client:
        names = [p["name"] for p in client.get("/presets").json()]
    assert names == [row["name"] for row in SEED]


def test_deleted_id_is_never_reused(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'app.db'}"
    body = {"name": "Sunday morning", "mode": "hopeful", "key": "G"}

    monkeypatch.setattr(db, "engine", db.make_engine(url))
    with TestClient(app) as client:
        first = client.post("/presets", json=body).json()["id"]
        client.delete(f"/presets/{first}")
        second = client.post("/presets", json=body).json()["id"]
        client.delete(f"/presets/{second}")

    monkeypatch.setattr(db, "engine", db.make_engine(url))
    with TestClient(app) as client:
        third = client.post("/presets", json=body).json()["id"]
    assert first < second < third  # also after a restart


def test_seed_is_idempotent(session):
    for row in SEED:  # same rules as a POST body, including no unknown keys
        PresetCreate.model_validate(row)
    assert seed_if_empty(session) == len(SEED)
    assert seed_if_empty(session) == 0
