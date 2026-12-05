# GET /chord-map over HTTP. The chords themselves are checked in test_chords.py.
#   mode, key: valid | missing | not in the list | a key that needs URL encoding (F#)
#   density: 0 | 1-6 | 7 | left out (4)      spread: 0 | 1-3 | 4 | left out (2)
#   parameters: only known ones | an unknown one ("tempo")
from app.main import FRONTEND_ORIGIN
from app.seed import SEED

C4 = 60 - 36  # where middle C sits in the list, which starts at C2


def test_chord_map_returns_every_key(client):
    params = {"mode": "bright", "key": "C", "density": 3, "spread": 1}
    r = client.get("/chord-map", params=params)
    assert r.status_code == 200
    body = r.json()
    assert {k: body[k] for k in params} == params
    assert body["scale"] == "C Major"
    assert body["note_names"] == [
        *("C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")
    ]
    assert len(body["chords"]) == 61
    assert body["chords"][C4] == {
        "pressed": 60,
        "root": 60,
        "numeral": "I",
        "role": "home",
        "notes": [60, 64, 67],
        "next_chords": [
            {"press": 65, "numeral": "IV", "reason": "lifts away from home"},
            {"press": 55, "numeral": "V", "reason": "builds tension"},
            {"press": 57, "numeral": "vi", "reason": "turns wistful"},
        ],
    }


def test_the_map_names_the_notes_for_its_key(client):
    # Soft rain's Dreamy in D: D Lydian has G#, so the notes outside it are sharps too.
    body = client.get("/chord-map", params={"mode": "dreamy", "key": "D"}).json()
    assert body["note_names"] == [
        *("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
    ]


def test_density_and_spread_have_the_preset_defaults(client):
    body = client.get("/chord-map", params={"mode": "dark", "key": "A"}).json()
    assert (body["density"], body["spread"]) == (4, 2)
    assert all(len(chord["notes"]) == 4 for chord in body["chords"])


def test_a_sharp_key_works_when_the_client_encodes_it(client):
    # In a URL a bare # starts the fragment, so clients send F%23. params= does that.
    r = client.get("/chord-map", params={"mode": "bright", "key": "F#"})
    assert r.status_code == 200
    assert r.json()["scale"] == "F# Major"
    assert client.get("/chord-map?mode=bright&key=F%23").json() == r.json()


def test_limits_are_inclusive(client):
    for density, spread in ((1, 1), (6, 3)):
        params = {"mode": "tense", "key": "Bb", "density": density, "spread": spread}
        r = client.get("/chord-map", params=params)
        assert r.status_code == 200, params
        assert all(len(chord["notes"]) == density for chord in r.json()["chords"])


def test_invalid_queries_are_422(client):
    good = {"mode": "bright", "key": "C"}
    bad_queries = [
        ({"key": "C"}, "mode"),  # mode missing
        ({"mode": "bright"}, "key"),  # key missing
        ({**good, "mode": "sad"}, "mode"),  # not one of the 9 modes
        ({**good, "key": "H"}, "key"),  # not one of the 12 keys
        ({**good, "key": "c"}, "key"),  # the names are case-sensitive
        ({**good, "density": 0}, "density"),
        ({**good, "density": 7}, "density"),
        ({**good, "density": "many"}, "density"),
        ({**good, "spread": 0}, "spread"),
        ({**good, "spread": 4}, "spread"),
        ({**good, "tempo": 120}, "tempo"),  # unknown parameter
    ]
    for params, field in bad_queries:
        r = client.get("/chord-map", params=params)
        assert r.status_code == 422, params
        assert r.json()["detail"][0]["loc"] == ["query", field], params


def test_a_bare_sharp_is_cut_off_by_the_url_rules(client):
    # "?mode=bright&key=F#" reaches the server as key=F, so the map is F major's.
    assert client.get("/chord-map?mode=bright&key=F#").json()["scale"] == "F Major"


def test_chord_map_saves_nothing(client):
    before = client.get("/presets").json()
    r = client.get("/chord-map", params={"mode": "jazzy", "key": "Eb"})
    assert r.status_code == 200
    assert client.get("/presets").json() == before == []


def test_every_demo_preset_has_a_chord_map(client):
    for preset in SEED:
        params = {k: preset[k] for k in ("mode", "key", "density", "spread")}
        r = client.get("/chord-map", params=params)
        assert r.status_code == 200, preset["name"]
        assert all(len(c["notes"]) == preset["density"] for c in r.json()["chords"])


def test_the_frontend_may_read_the_chord_map(client):
    r = client.get(
        "/chord-map",
        params={"mode": "bright", "key": "C"},
        headers={"Origin": FRONTEND_ORIGIN},
    )
    assert r.headers["access-control-allow-origin"] == FRONTEND_ORIGIN
