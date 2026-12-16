"""The guitars' fret noise: the small sounds of a guitarist's fingers, and the switch
that turns them off. A string that is let go makes a noise, and a hand that moves to a
chord further away slides on the strings. Stand-in recordings (conftest.py) say which
noise played; the last test looks at the real files.
#   sound: a guitar | another, with a guitar as its layer or not
#   switch: on (at first) | off, remembered by this browser
#   let go: key released | held by a pedal | the note has died away
#   slide: a chord further away | near | the same; in time | too soon | too late"""

from pathlib import Path

import pytest
from conftest import App, file_note, serve_stand_ins, which
from playwright.sync_api import expect
from test_instruments import choose_layer, ready, sound_menu
from test_piano import played
from test_record import notes_of, read_midi, saved, take

PUBLIC = Path(__file__).parents[1] / "public"
C_MAJOR = {"mode": "bright", "key": "C", "density": 3, "spread": 1}
GUITAR = {**C_MAJOR, "instrument": "steel", "ring": 10}
C4, D4, E4, F4, G4 = 60, 62, 64, 65, 67


def switch(app: App):
    return app.kb.get_by_role("button", name="Fret noise", exact=True)


def guitar(make_app, **changes) -> App:
    app = make_app()
    app.play_sound(**{**GUITAR, **changes})
    ready(app)
    app.connect_piano()
    return app


def down(app: App, key: int, wait_ms: int = 0) -> None:
    app.send(0x90, key, 100)
    app.page.wait_for_timeout(wait_ms)


def up(app: App, key: int) -> None:
    app.send(0x80, key, 0)


def noises(app: App) -> list[dict]:
    return [r for r in played(app) if which(r)[0] == "fret-noise"]


def let_go(app: App) -> list[dict]:
    return [r for r in noises(app) if which(r)[1] >= 40]  # named by their note


def slides(app: App) -> list[int]:
    return [which(r)[1] for r in noises(app) if which(r)[1] < 40]  # 1 to 4


# --- the switch --------------------------------------------------------------------


def test_only_a_guitar_shows_the_switch_and_it_starts_on(make_app):
    app = make_app()
    app.play_sound(**C_MAJOR, instrument="piano")
    expect(switch(app)).to_have_count(0)
    for name in ("nylon", "steel"):
        sound_menu(app).select_option(name)
        expect(switch(app)).to_have_attribute("aria-pressed", "true")
    expect(switch(app)).to_have_accessible_description(
        "The sounds of a guitarist's fingers: sliding to the next chord and letting"
        " the strings go."
    )
    sound_menu(app).select_option("harp")
    expect(switch(app)).to_have_count(0)
    choose_layer(app, "nylon")  # a guitar under the harp has it too
    expect(switch(app)).to_be_visible()


def test_off_means_no_noise_and_the_browser_remembers_it(make_app):
    app = guitar(make_app)
    switch(app).click()
    expect(switch(app)).to_have_attribute("aria-pressed", "false")
    down(app, C4, 400)
    up(app, C4)
    down(app, G4, 100)
    up(app, G4)
    assert len(played(app)) == 6 and noises(app) == []  # the notes, and only they
    # Like the arpeggio, the choice is this browser's: no preset holds it.
    app.page.reload()
    sound_menu(app).select_option("steel")
    expect(switch(app)).to_have_attribute("aria-pressed", "false")
    assert all("noise" not in field for p in app.backend.presets() for field in p)
    switch(app).click()
    expect(switch(app)).to_have_attribute("aria-pressed", "true")


# --- letting the strings go --------------------------------------------------------


def test_each_string_makes_its_noise_when_the_key_is_released(make_app):
    app = guitar(make_app)
    down(app, C4, 200)
    assert noises(app) == []  # not while the key is held
    up(app, C4)
    # C4, E4 and G4, each from the nearest of the five recordings, at its own pitch.
    heard = [which(r) for r in let_go(app)]
    assert [recorded for _, recorded, _ in heard] == [57, 63, 63]
    assert [round(note, 4) for *_, note in heard] == [60, 64, 67]
    # The fingers leave the strings one after the other.
    first, second, third = [r["start"] for r in let_go(app)]
    assert (second - first, third - second) == pytest.approx((0.012, 0.012))


def test_a_string_that_rang_for_longer_makes_a_quieter_noise(make_app):
    app = guitar(make_app)
    levels = "n => window.__audio.gains.slice(n).map(g => g.gain.value)"
    for hold_ms in (300, 1500):
        before, peaks = len(played(app)), app.peak_count()
        down(app, C4, hold_ms)
        gains = len(app.js(levels, 0))
        up(app, C4)
        note, *_, first, _, _ = played(app)[before:]
        held = first["start"] - note["start"]
        # It follows how loud the note was, and is 7 dB less for each second it rang.
        expected = app.peaks(peaks)[0] * 0.5 * 10 ** (-7 * held / 20)
        assert app.js(levels, gains) == pytest.approx([expected] * 3, rel=1e-3)


def test_a_pedal_holds_the_noise_back_until_it_comes_up(make_app):
    app = guitar(make_app)
    app.send(0xB0, 64, 127)  # the piano's own pedal, all the way down
    down(app, C4, 200)
    up(app, C4)
    assert noises(app) == []
    app.send(0xB0, 64, 0)
    assert len(let_go(app)) == 3
    app.send(0xB0, 64, 0)  # up already: nothing more to let go
    assert len(let_go(app)) == 3


def test_a_half_pressed_pedal_fades_the_strings_without_a_noise(make_app):
    app = guitar(make_app)
    app.send(0xB0, 64, 64)  # partly down: the notes fade, more slowly
    down(app, C4, 200)
    up(app, C4)
    assert noises(app) == []
    app.send(0xB0, 64, 0)  # up: they were fading already
    assert noises(app) == []


