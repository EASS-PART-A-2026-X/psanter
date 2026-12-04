"""The keyboard: which notes sound, what lights up, and which form it plays."""

from itertools import pairwise

import pytest
from conftest import App, hz, started_after_the_first
from playwright.sync_api import expect

C_MAJOR = {"mode": "bright", "key": "C", "density": 3, "spread": 1}


def test_starts_on_the_first_preset_and_makes_no_sound_yet(app):
    expect(
        app.kb.get_by_text("Playing: Soft rain (dreamy, D)", exact=True)
    ).to_be_visible()
    assert app.js("window.__audio.contexts.length") == 0


def test_one_letter_key_plays_the_chord_from_the_backend(app):
    app.play_draft(**C_MAJOR)
    expect(
        app.kb.get_by_text("Playing: a new sound (bright, C), not saved yet")
    ).to_be_visible()
    app.page.keyboard.down("a")
    expect(app.readout).to_have_text("C4: chord I in C Major, notes C4 E4 G4")
    assert len(app.oscs()) == 9  # three oscillators for each of the three notes
    assert app.notes_hz() == [hz(60), hz(64), hz(67)]
    assert app.js("window.__audio.contexts.length") == 1
    # What lights up.
    assert app.key("C4").get_attribute("aria-pressed") == "true"
    assert app.key("E4").get_attribute("data-sounding") == "true"
    assert app.key("G4").get_attribute("data-sounding") == "true"
    next_chords = app.kb.get_by_role("list", name="Good chords to play next")
    # Each is written under its own key: its number, the computer key that plays
    # it (or the note's name when no letter reaches it), what it does, and its
    # chord numeral.
    # The words in order, whatever the layout breaks between them.
    words = [
        " ".join(t.split())
        for t in next_chords.get_by_role("listitem").all_text_contents()
    ]
    assert words == [
        "1 press F lifts away from home IV",
        "2 G3 builds tension V",
        "3 A3 turns wistful vi",
    ]
    numbers = [
        app.key(k).locator(".next-number").inner_text() for k in ("F4", "G3", "A3")
    ]
    assert numbers == ["1", "2", "3"]
    app.page.keyboard.up("a")
    expect(app.key("C4")).to_have_attribute("aria-pressed", "false")
    assert all(o["stops"] == 2 for o in app.oscs())  # released early


def test_a_held_key_sounds_once(app):
    app.play_draft(**C_MAJOR)
    for _ in range(3):
        app.page.keyboard.down("a")  # as key repeat does
    app.page.keyboard.up("a")
    assert len(app.oscs()) == 9


def test_typing_in_a_field_never_plays(app):
    app.play_draft(**C_MAJOR)
    name = app.field(app.add, "Name")
    name.click()
    app.page.keyboard.type("salad days")
    assert app.osc_count() == 0
    assert name.input_value() == "salad days"
    expect(
        app.kb.get_by_text("Playing: salad days (bright, C), not saved yet")
    ).to_be_visible()


def test_a_change_in_the_playing_form_is_heard_at_once(app):
    app.play_draft(**C_MAJOR)
    app.fill(app.add, "Density", 4)
    app.page.wait_for_timeout(400)
    app.focus_page()
    app.press("a")
    expect(app.readout).to_have_text("C4: chord I in C Major, notes C4 E4 G4 C5")
    assert len(app.oscs()) == 12


def test_strum_starts_the_notes_apart(app):
    app.play_draft(**{**C_MAJOR, "density": 4}, strum=100)
    app.press("a")
    assert started_after_the_first(app) == [0.0, 0.1, 0.2, 0.3]
    # And the first note is not held back: it starts as soon as it is built.
    first = min(app.oscs(), key=lambda o: o["start"])
    assert first["start"] <= first["now"] + 0.001


