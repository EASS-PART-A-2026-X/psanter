"""How hard a key is pressed, and the MIDI piano.

The piano here is a stand-in that sends the same three numbers a real one sends for
each key. These check the page's handling, not a cable or a real instrument.
"""

import itertools

import pytest
from conftest import App, hz, peak_for
from playwright.sync_api import expect

ONE_NOTE = {"mode": "bright", "key": "C", "density": 1, "spread": 1, "velocity": 80}


def peaks_reach(app, count: int) -> None:
    """Wait until the synth has been asked for `count` notes in all."""
    app.page.wait_for_function("n => window.__audio.peaks.length >= n", arg=count)


def test_a_letter_key_plays_at_the_sounds_own_velocity(app):
    # Strength 100 is a letter key: velocity × 100 / 100, the sound's own.
    app.play_sound(**ONE_NOTE)
    app.press("a")
    peaks_reach(app, 1)
    assert app.peaks() == [pytest.approx(peak_for(80))]
    # Nothing on the page says how hard: the sound does.
    expect(app.kb.get_by_text("Pressed at strength")).to_have_count(0)


def test_a_click_low_on_a_key_is_harder_than_one_higher_up(app):
    app.play_sound(**ONE_NOTE)
    app.key("C4").scroll_into_view_if_needed()  # all of the key, top to bottom

    def click_at(part_of_height: float) -> None:
        box = app.key("C4").bounding_box()  # read again: the page may have scrolled
        app.page.mouse.move(
            box["x"] + box["width"] / 2, box["y"] + box["height"] * part_of_height
        )
        app.page.mouse.down()
        app.page.mouse.up()

    # The strength goes from 127 at the bottom of the key to 1 at the top, and
    # scales the sound's velocity: 80 × 124 / 100, then 80 × 101 / 100.
    click_at(0.97)
    peaks_reach(app, 1)
    click_at(0.70)
    peaks_reach(app, 2)
    low_click, higher_click = app.peaks()
    assert low_click == pytest.approx(peak_for(80 * 124 / 100))
    assert higher_click == pytest.approx(peak_for(80 * 101 / 100))


def test_piano_plugged_in_after_connecting_is_found(app):
    assert app.midi_status.inner_text() == ""  # nothing to say before MIDI is asked for
    app.kb.get_by_role("button", name="Connect a MIDI piano").click()
    expect(app.midi_status).to_have_text(
        "No MIDI piano found. Plug it in: it connects by itself."
    )
    app.js("window.__midi.plug('Late Piano')")
    expect(app.midi_status).to_have_text("Connected: Late Piano")
    assert app.send(0x90, 60, 90, piano="Late Piano")  # it is being listened to
    expect(app.key("C4")).to_have_attribute("aria-pressed", "true")


def test_a_harder_press_on_the_piano_is_louder(app):
    app.play_sound(**ONE_NOTE)
    app.connect_piano()
    strengths = (1, 20, 64, 100, 127)
    for played, strength in enumerate(strengths, start=1):
        app.send(0x90, 60, strength)
        peaks_reach(app, played)
        app.send(0x80, 60, 0)
    peaks = app.peaks()
    # Each at the strength the piano sent: 80 × strength / 100, and never below
    # velocity 1 (strength 1 would give 0.8).
    assert peaks == [pytest.approx(peak_for(max(1, 80 * s / 100))) for s in strengths]
    assert all(a < b for a, b in itertools.pairwise(peaks)), peaks
    assert peaks[3] == pytest.approx(peak_for(80))  # strength 100 is a letter key
    assert peaks[4] <= peak_for(127)  # and nothing is louder than velocity 127
    assert app.js("window.__audio.contexts[0].state") == "running"