def test_a_string_an_arpeggio_plays_twice_is_let_go_once(make_app):
    app = guitar(make_app, strum=50)
    app.kb.get_by_role("button", name="Arpeggio", exact=True).click()
    down(app, C4, 500)
    assert len(played(app)) == 5  # C4 E4 G4 E4 C4, on three strings
    up(app, C4)
    assert len(let_go(app)) == 3


def test_strings_that_ring_out_by_themselves_make_no_noise(make_app):
    app = guitar(make_app, ring=0.5)
    down(app, C4, 900)  # held until after the notes have died away
    up(app, C4)
    assert noises(app) == []
    app.play_sound(**GUITAR, pedal=True)  # the preset's pedal: never let go
    down(app, C4, 200)
    up(app, C4)
    assert let_go(app) == []


# --- sliding to the next chord -----------------------------------------------------


def test_the_hand_slides_only_to_a_chord_further_away(make_app):
    app = guitar(make_app)
    for key, so_far in (
        (C4, []),  # the first chord: the hand comes from nowhere
        (C4, []),  # the same chord again
        (D4, []),  # two semitones up: another finger reaches it
        (F4, [1]),  # three semitones
        (C4, [1, 2]),  # and back down, with the next recording
        (G4, [1, 2, 3]),
        (C4, [1, 2, 3, 4]),
        (G4, [1, 2, 3, 4, 1]),  # the four in turn
    ):
        down(app, key, 400)
        up(app, key)
        assert slides(app) == so_far, key


def test_no_slide_in_fast_playing_or_after_a_rest(make_app):
    app = guitar(make_app)
    down(app, C4)
    down(app, G4, 4300)  # at once: one position of the hand
    down(app, 72)  # a fourth higher, after a rest of more than 4 s
    assert slides(app) == []
    app.page.wait_for_timeout(500)
    down(app, 48)
    assert slides(app) == [1]


def test_the_slide_starts_with_the_chord_and_is_no_note(make_app):
    app = guitar(make_app)
    down(app, C4, 400)
    up(app, C4)
    before = len(played(app))
    down(app, G4)
    slide, *chord = played(app)[before:]
    assert which(slide)[:2] == ("fret-noise", 1)
    assert [which(r)[0] for r in chord] == ["steel"] * 3
    assert slide["start"] == chord[0]["start"]
    up(app, G4)
    # A take's MIDI file lists the notes, not the noises.
    app.focus_page()
    take(app, "a")
    notes = notes_of(read_midi(saved(app, "Save MIDI")[1]))
    assert [note for note, *_ in notes] == [60, 64, 67]


def test_only_the_guitars_have_it(make_app):
    app = guitar(make_app, instrument="piano")
    choose_layer(app, "nylon")
    down(app, C4, 400)
    up(app, C4)
    down(app, G4)
    # The piano's three strings are silent: only the nylon guitar's are let go.
    assert len(let_go(app)) == 3 and slides(app) == [1]
    up(app, G4)
    app.kb.get_by_label("Layer", exact=True).select_option("none")
    so_far = len(noises(app))
    down(app, C4, 400)
    up(app, C4)
    assert len(noises(app)) == so_far


def test_tone_darkens_the_noise_too(make_app):
    app = guitar(make_app, tone=0)
    cut_at = "n => window.__audio.filters.slice(n).map(f => f.frequency.value)"
    down(app, C4, 200)
    count = len(app.js(cut_at, 0))
    up(app, C4)
    assert app.js(cut_at, count) == [1000] * 3
    app.play_sound(**GUITAR, tone=100)
    down(app, C4, 200)
    count = len(app.js(cut_at, 0))
    up(app, C4)
    assert app.js(cut_at, count) == [20000] * 3


# --- the recordings ----------------------------------------------------------------


def test_without_its_noises_a_guitar_does_not_load_and_the_page_says_so(
    make_app,
):
    def missing(route):
        if route.request.url.endswith("/fret-noise/slide-3.mp3"):
            route.fulfill(status=404)
        else:
            serve_stand_ins(route)

    app = make_app(recordings=missing)
    app.play_sound(**GUITAR)
    expect(app.kb.locator(".sound-menu [role=status]")).to_have_text(
        "The acoustic guitar didn't load, so the synth plays. Reload the page to try"
        " again."
    )
    app.focus_page()
    app.press("a")
    assert app.osc_count() == 9 and played(app) == []


@pytest.mark.parametrize(
    ("folder", "notes", "credits"),
    [
        ("nylon", list(range(40, 83, 2)), ["Meta Nylon Guitar"]),
        ("steel", list(range(40, 85, 2)), ["Meta Steel Guitar"]),
        (
            "fret-noise",
            [40, 48, 57, 63, 72],
            ["Shinyguitar by Karoryfer Lecolds", '"Fret Noise" by JohnLaVine333'],
        ),
    ],
)
def test_the_real_files_are_all_there_with_licence_and_credit(folder, notes, credits):
    files = [p.name for p in (PUBLIC / folder).glob("*.mp3")]
    assert sorted(file_note(n) for n in files if not n.startswith("slide")) == notes
    slide_files = sorted(n for n in files if n.startswith("slide"))
    wanted = [f"slide-{i}.mp3" for i in (1, 2, 3, 4)] if folder == "fret-noise" else []
    assert slide_files == wanted
    licence = (PUBLIC / folder / "LICENSE-CC0-1.0.txt").read_text()
    assert "CC0 1.0 Universal" in licence
    for readme in (PUBLIC / folder / "README.md", PUBLIC.parents[1] / "README.md"):
        for credit in credits:
            assert credit in readme.read_text(), (readme, credit)