def test_a_note_struck_again_rings_until_its_new_start(app):
    # With a strum, the top note of the second chord starts 0.6 s after the key.
    app.play_draft(**{**C_MAJOR, "density": 4}, strum=200, ring=10, pedal=True)
    app.press("a")
    app.page.wait_for_timeout(800)  # the whole first chord is ringing
    first = len(app.oscs())
    app.press("a")
    # Each note has three oscillators, made in order: the note itself comes first.
    old, new = app.oscs()[:first:3], app.oscs(first)[::3]
    assert [o["freq"] for o in old] == [o["freq"] for o in new]  # the same 4 notes
    for before, again in zip(old, new, strict=True):
        assert before["stopAt"] >= again["start"], (before, again)


# Make every read of the audio clock 4 ms later than the one before, as if the
# computer were busy while the page builds a chord.
SLOW_COMPUTER = """
const read = Object.getOwnPropertyDescriptor(BaseAudioContext.prototype, "currentTime").get;
let busy = 0;
Object.defineProperty(BaseAudioContext.prototype, "currentTime", {
  configurable: true,
  get() { busy += 0.004; return read.call(this) + busy; },
});
"""


@pytest.mark.parametrize(("strum", "starts"), [(0, [0.0]), (100, [0.0, 0.1, 0.2, 0.3])])
def test_a_busy_computer_does_not_pull_the_chord_apart(
    new_page, backend, strum, starts
):
    page = new_page()
    page.add_init_script(SLOW_COMPUTER)
    app = App(page, backend).open()
    app.play_draft(**{**C_MAJOR, "density": 4}, strum=strum)
    app.press("a")
    assert len(app.oscs()) == 12
    assert started_after_the_first(app) == starts


def test_a_quick_tap_still_plays_the_whole_strummed_chord(app):
    app.play_draft(**{**C_MAJOR, "density": 6, "spread": 2}, strum=200)
    app.press("a", hold_ms=30)  # let go long before the second note starts
    oscs = app.oscs()
    assert len(oscs) == 18
    for osc in oscs:
        starts_in = osc["start"] - osc["now"]
        # Every note gets its 0.05 s and its 0.45 s fade after its own start.
        assert osc["lastStop"] >= starts_in + 0.5 - 0.035, osc


def test_mouse_plays_and_releases(app):
    app.play_draft(**C_MAJOR)
    app.key("D4").hover()
    app.page.mouse.down()
    expect(app.readout).to_have_text("D4: chord ii in C Major, notes D4 F4 A4")
    assert app.notes_hz() == [hz(62), hz(65), hz(69)]
    app.page.mouse.up()
    expect(app.key("D4")).to_have_attribute("aria-pressed", "false")


def test_a_key_outside_the_scale_explains_itself(app):
    app.play_draft(**C_MAJOR)
    app.press("w")
    expect(app.readout).to_have_text(
        "C#4 is not in C Major, so it plays the chord of C4: chord I in C Major, notes C4 E4 G4"
    )


def test_octave_keys(app):
    app.play_draft(**C_MAJOR)
    app.page.keyboard.press("z")
    expect(app.key("C3").locator(".key-label")).to_have_text("a")  # printed on the key
    # The same, said for a screen reader, which can't see the letters.
    expect(app.kb.locator(".octave .sr-only")).to_have_text(
        "The letter keys A to ; play C3 to E4."
    )
    app.press("a")
    expect(app.readout).to_have_text("C3: chord I in C Major, notes C3 E3 G3")
    for _ in range(6):
        app.page.keyboard.press("x")  # stops at the highest octave
    expect(app.key("C5").locator(".key-label")).to_have_text("a")
    expect(app.kb.locator(".octave .sr-only")).to_have_text(
        "The letter keys A to ; play C5 to E6."
    )
    assert app.kb.get_by_role("button", name="Octave up (X)").is_disabled()


def test_sustain_pedal_keeps_notes_after_the_key_is_released(app):
    app.play_draft(**C_MAJOR, pedal=True)
    app.press("a")
    assert all(o["stops"] == 1 for o in app.oscs())


def test_adding_the_draft_moves_the_keyboard_to_the_saved_preset(app):
    app.play_draft(**C_MAJOR)
    app.field(app.add, "Name").fill("salad days")
    app.add.get_by_role("button", name="Add preset").click()
    expect(app.notice).to_have_text("Added salad days.")
    expect(
        app.kb.get_by_text("Playing: salad days (bright, C)", exact=True)
    ).to_be_visible()
    row = app.row("salad days")
    assert row.get_by_role("button", name="On the keyboard now").count() == 1
    assert app.add.get_by_role("button", name="Play on the keyboard").count() == 1


