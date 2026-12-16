# Testing strategy: split each input into partitions and test at least one value
# from each, especially both sides of every limit. A test counts only if it fails
# when the rule it protects is broken.
#   name: missing | "" | whitespace only | 1-60 chars | 61 chars
#   mode: one of the 9 modes | not in the list ("sad")
#   key: one of the 12 keys | not in the list ("H")
#   density: 0 | 1-6 | 7                 spread: 0 | 1-3 | 4
#   velocity: 0 | 1-127 | 128            tone, space: -1 | 0-100 | 101
#   strum_ms: -1 | 0-200 | 201           attack_ms: -1 | 0-2000 | 2001
#   ring_s: 0.4 | 0.5-10 | 10.1          sustain_pedal: true/false | "maybe"
#   instrument: one of the 4 | not in the list ("violin")
#   layer: "none" or one of the 4 | not in the list   layer_level: 0 | 10-100 | 55 | 110
#   fields: only known ones | an unknown one ("color")
#   preset id: exists | missing (GET, PATCH, DELETE)
from fastapi import status

RAINY = {"name": "Rainy night", "mode": "dreamy", "key": "D"}


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_create_returns_201_with_defaults(client):
    r = client.post("/presets", json=RAINY)
    assert r.status_code == status.HTTP_201_CREATED
    body = r.json()
    assert body["id"] >= 1
    assert (body["name"], body["mode"], body["key"]) == ("Rainy night", "dreamy", "D")
    defaults = {
        "density": 4,
        "spread": 2,
        "velocity": 80,
        "tone": 50,
        "space": 40,
        "strum_ms": 0,
        "attack_ms": 0,
        "ring_s": 4.0,
        "sustain_pedal": False,
        "instrument": "piano",
        "layer": "none",
        "layer_level": 50,
    }
    assert {k: body[k] for k in defaults} == defaults


def test_get_returns_what_was_created(client):
    created = client.post("/presets", json=RAINY).json()
    assert client.get(f"/presets/{created['id']}").json() == created


def test_list_is_paginated(client):
    for n in range(3):
        client.post("/presets", json={**RAINY, "name": f"P{n}"})
    assert [p["name"] for p in client.get("/presets").json()] == ["P0", "P1", "P2"]
    page = client.get("/presets", params={"offset": 1, "limit": 1}).json()
    assert [p["name"] for p in page] == ["P1"]
    assert client.get("/presets", params={"limit": 101}).status_code == 422


def test_limits_are_inclusive(client):
    lowest = {
        "name": "x",
        "mode": "cinematic",
        "key": "C#",
        "density": 1,
        "spread": 1,
        "velocity": 1,
        "tone": 0,
        "space": 0,
        "strum_ms": 0,
        "attack_ms": 0,
        "ring_s": 0.5,
        "sustain_pedal": True,
        "instrument": "piano",
        "layer": "none",
        "layer_level": 10,
    }
    highest = {
        "name": "x" * 60,
        "mode": "lofi",
        "key": "Bb",
        "density": 6,
        "spread": 3,
        "velocity": 127,
        "tone": 100,
        "space": 100,
        "strum_ms": 200,
        "attack_ms": 2000,
        "ring_s": 10,
        "sustain_pedal": False,
        "instrument": "synth",
        "layer": "strings",
        "layer_level": 100,
    }
    for body in (lowest, highest):
        r = client.post("/presets", json=body)
        assert r.status_code == status.HTTP_201_CREATED, body
        assert {k: r.json()[k] for k in body} == body


def test_every_instrument_and_layer_can_be_saved(client):
    sounds = ["piano", "harp", "strings", "nylon", "steel", "synth"]
    for instrument, layer in zip(sounds, ["none", *sounds]):
        body = {**RAINY, "instrument": instrument, "layer": layer, "layer_level": 70}
        r = client.post("/presets", json=body)
        assert r.status_code == status.HTTP_201_CREATED, body
        assert {k: r.json()[k] for k in body} == body
    # The last layer is the only one the loop above left out.
    body = {**RAINY, "layer": "synth"}
    assert client.post("/presets", json=body).json()["layer"] == "synth"


def test_invalid_bodies_are_422(client):
    bad_bodies = [
        {"mode": "dreamy", "key": "D"},  # name missing
        {**RAINY, "name": ""},  # too short
        {**RAINY, "name": "   "},  # whitespace is stripped first
        {**RAINY, "name": "x" * 61},  # one over the limit
        {**RAINY, "mode": "sad"},  # not one of the 9 modes
        {**RAINY, "key": "H"},  # not one of the 12 keys
        {**RAINY, "density": 0},
        {**RAINY, "density": 7},
        {**RAINY, "spread": 0},
        {**RAINY, "spread": 4},
        {**RAINY, "velocity": 0},
        {**RAINY, "velocity": 128},
        {**RAINY, "tone": -1},
        {**RAINY, "tone": 101},
        {**RAINY, "space": -1},
        {**RAINY, "space": 101},
        {**RAINY, "strum_ms": -1},
        {**RAINY, "strum_ms": 201},
        {**RAINY, "attack_ms": -1},
        {**RAINY, "attack_ms": 2001},
        {**RAINY, "ring_s": 0.4},
        {**RAINY, "ring_s": 10.1},
        {**RAINY, "sustain_pedal": "maybe"},  # not a boolean
        {**RAINY, "instrument": "violin"},  # not one of the 4
        {**RAINY, "layer": "violin"},
        {**RAINY, "layer_level": 0},
        {**RAINY, "layer_level": 110},
        {**RAINY, "layer_level": 55},  # between two steps of 10
    ]
    for body in bad_bodies:
        r = client.post("/presets", json=body)
        assert r.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT, body
    assert client.get("/presets").json() == []  # nothing was stored


def test_unknown_field_is_rejected(client):
    r = client.post("/presets", json={**RAINY, "color": "red"})
    assert r.status_code == 422
    assert r.json()["detail"][0]["type"] == "extra_forbidden"


def test_missing_preset_is_404(client):
    for method in ("GET", "PATCH", "DELETE"):
        body = {} if method == "PATCH" else None  # PATCH must pass validation first
        r = client.request(method, "/presets/999", json=body)
        assert r.status_code == 404, method
        assert r.json() == {"detail": "Preset not found"}


def test_patch_changes_only_sent_fields(client):
    created = client.post("/presets", json=RAINY).json()
    r = client.patch(f"/presets/{created['id']}", json={"density": 6})
    assert r.status_code == 200
    assert r.json() == {**created, "density": 6}
    r = client.patch(f"/presets/{created['id']}", json={"density": 0})
    assert r.status_code == 422


def test_patch_null_keeps_the_old_value(client):
    pid = client.post("/presets", json=RAINY).json()["id"]
    assert client.patch(f"/presets/{pid}", json={"name": None}).status_code == 200
    assert client.get(f"/presets/{pid}").json()["name"] == "Rainy night"


def test_delete_then_404(client):
    pid = client.post("/presets", json=RAINY).json()["id"]
    r = client.delete(f"/presets/{pid}")
    assert r.status_code == status.HTTP_204_NO_CONTENT
    assert r.content == b""
    assert client.get(f"/presets/{pid}").status_code == 404
    assert client.delete(f"/presets/{pid}").status_code == 404


def test_each_test_starts_empty(client):
    assert client.get("/presets").json() == []
