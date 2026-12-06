# PresetUpdate repeats every limit from PresetBase by hand, so each one needs its own
# check: the same partitions as POST in test_presets.py, sent through PATCH.
RAINY = {"name": "Rainy night", "mode": "dreamy", "key": "D"}


def test_patch_invalid_bodies_are_422(client):
    created = client.post("/presets", json=RAINY).json()
    bad_bodies = [
        {"name": ""},  # too short
        {"name": "   "},  # whitespace is stripped first
        {"name": "x" * 61},  # one over the limit
        {"mode": "sad"},  # not one of the 9 modes
        {"key": "H"},  # not one of the 12 keys
        {"density": 0},
        {"density": 7},
        {"spread": 0},
        {"spread": 4},
        {"velocity": 0},
        {"velocity": 128},
        {"tone": -1},
        {"tone": 101},
        {"space": -1},
        {"space": 101},
        {"strum_ms": -1},
        {"strum_ms": 201},
        {"attack_ms": -1},
        {"attack_ms": 2001},
        {"ring_s": 0.4},
        {"ring_s": 10.1},
        {"sustain_pedal": "maybe"},  # not a boolean
        {"instrument": "violin"},  # not one of the 4
        {"layer": "violin"},
        {"layer_level": 0},
        {"layer_level": 110},
        {"layer_level": 55},  # between two steps of 10
        {"color": "red"},  # unknown field
        {"id": 99},  # the id can't be changed
    ]
    for body in bad_bodies:
        r = client.patch(f"/presets/{created['id']}", json=body)
        assert r.status_code == 422, body
    assert client.get(f"/presets/{created['id']}").json() == created  # nothing changed


def test_patch_limits_are_inclusive(client):
    pid = client.post("/presets", json=RAINY).json()["id"]
    lowest = {
        "name": "x",
        "density": 1,
        "spread": 1,
        "velocity": 1,
        "tone": 0,
        "space": 0,
        "strum_ms": 0,
        "attack_ms": 0,
        "ring_s": 0.5,
        "sustain_pedal": False,
        "instrument": "harp",
        "layer": "none",
        "layer_level": 10,
    }
    highest = {
        "name": "x" * 60,
        "density": 6,
        "spread": 3,
        "velocity": 127,
        "tone": 100,
        "space": 100,
        "strum_ms": 200,
        "attack_ms": 2000,
        "ring_s": 10,
        "sustain_pedal": True,
        "instrument": "strings",
        "layer": "piano",
        "layer_level": 100,
    }
    for body in (lowest, highest):
        r = client.patch(f"/presets/{pid}", json=body)
        assert r.status_code == 200, body
        assert {k: r.json()[k] for k in body} == body


def test_patch_strips_whitespace_from_the_name(client):
    pid = client.post("/presets", json=RAINY).json()["id"]
    assert (
        client.patch(f"/presets/{pid}", json={"name": "  Soft  "}).json()["name"]
        == "Soft"
    )