def test_both_ways_a_piano_says_released(app):
    app.play_sound(**ONE_NOTE)
    app.connect_piano()
    app.send(0x90, 62, 90)
    expect(app.key("D4")).to_have_attribute("aria-pressed", "true")
    app.send(0x90, 62, 0)  # a note-on with strength 0
    expect(app.key("D4")).to_have_attribute("aria-pressed", "false")
    app.send(0x93, 64, 90)  # another channel
    app.send(0x83, 64, 0)  # a note-off
    expect(app.key("E4")).to_have_attribute("aria-pressed", "false")
    assert [round(o["freq"], 1) for o in app.oscs()][::3] == [hz(62), hz(64)]
    assert all(o["stops"] == 2 for o in app.oscs())


def test_the_pianos_sustain_pedal(app):
    app.play_sound(**ONE_NOTE)
    app.connect_piano()
    app.send(0xB0, 64, 127)  # pedal down
    app.send(0x90, 60, 90)
    app.send(0x80, 60, 0)
    assert all(o["stops"] == 1 for o in app.oscs())  # still ringing
    app.send(0xB0, 64, 0)  # pedal up
    assert all(o["stops"] == 2 for o in app.oscs())


def fade_for(depth: float, ring: float = 8) -> float:
    """How long a released note fades with the pedal `depth` down (0 to 1): from a
    release's 0.45 s (up) to the note's whole ring (down), in even steps to the ear,
    each step of the pedal multiplying the time (sound.ts)."""
    return 0.45 * (ring / 0.45) ** depth


def test_a_half_damper_pedal_lets_notes_fade_partway(app):
    """A pedal that says how far down it is: partly down, a released note fades more
    slowly than with the pedal up, and the further down, the nearer its whole ring,
    as a piano's dampers only brush the strings."""
    app.play_sound(**ONE_NOTE, ring=8)
    app.connect_piano()

    def released_with_the_pedal_at(value: int) -> dict:
        app.send(0xB0, 64, value)
        before = app.osc_count()
        app.send(0x90, 60, 90)
        app.send(0x80, 60, 0)
        return app.oscs(before)[0]  # the note's first oscillator

    # The ends of the pedal's travel count as up and down: at rest, a pedal may
    # still send a little.
    for value, depth in ((4, 0), (36, 0.25), (64, 0.5), (92, 0.75)):
        note = released_with_the_pedal_at(value)
        assert note["stops"] == 2, value  # fading
        # It stops 0.05 s after its fade, which starts at most 0.05 s after the note.
        assert fade_for(depth) + 0.04 < note["lastStop"] < fade_for(depth) + 0.12, value
    assert released_with_the_pedal_at(124)["stops"] == 1  # down: it rings on


def test_lifting_the_pedal_fades_its_notes_sooner_and_pressing_brings_none_back(app):
    app.play_sound(**ONE_NOTE, ring=8)
    app.connect_piano()
    app.send(0xB0, 64, 127)  # down
    app.send(0x90, 60, 90)
    app.send(0x80, 60, 0)

    def note() -> dict:
        return app.oscs()[0]

    assert note()["stops"] == 1  # the pedal holds it
    app.send(0xB0, 64, 64)  # lifted halfway: it starts to fade
    assert note()["stops"] == 2
    assert note()["lastStop"] == pytest.approx(fade_for(0.5) + 0.05, abs=0.1)
    # Down again, all the way or partly: what has faded can't come back, as on a
    # piano, so the fade stays as it was.
    app.send(0xB0, 64, 127)
    app.send(0xB0, 64, 92)
    assert note()["stops"] == 2
    app.send(0xB0, 64, 36)  # lifted further: it fades sooner
    assert note()["stops"] == 3
    assert note()["lastStop"] == pytest.approx(fade_for(0.25) + 0.05, abs=0.1)
    app.send(0xB0, 64, 0)  # up: as fast as a released key
    assert note()["stops"] == 4
    assert note()["lastStop"] == pytest.approx(0.5, abs=0.06)