def test_another_preset_can_be_played_edited_and_deleted(app):
    storm = app.row("Storm warning")
    storm.get_by_role("button", name="Play on the keyboard").click()
    expect(
        app.kb.get_by_text("Playing: Storm warning (tense, C#)", exact=True)
    ).to_be_visible()
    app.page.wait_for_timeout(400)
    app.focus_page()
    app.press("a")
    assert len(app.oscs()) == 18  # its density is 6
    assert "C# Harmonic minor" in app.readout.inner_text()
    app.field(storm, "Mode").select_option("dark")
    expect(
        app.kb.get_by_text("Playing: Storm warning (dark, C#), not saved yet")
    ).to_be_visible()
    storm.get_by_role("button", name="Delete").click()
    expect(app.notice).to_have_text("Deleted Storm warning.")
    expect(
        app.kb.get_by_text("Playing: Soft rain (dreamy, D)", exact=True)
    ).to_be_visible()


def test_the_chord_map_is_asked_for_only_when_its_four_values_change(app):
    app.play_draft(**C_MAJOR)  # mode, density and spread change: three requests at most
    before = len(app.backend.requests("GET /chord-map"))
    for label, value in (
        ("Velocity", 100),
        ("Tone", 10),
        ("Space", 90),
        ("Ring (s)", 2),
    ):
        app.fill(app.add, label, value)
    app.field(app.add, "Name").fill("still the same notes")
    app.focus_page()
    for letter in "asdfgh":
        app.press(letter)
    assert len(app.backend.requests("GET /chord-map")) == before
    assert before <= 5


def test_loaded_keyboard_keeps_playing_when_the_backend_stops(app):
    app.play_draft(**C_MAJOR)
    app.backend.stop()
    app.press("s")
    assert len(app.oscs()) == 9
    app.field(app.add, "Mode").select_option("dark")
    expect(app.kb.get_by_role("alert")).to_contain_text("Can't reach the backend")
    expect(app.keys).to_be_hidden()
    app.focus_page()
    app.press("a")
    assert len(app.oscs()) == 9  # nothing new: no wrong chords
    app.backend.start()


def test_fast_changes_end_on_the_last_one(app):
    app.play_draft(**C_MAJOR)
    modes = [
        "dark",
        "tense",
        "jazzy",
        "dreamy",
        "lofi",
        "bright",
        "cinematic",
        "hopeful",
    ]
    for mode in modes * 2 + ["mysterious"]:
        app.field(app.add, "Mode").select_option(mode)
    app.page.wait_for_timeout(600)
    app.focus_page()
    app.press("a")
    want = app.backend.get("/chord-map?mode=mysterious&key=C&density=3&spread=1")[
        "chords"
    ][24]
    names = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
    notes = " ".join(names[n % 12] + str(n // 12 - 1) for n in want["notes"])
    expect(app.readout).to_have_text(f"C4: chord i in C Phrygian, notes {notes}")


def test_each_next_chord_is_written_under_its_own_key(app):
    app.play_draft(**C_MAJOR)
    app.page.keyboard.down("a")
    notes = app.kb.get_by_role("list", name="Good chords to play next")
    items = notes.get_by_role("listitem")
    expect(items).to_have_count(3)
    keys = [app.key(name).bounding_box() for name in ("F4", "G3", "A3")]
    boxes = [items.nth(i).bounding_box() for i in range(3)]
    # All under the keyboard.
    bottom = max(key["y"] + key["height"] for key in keys)
    assert all(box["y"] > bottom for box in boxes)
    # In the keys' own left-to-right order, and never on top of each other.
    order = sorted(range(3), key=lambda i: keys[i]["x"])
    for left, right in pairwise(order):
        assert boxes[left]["x"] + boxes[left]["width"] <= boxes[right]["x"]
    # A line joins each key to its note.
    assert app.kb.locator(".next-lines polyline").count() == 3
    app.page.keyboard.up("a")
