"""The Sound menu and the Classical piano: recordings of a real grand piano, or the
synth. Most piano tests serve stand-in recordings: short tones whose length says
which note each stands for (1000 + the note's number of samples), so the tests are
quick and can tell exactly which recording played. The last ones load the real
files. The synth's own sound is checked by the other test files, which choose it.
#   choice: none yet (the piano) | piano | synth, and after a reload
#   recordings: loaded | still loading | failed | the real files
#   notes: in the middle | the lowest (C1) and highest (C8) a chord reaches"""

import io
import math
import re
import struct
import wave
from pathlib import Path

import pytest
from conftest import SOUND_KEY, App, peak_for, signed_in
from playwright.sync_api import expect

PIANO_DIR = Path(__file__).parents[1] / "public" / "piano"
NAMES = ["C", "Ds", "Fs", "A"]  # how the files write C, D#, F# and A
RECORDED = list(range(24, 109, 3))  # every third note, C1 to C8
STAND_IN = 1000
C_MAJOR = {"mode": "bright", "key": "C", "density": 3, "spread": 1}


def recorded_note(file_name: str) -> int:
    """ "C4.mp3" is 60, "Ds4.mp3" is 63."""
    found = re.fullmatch(r"(C|Ds|Fs|A)(\d)\.mp3", file_name)
    assert found, file_name
    return 12 * (int(found[2]) + 1) + 3 * NAMES.index(found[1])