def test_keys_outside_the_chord_map_play_nothing_and_say_so(app):
    app.play_sound(**ONE_NOTE)
    app.connect_piano()
    for note in (30, 100):
        app.send(0x90, note, 90)
        app.send(0x80, note, 0)
    assert app.osc_count() == 0
    expect(app.midi_status).to_have_text(
        "Keys below C2 or above C7 play nothing for now."
    )
    app.send(0x90, 60, 90)
    expect(app.midi_status).to_have_text("Connected: Test Piano")
    app.send(0x80, 60, 0)


def test_other_midi_messages_are_ignored(app):
    app.play_sound(**ONE_NOTE)
    app.connect_piano()
    app.send(0xF8)  # clock
    app.send(0xFE)  # active sensing
    app.send(0xE0, 0, 64)  # pitch bend
    app.send(0x90, 60)  # a message cut short
    assert app.osc_count() == 0


def test_the_same_key_from_three_places(app):
    app.play_sound(**ONE_NOTE)
    app.connect_piano()
    app.page.keyboard.down("a")
    app.send(0x90, 60, 90)
    box = app.key("C4").bounding_box()
    app.page.mouse.move(box["x"] + 4, box["y"] + 120)
    app.page.mouse.down()
    assert len(app.oscs()) == 9
    app.page.keyboard.up("a")
    app.send(0x80, 60, 0)
    assert (
        app.key("C4").get_attribute("aria-pressed") == "true"
    )  # the mouse still holds it
    app.page.mouse.up()
    expect(app.key("C4")).to_have_attribute("aria-pressed", "false")


def test_unplugging_the_piano_lets_go_of_its_keys(app):
    app.play_sound(**ONE_NOTE)
    app.connect_piano()
    app.send(0xB0, 64, 127)
    app.send(0x90, 65, 90)
    expect(app.key("F4")).to_have_attribute("aria-pressed", "true")
    app.js("window.__midi.unplug('Test Piano')")
    expect(app.midi_status).to_have_text(
        "No MIDI piano found. Plug it in: it connects by itself."
    )
    expect(app.key("F4")).to_have_attribute("aria-pressed", "false")
    app.js("window.__midi.plug('Test Piano')")
    expect(app.midi_status).to_have_text("Connected: Test Piano")
    before = app.osc_count()
    app.send(0x90, 65, 90)
    app.send(0x80, 65, 0)
    assert all(o["stops"] == 2 for o in app.oscs(before))


def test_chords_that_fail_to_load_do_not_drop_the_piano(app):
    app.play_sound(**ONE_NOTE)
    app.connect_piano()
    app.page.route("**/chord-map*", lambda route: route.fulfill(status=500, body="x"))
    app.set_number("density", 2)  # new chords are asked for, and fail
    expect(app.kb.get_by_role("alert")).to_contain_text(
        "The backend failed (error 500)"
    )
    app.send(0x90, 60, 90)
    app.send(0x80, 60, 0)
    assert app.osc_count() == 0  # silent while the chords are out of date
    app.page.unroute("**/chord-map*")
    app.set_number("density", 1)
    expect(app.keys).to_be_visible()
    app.send(0x90, 60, 90)
    app.send(0x80, 60, 0)
    assert len(app.oscs()) == 3
    assert app.midi_status.inner_text() == "Connected: Test Piano"


@pytest.mark.parametrize(
    ("midi", "sentence"),
    [
        (
            "blocked",
            "The browser did not allow MIDI. Allow it for this page and try again.",
        ),
        ("missing", "This browser can't use MIDI. Chrome and Edge can."),
    ],
)
def test_midi_refused_or_missing_gives_a_sentence(new_page, backend, midi, sentence):
    app = App(new_page(midi), backend).open()
    app.kb.get_by_role("button", name="Connect a MIDI piano").click()
    expect(app.midi_status).to_have_text(sentence)
    app.focus_page()
    app.press("a")
    assert app.notes_started() > 0  # the letter keys still play
    assert app.errors == []
