# Inputs that pass the first checks and then crashed the server with a 500.
#   float: NaN | Infinity | -Infinity | 1e999 (all accepted by Python's JSON parser)
#   text: a lone surrogate, as a value or as a field name (can't be encoded as UTF-8)
#   preset id, offset: 2**63 and above (too big for a SQLite integer)
import pytest

JSON = {"Content-Type": "application/json"}
RAINY = '"name": "Rainy night", "mode": "dreamy", "key": "D"'
TOO_BIG = 2**63


@pytest.mark.parametrize("value", ["NaN", "Infinity", "-Infinity", "1e999"])
def test_non_finite_number_is_422(client, value):
    body = f'{{{RAINY}, "ring_s": {value}}}'
    r = client.post("/presets", content=body, headers=JSON)
    assert r.status_code == 422
    error = r.json()["detail"][0]
    assert error["loc"] == ["body", "ring_s"]
    assert "input" not in error  # echoing the bad number would not be valid JSON

    pid = client.post("/presets", content=f"{{{RAINY}}}", headers=JSON).json()["id"]
    patch = f'{{"ring_s": {value}}}'
    r = client.patch(f"/presets/{pid}", content=patch, headers=JSON)
    assert r.status_code == 422


@pytest.mark.parametrize(
    "body",
    [
        r'{"name": "\ud800", "mode": "dreamy", "key": "D"}',  # as a value
        rf'{{{RAINY}, "\ud800": 1}}',  # as a field name
    ],
)
def test_lone_surrogate_is_422(client, body):
    r = client.post("/presets", content=body, headers=JSON)
    assert r.status_code == 422
    assert r.json()["detail"]


@pytest.mark.parametrize("preset_id", [TOO_BIG, -TOO_BIG - 1])
def test_id_too_big_for_sqlite_is_404(client, preset_id):
    assert client.get(f"/presets/{preset_id}").status_code == 404
    assert client.patch(f"/presets/{preset_id}", json={}).status_code == 404
    assert client.delete(f"/presets/{preset_id}").status_code == 404


def test_offset_too_big_for_sqlite_is_422(client):
    assert client.get("/presets", params={"offset": TOO_BIG - 1}).json() == []
    assert client.get("/presets", params={"offset": TOO_BIG}).status_code == 422