def stand_in(note: int) -> bytes:
    """A short tone as a WAV file, 1000 + note samples long."""
    out = io.BytesIO()
    with wave.open(out, "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(44100)
        samples = (int(8000 * math.sin(i / 5)) for i in range(STAND_IN + note))
        file.writeframes(b"".join(struct.pack("<h", s) for s in samples))
    return out.getvalue()


def serve_stand_ins(route) -> None:
    name = route.request.url.rsplit("/", 1)[1]
    route.fulfill(
        status=200, content_type="audio/wav", body=stand_in(recorded_note(name))
    )


def piano_page(new_page, backend, recordings=serve_stand_ins) -> App:
    """The page as a new visitor opens it, signed in, with no sound chosen yet."""
    page = new_page(sound=None)
    if recordings:
        page.route("**/piano/*.mp3", recordings)
    return App(signed_in(page, backend), backend).open()


def menu(app: App):
    return app.kb.get_by_label("Sound", exact=True)


def status(app: App):
    return app.kb.locator(".sound-menu [role=status]")


def ready(app: App, timeout: int = 5_000) -> None:
    expect(app.kb.locator(".sound-menu")).to_have_attribute(
        "data-piano", "ready", timeout=timeout
    )


def played(app: App, since: int = 0) -> list[dict]:
    return app.js("n => window.__audio.recordings.slice(n)", since)


def wait_for_recordings(app: App, count: int) -> None:
    app.page.wait_for_function(f"window.__audio.recordings.length >= {count}")


def sounding(record: dict) -> float:
    """The note a stand-in plays: its own note, moved by how fast it plays."""
    return record["length"] - STAND_IN + 12 * math.log2(record["rate"])


def nearest_recorded(note: int) -> int:
    return min(108, max(24, 24 + 3 * round((note - 24) / 3)))


def test_a_new_visitor_hears_the_piano(new_page, backend):
    app = piano_page(new_page, backend)
    expect(menu(app)).to_have_value("piano")
    expect(menu(app).locator("option:checked")).to_have_text("Classical piano")
    ready(app)
    expect(status(app)).to_have_text("")
    app.play_sound(**C_MAJOR)
    app.page.keyboard.down("a")
    wait_for_recordings(app, 3)
    records = played(app)
    assert [round(sounding(r), 4) for r in records] == [60, 64, 67]  # C4 E4 G4
    # Each from the nearest recording: C4 itself, D#4 a semitone up, F#4 likewise.
    assert [r["length"] - STAND_IN for r in records] == [60, 63, 66]
    assert app.osc_count() == 0  # no synth
    app.page.keyboard.up("a")
    assert all(r["stops"] == 2 for r in played(app))  # released early, as the synth
    assert app.errors == []


def test_every_note_plays_the_nearest_recording(new_page, backend):
    app = piano_page(new_page, backend)
    ready(app)
    # Dark adds a note an octave below; with Spread 3 a chord reaches C1 from C2
    # and C8 from C7: the lowest and highest notes there are recordings for.
    app.play_sound(mode="dark", key="C", density=6, spread=3)
    chords = backend.get("/chord-map?mode=dark&key=C&density=6&spread=3")["chords"]
    every_note = []
    for key, pressed in (("C2", 36), ("C7", 96), ("E4", 64), ("B5", 83)):
        expected = chords[pressed - 36]["notes"]  # what the backend says it plays
        before = len(played(app))
        app.key(key).scroll_into_view_if_needed()
        app.key(key).click()
        wait_for_recordings(app, before + len(expected))
        notes = []
        for record in played(app, before):
            note = sounding(record)
            recorded = record["length"] - STAND_IN
            assert abs(note - round(note)) < 1e-4  # a real note, not between two
            assert recorded in RECORDED
            assert recorded == nearest_recorded(round(note)), (note, recorded)
            assert abs(note - recorded) < 1 + 1e-4  # tuned by a semitone at most
            notes.append(round(note))
        assert sorted(notes) == expected, key
        every_note += notes
    assert min(every_note) == 24 and max(every_note) >= 100


def test_the_settings_shape_the_piano_as_they_shape_the_synth(new_page, backend):
    app = piano_page(new_page, backend)
    ready(app)
    app.play_sound(**C_MAJOR, velocity=100, strum=50, attack=200, ring=3, tone=20)
    peaks_before = app.peak_count()
    app.page.keyboard.down("a")
    wait_for_recordings(app, 3)
    app.page.wait_for_timeout(200)  # the strum's later notes
    records = played(app)
    # Loudness: the same peak as the synth's, from velocity and the chord's size.
    assert app.peaks(peaks_before) == pytest.approx([peak_for(100, 3)] * 3)
    # Strum: each note 50 ms after the one below it.
    starts = [r["start"] - records[0]["start"] for r in records]
    assert [round(s, 6) for s in starts] == [0, 0.05, 0.1]
    # Attack and ring: planned to end 0.2 + 3 s after it starts, before the release.
    assert all(r["stops"] == 1 for r in records)
    assert all(abs(r["stopAt"] - r["start"] - 3.3) < 1e-6 for r in records)
    app.page.keyboard.up("a")
    dark = app.js("window.__audio.filters.map(f => f.frequency.value)")[0]
    # Tone: more of it lets more of the high sound through.
    app.play_sound(**C_MAJOR, velocity=100, tone=90)
    filters_before = app.js("window.__audio.filters.length")
    app.press("a")
    bright = app.js(f"window.__audio.filters[{filters_before}].frequency.value")
    assert bright > 2 * dark


def test_the_synth_is_one_choice_away_and_stays_after_a_reload(new_page, backend):
    app = piano_page(new_page, backend)
    ready(app)
    menu(app).select_option("synth")
    expect(menu(app).locator("option:checked")).to_have_text("Synth")
    app.play_sound(**C_MAJOR)
    app.press("a")
    assert app.osc_count() == 9 and played(app) == []
    app.page.reload()
    expect(menu(app)).to_have_value("synth")
    assert app.js(f"localStorage.getItem('{SOUND_KEY}')") == "synth"
    # And back: the piano loads again and plays.
    menu(app).select_option("piano")
    ready(app)
    app.focus_page()
    app.press("a")
    wait_for_recordings(app, 1)


def test_until_the_piano_has_loaded_the_synth_plays(new_page, backend):
    held = []
    app = piano_page(new_page, backend, recordings=lambda route: held.append(route))
    expect(status(app)).to_have_text("Loading the piano…")
    app.play_sound(**C_MAJOR)
    app.press("a")
    assert app.osc_count() == 9 and played(app) == []  # a key always sounds
    for route in held:
        serve_stand_ins(route)
    ready(app)
    expect(status(app)).to_have_text("")
    app.press("a")
    wait_for_recordings(app, 3)  # the piano, as soon as it is there
    assert app.osc_count() == 9


def test_if_the_piano_fails_to_load_the_page_says_so_and_plays_the_synth(
    new_page, backend
):
    def missing(route):
        if route.request.url.endswith("/A4.mp3"):
            route.fulfill(status=404)
        else:
            serve_stand_ins(route)

    app = piano_page(new_page, backend, recordings=missing)
    expect(status(app)).to_have_text(
        "The piano didn't load, so the synth plays. Reload the page to try again."
    )
    app.play_sound(**C_MAJOR)
    app.press("a")
    assert app.osc_count() == 9 and played(app) == []
    assert app.errors == []


def test_the_menu_is_labelled_and_never_plays(new_page, backend):
    app = piano_page(new_page, backend)
    expect(menu(app)).to_be_visible()  # found by its label, Sound
    # No "?" beside it: the README and the recordings' folder credit them.
    expect(app.kb.get_by_role("button", name="About Sound")).to_have_count(0)
    # Typing in the menu picks an option, as menus do; it never plays a note.
    menu(app).focus()
    app.page.keyboard.press("s")
    app.page.keyboard.press("a")
    app.page.wait_for_timeout(200)
    assert app.osc_count() == 0 and played(app) == []


def test_the_menu_looks_like_the_buttons_beside_it(new_page, backend):
    app = piano_page(new_page, backend)
    looks = """(element) => {
        const s = getComputedStyle(element);
        return [s.fontFamily, s.fontWeight, s.fontSize, s.textTransform,
                s.letterSpacing, s.borderTopWidth, s.borderTopStyle,
                s.borderTopColor, s.color, element.getBoundingClientRect().height];
    }"""
    button = app.kb.get_by_role("button", name="Octave down", exact=True)
    assert menu(app).evaluate(looks) == button.evaluate(looks)


def test_the_real_recordings_are_all_there_with_their_licence():
    names = sorted(p.name for p in PIANO_DIR.glob("*.mp3"))
    assert sorted(recorded_note(n) for n in names) == RECORDED  # 29 notes
    licence = (PIANO_DIR / "LICENSE-Salamander-Grand-Piano.txt").read_text()
    assert "Attribution 3.0 Unported" in licence
    readme = (PIANO_DIR / "README.md").read_text()
    assert "Alexander Holm" in readme and "CC BY 3.0" in readme
    # The project's README credits them too, as the page has no note for it.
    readme = (PIANO_DIR.parents[2] / "README.md").read_text()
    assert "Salamander Grand Piano by Alexander Holm" in readme


def test_the_real_recordings_load_and_play_about_as_loud_as_the_synth(
    new_page, backend
):
    app = piano_page(new_page, backend, recordings=None)
    ready(app, timeout=30_000)
    app.play_sound(**C_MAJOR)
    app.reset_loudest()
    app.page.keyboard.down("a")
    wait_for_recordings(app, 3)
    app.page.wait_for_timeout(600)
    piano = app.average()
    app.page.keyboard.up("a")
    # Only the first 10 seconds of each recording are kept (a note's longest ring).
    assert all(9.9 < r["seconds"] <= 10 for r in played(app))
    app.page.wait_for_timeout(800)  # the release fades out
    menu(app).select_option("synth")
    app.focus_page()
    app.reset_loudest()
    app.page.keyboard.down("a")
    app.page.wait_for_timeout(600)
    synth = app.average()
    app.page.keyboard.up("a")
    print(f"average level: piano {piano:.4f}, synth {synth:.4f}")
    assert 0.5 < piano / synth < 2  # within 6 dB of each other
