import sqlite3

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlmodel import select

from app import db
from app.main import app
from app.models import Preset, PresetCreate
from app.seed import SEED, seed_the_demos, update_the_demos

ACCOUNT = {"username": "sunday", "password": "a long enough password"}
DEMOS = [row["name"] for row in SEED]


def start(monkeypatch, url: str) -> None:
    """A new "process": a fresh engine on the same file. Use it with `with
    TestClient(app)`, which runs the startup (tables, migration, seed)."""
    monkeypatch.setattr(db, "engine", db.make_engine(url))


def names(client: TestClient) -> list[str]:
    return [p["name"] for p in client.get("/presets").json()]


def test_data_and_sign_in_survive_restart(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'app.db'}"
    new_preset = {"name": "Sunday morning", "mode": "hopeful", "key": "G", "density": 3}

    start(monkeypatch, url)  # "process" 1
    with TestClient(app) as client:
        assert names(client) == DEMOS  # a guest sees the seeded demo presets
        client.post("/auth/register", json=ACCOUNT)
        created = client.post("/presets", json=new_preset).json()
        browser = dict(client.cookies)

    start(monkeypatch, url)  # "process" 2
    with TestClient(app, cookies=browser) as client:  # the same browser: signed in
        mine = names(client)
        reloaded = client.get(f"/presets/{created['id']}").json()
    with TestClient(app) as guest:
        assert names(guest) == DEMOS  # no double seed
    assert mine == DEMOS + ["Sunday morning"]  # its copies of the demos, then its own
    assert reloaded == created  # every field came back from the file


def test_edits_and_deletes_survive_restart(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'app.db'}"

    start(monkeypatch, url)
    with TestClient(app) as client:
        client.post("/auth/register", json=ACCOUNT)
        first, second, *_ = (p["id"] for p in client.get("/presets").json())
        client.patch(f"/presets/{first}", json={"density": 2})
        client.delete(f"/presets/{second}")
        browser = dict(client.cookies)

    start(monkeypatch, url)
    with TestClient(app, cookies=browser) as client:
        assert client.get(f"/presets/{first}").json()["density"] == 2
        assert client.get(f"/presets/{second}").status_code == 404


def test_missing_demo_presets_come_back(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'app.db'}"

    start(monkeypatch, url)
    with TestClient(app) as client:
        client.post("/auth/register", json=ACCOUNT)  # the table is not empty now
    with db.engine.begin() as connection:  # nobody can delete demos through the API
        connection.execute(text("DELETE FROM preset WHERE owner_id IS NULL"))
    db.engine.dispose()  # close it, as the app does when it stops

    start(monkeypatch, url)
    with TestClient(app) as guest:
        assert names(guest) == DEMOS


def test_deleted_id_is_never_reused(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'app.db'}"
    body = {"name": "Sunday morning", "mode": "hopeful", "key": "G"}

    start(monkeypatch, url)
    with TestClient(app) as client:
        client.post("/auth/register", json=ACCOUNT)
        first = client.post("/presets", json=body).json()["id"]
        client.delete(f"/presets/{first}")
        second = client.post("/presets", json=body).json()["id"]
        client.delete(f"/presets/{second}")
        browser = dict(client.cookies)

    start(monkeypatch, url)
    with TestClient(app, cookies=browser) as client:
        third = client.post("/presets", json=body).json()["id"]
    assert first < second < third  # also after a restart


# The preset table exactly as v1.0.0-rc.1 created it, before accounts existed.
RC1_PRESET_TABLE = """CREATE TABLE preset (
    name VARCHAR(60) NOT NULL, mode VARCHAR NOT NULL, "key" VARCHAR NOT NULL,
    density INTEGER NOT NULL, spread INTEGER NOT NULL, velocity INTEGER NOT NULL,
    tone INTEGER NOT NULL, space INTEGER NOT NULL, strum_ms INTEGER NOT NULL,
    attack_ms INTEGER NOT NULL, ring_s FLOAT NOT NULL, sustain_pedal BOOLEAN NOT NULL,
    id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT)"""


def test_a_database_from_before_accounts_is_upgraded_at_startup(tmp_path, monkeypatch):
    path = tmp_path / "app.db"
    old = sqlite3.connect(path)
    old.execute(RC1_PRESET_TABLE)
    old.execute(
        "INSERT INTO preset VALUES ('Old favourite', 'jazzy', 'A', 4, 2, 80, 50, 40,"
        " 0, 0, 4.0, 0, NULL)"
    )
    old.commit()
    old.close()

    start(monkeypatch, f"sqlite:///{path}")
    with TestClient(app) as guest:
        # The old preset has no owner now: it is a demo preset, so no seed either.
        assert names(guest) == ["Old favourite"]
        [old_preset] = guest.get("/presets").json()
        assert (old_preset["instrument"], old_preset["layer"]) == ("piano", "none")
    with TestClient(app) as client:
        client.post("/auth/register", json=ACCOUNT)
        assert "Old favourite" not in names(client)  # an account sees its own
        old_id = 1
        assert (
            client.patch(f"/presets/{old_id}", json={"density": 2}).status_code == 404
        )

    start(monkeypatch, f"sqlite:///{path}")
    with TestClient(app) as guest:  # the second start finds the column: no change
        assert names(guest) == ["Old favourite"]


