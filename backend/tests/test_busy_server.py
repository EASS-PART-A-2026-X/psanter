# Many requests at once. Without the fixes these stall the server or give a 500.
from fastapi.testclient import TestClient
from sqlalchemy import text

from app import db, main
from app.main import app


def delete_preset_directly(preset_id: int) -> None:
    with db.engine.begin() as other_request:
        other_request.execute(
            text("DELETE FROM preset WHERE id = :id"), {"id": preset_id}
        )


def first_own_preset(client: TestClient) -> int:
    """Sign up (which starts with copies of the demos) and return one of them."""
    client.post("/auth/register", json={"username": "busy", "password": "busy-busy-1"})
    return client.get("/presets").json()[0]["id"]


def test_engine_has_no_connection_limit(tmp_path):
    engine = db.make_engine(f"sqlite:///{tmp_path / 'app.db'}")
    connections = [engine.connect() for _ in range(16)]  # one over the default limit
    for connection in connections:
        connection.close()
    engine.dispose()


def test_patch_is_404_when_deleted_just_before_the_write(tmp_path, monkeypatch):
    monkeypatch.setattr(
        db, "engine", db.make_engine(f"sqlite:///{tmp_path / 'app.db'}")
    )
    real_save = main.save

    def delete_then_save(session, preset):
        delete_preset_directly(preset.id)
        return real_save(session, preset)

    monkeypatch.setattr(main, "save", delete_then_save)
    with TestClient(app) as client:
        r = client.patch(f"/presets/{first_own_preset(client)}", json={"density": 2})
    assert r.status_code == 404
    assert r.json() == {"detail": "Preset not found"}


def test_patch_is_404_when_deleted_just_after_the_write(tmp_path, monkeypatch):
    monkeypatch.setattr(
        db, "engine", db.make_engine(f"sqlite:///{tmp_path / 'app.db'}")
    )

    def save_then_delete(session, preset):
        session.add(preset)
        session.commit()
        delete_preset_directly(preset.id)
        session.refresh(preset)
        return preset

    monkeypatch.setattr(main, "save", save_then_delete)
    with TestClient(app) as client:
        r = client.patch(f"/presets/{first_own_preset(client)}", json={"density": 2})
    assert r.status_code == 404
