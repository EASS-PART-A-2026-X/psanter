"""How hard a key is pressed, and the MIDI piano.

The piano here is a stand-in that sends the same three numbers a real one sends for
each key. These check the page's handling, not a cable or a real instrument.
"""

import itertools

import pytest
from conftest import App, hz, peak_for
from playwright.sync_api import expect

ONE_NOTE = {"mode": "bright", "key": "C", "density": 1, "spread": 1, "velocity": 80}


def test_a_letter_key_plays_at_the_presets_own_velocity(app):
    app.play_draft(**ONE_NOTE)
    app.press("a")
    expect(app.strength).to_have_text("Pressed at strength 100 of 127.")
    assert app.peaks()[0] == pytest.approx(peak_for(80))


def test_a_click_low_on_a_key_is_harder_than_one_higher_up(app):
    app.play_draft(**ONE_NOTE)

    def click_at(part_of_height: float) -> None:
        box = app.key("C4").bounding_box()  # read again: the page may have scrolled
        app.page.mouse.move(
            box["x"] + box["width"] / 2, box["y"] + box["height"] * part_of_height
        )
        app.page.mouse.down()
        app.page.mouse.up()

    click_at(0.97)
    expect(app.strength).to_have_text("Pressed at strength 124 of 127.")
    click_at(0.70)
    expect(app.strength).to_have_text("Pressed at strength 101 of 127.")
    low_click, higher_click = app.peaks()
    assert low_click > higher_click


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
    app.play_draft(**ONE_NOTE)
    app.connect_piano()
    shown = []
    for strength in (1, 20, 64, 100, 127):
        app.send(0x90, 60, strength)
        expect(app.strength).to_have_text(f"Pressed at strength {strength} of 127.")
        shown.append(strength)
        app.send(0x80, 60, 0)
    peaks = app.peaks()
    assert all(a < b for a, b in itertools.pairwise(peaks)), peaks
    assert peaks[3] == pytest.approx(peak_for(80))  # strength 100 is a letter key
    assert peaks[4] <= peak_for(127)  # and nothing is louder than velocity 127
    assert app.js("window.__audio.contexts[0].state") == "running"


def test_both_ways_a_piano_says_released(app):
    app.play_draft(**ONE_NOTE)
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
    app.play_draft(**ONE_NOTE)
    app.connect_piano()
    app.send(0xB0, 64, 127)  # pedal down
    app.send(0x90, 60, 90)
    app.send(0x80, 60, 0)
    assert all(o["stops"] == 1 for o in app.oscs())  # still ringing
    app.send(0xB0, 64, 0)  # pedal up
    assert all(o["stops"] == 2 for o in app.oscs())


def test_keys_outside_the_chord_map_play_nothing_and_say_so(app):
    app.play_draft(**ONE_NOTE)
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
    app.play_draft(**ONE_NOTE)
    app.connect_piano()
    app.send(0xF8)  # clock
    app.send(0xFE)  # active sensing
    app.send(0xE0, 0, 64)  # pitch bend
    app.send(0x90, 60)  # a message cut short
    assert app.osc_count() == 0


def test_the_same_key_from_three_places(app):
    app.play_draft(**ONE_NOTE)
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
    app.play_draft(**ONE_NOTE)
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


def test_a_bad_value_in_the_playing_form_does_not_drop_the_piano(app):
    app.play_draft(**ONE_NOTE)
    app.connect_piano()
    app.field(app.add, "Density").fill("9")  # still typing: the cursor is in the field
    expect(app.kb.get_by_role("alert")).to_contain_text("Please fix: density")
    app.send(0x90, 60, 90)
    app.send(0x80, 60, 0)
    assert app.osc_count() == 0  # silent while the chords are out of date
    app.fill(app.add, "Density", 1)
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
    assert app.osc_count() > 0  # the letter keys still play
    assert app.errors == []