def test_a_database_from_before_presets_saved_their_instrument_is_upgraded(
    tmp_path, monkeypatch
):
    path = tmp_path / "app.db"
    old = sqlite3.connect(path)
    old.execute(RC1_PRESET_TABLE)
    old.execute("ALTER TABLE preset ADD COLUMN owner_id INTEGER")  # as accounts did
    old.execute(
        "INSERT INTO preset VALUES ('Old favourite', 'jazzy', 'A', 4, 2, 80, 50, 40,"
        " 0, 0, 4.0, 0, NULL, NULL)"
    )
    old.commit()
    old.close()

    start(monkeypatch, f"sqlite:///{path}")
    with TestClient(app) as guest:
        # It plays what it played before: the Classical piano, with no layer.
        [old_preset] = guest.get("/presets").json()
        assert {k: old_preset[k] for k in ("instrument", "layer", "layer_level")} == {
            "instrument": "piano",
            "layer": "none",
            "layer_level": 50,
        }
    with TestClient(app) as client:
        client.post("/auth/register", json=ACCOUNT)
        # A new preset saves its own instrument in the new column.
        body = {"name": "Mine", "mode": "jazzy", "key": "A", "instrument": "harp"}
        mine = client.post("/presets", json=body).json()
        assert client.get(f"/presets/{mine['id']}").json()["instrument"] == "harp"

    start(monkeypatch, f"sqlite:///{path}")
    with TestClient(app) as guest:  # the second start finds the columns: no change
        assert names(guest) == ["Old favourite"]


def test_seed_is_idempotent(session):
    for row in SEED:  # same rules as a POST body, including no unknown keys
        PresetCreate.model_validate(row)
    assert seed_the_demos(session) == len(SEED)
    assert seed_the_demos(session) == 0


def soft_rain(client: TestClient) -> dict:
    return next(p for p in client.get("/presets").json() if p["name"] == "Soft rain")


def test_a_demo_changed_in_the_code_changes_in_a_database_made_before(
    tmp_path, monkeypatch
):
    path = tmp_path / "app.db"
    start(monkeypatch, f"sqlite:///{path}")
    with TestClient(app) as client:
        client.post("/auth/register", json=ACCOUNT)  # with its own copy of Soft rain
    # Soft rain as stored before its pedal went up: the demo and the account's copy.
    old = sqlite3.connect(path)
    old.execute("UPDATE preset SET sustain_pedal = 1 WHERE name = 'Soft rain'")
    old.commit()
    old.close()

    start(monkeypatch, f"sqlite:///{path}")  # the new code, on that database
    with TestClient(app) as client:
        demo = soft_rain(client)  # no cookie yet: what a guest sees
        client.post("/auth/login", json=ACCOUNT)
        own = soft_rain(client)
    assert demo["sustain_pedal"] is False  # the demo follows the code
    assert own["sustain_pedal"] is True  # the account's own copy stays its own


def test_a_demo_added_to_the_code_reaches_a_database_made_before_it(
    tmp_path, monkeypatch
):
    """The server's database had three demos when The classic was added to SEED."""
    path = tmp_path / "app.db"
    start(monkeypatch, f"sqlite:///{path}")
    with TestClient(app) as client:
        client.post("/auth/register", json=ACCOUNT)
        old = sqlite3.connect(path)  # as it was before: no The classic anywhere
        old.execute("DELETE FROM preset WHERE name = 'The classic'")
        old.commit()
        old.close()
        # Then the account saved a sound of its own by that name, as mine did.
        mine = {"name": "The classic", "mode": "dreamy", "key": "D"}
        assert client.post("/presets", json=mine).status_code == 201

    start(monkeypatch, f"sqlite:///{path}")  # the new code, on that database
    with TestClient(app) as client:
        demos = client.get("/presets").json()  # no cookie yet: what a guest sees
        client.post("/auth/login", json=ACCOUNT)
        own = names(client)
    # Added last, so its id is the highest, but listed first: the page opens on it.
    assert [demo["name"] for demo in demos] == DEMOS
    assert demos[0]["id"] == max(demo["id"] for demo in demos)
    added = {field: demos[0][field] for field in SEED[0]}
    assert added == PresetCreate.model_validate(SEED[0]).model_dump()
    # An account keeps its own list as it was, in the order it was made: it gets
    # no new copy, and its own The classic stays last.
    assert own == [*DEMOS[1:], "The classic"]


def test_only_the_demos_named_in_the_code_are_updated(session):
    seed_the_demos(session)
    rain = session.exec(select(Preset).where(Preset.name == "Soft rain")).one()
    rain.space, rain.layer = 0, "none"  # two fields off, as an older database could be
    # A demo from before accounts, which the code doesn't name.
    old = Preset.model_validate({"name": "Old favourite", "mode": "jazzy", "key": "A"})
    session.add_all([rain, old])
    session.commit()

    assert update_the_demos(session) == 1
    [rain_row] = [row for row in SEED if row["name"] == "Soft rain"]
    wanted = PresetCreate.model_validate(rain_row).model_dump()
    assert {field: getattr(rain, field) for field in wanted} == wanted
    assert (old.mode, old.key, old.space) == ("jazzy", "A", 40)
    assert update_the_demos(session) == 0  # nothing left to change
