"""The keyboard: which notes sound, what lights up, and the sound it plays."""

import re
from itertools import pairwise

import pytest
from conftest import App, hz, signed_in, started_after_the_first
from playwright.sync_api import expect

C_MAJOR = {"mode": "bright", "key": "C", "density": 3, "spread": 1}


def test_starts_on_the_first_preset_and_makes_no_sound_yet(app):
    expect(app.origin).to_have_text("The classic")
    expect(app.mood_button()).to_have_accessible_name("Mood: Dreamy")
    assert app.chosen_key() == "D"
    assert app.js("window.__audio.contexts.length") == 0


def test_one_letter_key_plays_the_chord_from_the_backend(app):
    app.play_sound(**C_MAJOR)
    expect(app.origin).to_have_text("Test sound 1")
    expect(app.mood_button()).to_have_accessible_name("Mood: Bright")
    app.page.keyboard.down("a")
    # Said for a screen reader: the key, what the chord does, its numeral and notes.
    expect(app.readout).to_have_text("C4: home, chord I in C Major, notes C4 E4 G4")
    # Shown for the eye: the same, big and short.
    now = app.kb.locator(".now")
    expect(now.locator(".role")).to_have_text("home")
    expect(now.locator(".numeral")).to_have_text("I")
    expect(now.locator(".notes")).to_have_text("C4 E4 G4")
    expect(now.locator(".snap")).to_have_count(0)  # C4 is in the scale
    assert len(app.oscs()) == 9  # three oscillators for each of the three notes
    assert app.notes_hz() == [hz(60), hz(64), hz(67)]
    assert app.js("window.__audio.contexts.length") == 1
    # What lights up.
    assert app.key("C4").get_attribute("aria-pressed") == "true"
    assert app.key("E4").get_attribute("data-sounding") == "true"
    assert app.key("G4").get_attribute("data-sounding") == "true"
    next_chords = app.kb.get_by_role("list", name="Good chords to play next")
    # Each is written under its own key: its number (the key 1, 2 or 3 that plays
    # it), what it does and its chord numeral. A screen reader, which can't follow
    # the lines, also hears which piano key it is.
    # The words in order, whatever the layout breaks between them.
    words = [
        " ".join(t.split())
        for t in next_chords.get_by_role("listitem").all_text_contents()
    ]
    assert words == [
        "1 F4: lifts away from home IV",
        "2 G3: builds tension V",
        "3 A3: turns wistful vi",
    ]
    numbers = [
        app.key(k).locator(".next-number").inner_text() for k in ("F4", "G3", "A3")
    ]
    assert numbers == ["1", "2", "3"]
    app.page.keyboard.up("a")
    expect(app.key("C4")).to_have_attribute("aria-pressed", "false")
    assert all(o["stops"] == 2 for o in app.oscs())  # released early


def test_the_words_come_from_the_moods_own_scale(app):
    # The classic is Dreamy (Lydian) in D. From home it suggests E major, the step up
    # that gives Lydian its sound, not the G# diminished a major key's table gave.
    app.focus_page()
    app.page.keyboard.down("s")  # D4
    now = app.kb.locator(".now")
    expect(now.locator(".role")).to_have_text("home")
    next_chords = app.kb.get_by_role("list", name="Good chords to play next")
    expect(next_chords.get_by_role("listitem")).to_have_count(3)
    words = [
        " ".join(t.split())
        for t in next_chords.get_by_role("listitem").all_text_contents()
    ]
    assert words == [
        "1 E4: floats up II",
        "2 A3: opens wide V",
        "3 B3: turns wistful vi",
    ]
    app.page.keyboard.up("s")
    app.page.keyboard.down("d")  # E4: Lydian's signature chord
    expect(now.locator(".role")).to_have_text("signature")
    expect(now.locator(".numeral")).to_have_text("II")
    app.page.keyboard.up("d")


def test_a_held_key_sounds_once(app):
    app.play_sound(**C_MAJOR)
    for _ in range(3):
        app.page.keyboard.down("a")  # as key repeat does
    app.page.keyboard.up("a")
    assert len(app.oscs()) == 9


def test_typing_in_a_field_never_plays(app):
    app.play_sound(**C_MAJOR)
    app.name.click()
    app.name.fill("")
    app.page.keyboard.type("salad days 123")  # letters and the number keys
    assert app.osc_count() == 0
    assert app.name.input_value() == "salad days 123"
    # The name is part of the preset: the loaded one now shows as edited.
    expect(app.origin).to_have_text("Test sound 1, edited")


def test_a_change_on_the_radar_is_heard_at_once(app):
    app.play_sound(**C_MAJOR)
    app.set_number("density", 4)
    app.page.wait_for_timeout(400)
    app.focus_page()
    app.press("a")
    expect(app.readout).to_have_text("C4: home, chord I in C Major, notes C4 E4 G4 C5")
    assert len(app.oscs()) == 12


def test_strum_starts_the_notes_apart(app):
    app.play_sound(**{**C_MAJOR, "density": 4}, strum=100)
    app.press("a")
    assert started_after_the_first(app) == [0.0, 0.1, 0.2, 0.3]
    # And the first note is not held back: it starts as soon as it is built.
    first = min(app.oscs(), key=lambda o: o["start"])
    assert first["start"] <= first["now"] + 0.001


def test_a_note_struck_again_rings_until_its_new_start(app):
    # With a strum, the top note of the second chord starts 0.6 s after the key.
    app.play_sound(**{**C_MAJOR, "density": 4}, strum=200, ring=10, pedal=True)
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
    app = App(signed_in(page, backend), backend).open()
    app.play_sound(**{**C_MAJOR, "density": 4}, strum=strum)
    app.press("a")
    assert len(app.oscs()) == 12
    assert started_after_the_first(app) == starts


def test_a_quick_tap_still_plays_the_whole_strummed_chord(app):
    app.play_sound(**{**C_MAJOR, "density": 6, "spread": 2}, strum=200)
    app.press("a", hold_ms=30)  # let go long before the second note starts
    oscs = app.oscs()
    assert len(oscs) == 18
    for osc in oscs:
        starts_in = osc["start"] - osc["now"]
        # Every note gets its 0.05 s and its 0.45 s fade after its own start.
        assert osc["lastStop"] >= starts_in + 0.5 - 0.035, osc


def test_mouse_plays_and_releases(app):
    app.play_sound(**C_MAJOR)
    app.key("D4").hover()
    app.page.mouse.down()
    expect(app.readout).to_have_text(
        "D4: on the way, chord ii in C Major, notes D4 F4 A4"
    )
    assert app.notes_hz() == [hz(62), hz(65), hz(69)]
    app.page.mouse.up()
    expect(app.key("D4")).to_have_attribute("aria-pressed", "false")


def test_a_key_outside_the_scale_explains_itself(app):
    app.play_sound(**C_MAJOR)
    app.press("w")
    expect(app.readout).to_have_text(
        "C#4 is not in C Major, so it plays the chord of C4: home, chord I in C Major, notes C4 E4 G4"
    )
    # Shown for the eye as a small chip next to the notes.
    expect(app.kb.locator(".now .snap")).to_have_text("nearest chord")


def test_notes_are_named_for_the_key(app):
    # D Lydian, the scale of Dreamy in D, uses each letter once, as on sheet music:
    # the key between G and A is G#, not Ab.
    app.play_sound(mode="dreamy", key="D", density=4, spread=1)
    app.press("d")
    expect(app.readout).to_have_text(
        "E4: signature, chord II in D Lydian, notes E4 F#4 G#4 B4"
    )
    expect(app.kb.locator(".now .notes")).to_have_text("E4 F#4 G#4 B4")
    expect(app.key("G#4")).to_have_count(1)  # the key's name for a screen reader
    expect(app.key("Ab4")).to_have_count(0)
    # A key outside the scale leans the scale's way: D#, a sharp like F#, G# and C#.
    app.press("e")
    expect(app.readout).to_contain_text(
        "D#4 is not in D Lydian, so it plays the chord of D4"
    )


def test_b_sharp_and_c_flat_take_the_octave_of_their_letter(app):
    # In C# Harmonic minor the key called C4 elsewhere is B#3, and in Ab Minor the
    # one called B4 is Cb5: the octave number goes with the letter.
    app.play_sound(mode="tense", key="C#", density=3, spread=1)
    app.press("a")
    expect(app.readout).to_have_text(
        "B#3: edge, chord vii° in C# Harmonic minor, notes B#3 D#4 F#4"
    )
    # A C key with no letter on it shows its name, in this scale too.
    expect(app.key("B#2").locator(".key-label")).to_have_text("B#2")
    app.play_sound(mode="dark", key="Ab", density=3, spread=1)
    app.press("j")
    expect(app.readout).to_have_text(
        "Cb5: daylight, chord III in Ab Minor, notes Cb5 Eb5 Gb5"
    )


ENTRANCES = """async () => {
    // Play D4 and read what moves in the line above the keys, two frames later.
    for (const type of ["keydown", "keyup"]) {
        window.dispatchEvent(new KeyboardEvent(type, { code: "KeyD", key: "d" }));
    }
    await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
    const timing = ["offset", "computedOffset", "easing", "composite"];
    return document.getAnimations()
        .filter((a) => a.effect?.target?.closest?.(".now"))
        .map((a) => ({
            changes: a.effect.getKeyframes().flatMap((frame) =>
                Object.keys(frame).filter((k) => !timing.includes(k))),
            ms: a.effect.getTiming().duration,
        }));
}"""


def test_a_new_chord_fades_in_and_never_grows(app):
    # The line above the keys only fades in, quickly: it doesn't grow or move, so
    # it doesn't pull the eye from the keys.
    app.play_sound(**C_MAJOR)
    app.press("a")
    entrances = app.js(ENTRANCES)
    assert entrances, "a new chord shows it was played"
    for entrance in entrances:
        assert set(entrance["changes"]) == {"opacity"}, entrance
        assert entrance["ms"] <= 200, entrance
    # Asked for less motion: no entrance at all.
    app.page.emulate_media(reduced_motion="reduce")
    assert app.js(ENTRANCES) == []


def test_octave_buttons_move_the_letter_keys(app):
    app.play_sound(**C_MAJOR)
    down = app.kb.get_by_role("button", name="Octave down", exact=True)
    up = app.kb.get_by_role("button", name="Octave up", exact=True)
    down.click()
    expect(app.key("C3").locator(".key-label")).to_have_text("a")  # printed on the key
    # The same, said for a screen reader, which can't see the letters.
    expect(app.kb.locator(".octave .sr-only")).to_have_text(
        "The letter keys A to ; play C3 to E4. The number keys 1, 2 and 3 play"
        " the good next chords, and B turns the arpeggio on and off."
    )
    app.focus_page()
    app.press("a")
    expect(app.readout).to_have_text("C3: home, chord I in C Major, notes C3 E3 G3")
    up.click()
    up.click()  # octave 5, the highest: the button stops there
    expect(app.key("C5").locator(".key-label")).to_have_text("a")
    expect(up).to_be_disabled()
    # Z and X no longer move the octave (the owner took those shortcuts away).
    app.focus_page()
    app.page.keyboard.press("z")
    app.page.keyboard.press("x")
    expect(app.key("C5").locator(".key-label")).to_have_text("a")
    assert app.osc_count() == 9  # and they play nothing


def test_the_number_keys_play_the_good_next_chords(app):
    app.play_sound(**C_MAJOR)
    app.page.keyboard.press("1")  # nothing played yet, so nothing to follow
    assert app.osc_count() == 0
    app.press("a")  # C: the next chords are 1 F4, 2 G3, 3 A3
    app.page.keyboard.down("1")
    expect(app.key("F4")).to_have_attribute("aria-pressed", "true")
    expect(app.readout).to_have_text("F4: lift, chord IV in C Major, notes F4 A4 C5")
    app.page.keyboard.up("1")
    expect(app.held).to_have_count(0)
    # The numbers now follow F's own next chords: 1 is G4, its first one.
    app.page.keyboard.down("1")
    expect(app.key("G4")).to_have_attribute("aria-pressed", "true")
    app.page.keyboard.up("1")
    # The number pad's 3 plays the third.
    third = app.kb.locator(".key", has=app.page.locator(".next-number", has_text="3"))
    want = third.get_attribute("aria-label")
    app.page.keyboard.down("Numpad3")
    expect(app.key(want)).to_have_attribute("aria-pressed", "true")
    app.page.keyboard.up("Numpad3")
    expect(app.held).to_have_count(0)


def test_sustain_pedal_keeps_notes_after_the_key_is_released(app):
    app.play_sound(**C_MAJOR, pedal=True)
    app.press("a")
    assert all(o["stops"] == 1 for o in app.oscs())


def test_saving_as_new_keeps_the_keyboard_on_the_saved_preset(app):
    app.play_sound(**C_MAJOR)
    app.name.fill("salad days")
    app.save.get_by_role("button", name="Save as new").click()
    expect(app.notice).to_have_text("Added salad days.")
    expect(app.origin).to_have_text("salad days")
    expect(app.ticket("salad days").locator(".preset-load")).to_have_attribute(
        "aria-current", "true"
    )
    app.focus_page()
    app.press("a")
    expect(app.readout).to_have_text("C4: home, chord I in C Major, notes C4 E4 G4")


def test_another_preset_can_be_played_changed_and_deleted(app):
    app.load("Storm warning")
    expect(app.origin).to_have_text("Storm warning")
    expect(app.mood_button()).to_have_accessible_name("Mood: Tense")
    assert app.chosen_key() == "C♯"
    app.page.wait_for_timeout(400)
    app.focus_page()
    app.press("a")
    assert app.notes_started() == 6  # its density is 6
    expect(app.readout).to_contain_text("C# Harmonic minor")
    # Not shaped yet: a new mood brings its own starting sound, in the same key.
    app.choose_mood("Dark")
    expect(app.mood_button()).to_have_accessible_name("Mood: Dark")
    expect(app.origin).to_have_text("Storm warning, edited")
    assert app.chosen_key() == "C♯"
    ticket = app.ticket("Storm warning")
    ticket.get_by_role("button", name="Delete Storm warning").click()
    ticket.get_by_role("button", name="Confirm: delete Storm warning").click()
    expect(app.notice).to_have_text("Deleted Storm warning.")
    # The sound stays on the table, no longer saved anywhere.
    expect(app.origin).to_have_text("Storm warning · not saved")
    expect(app.mood_button()).to_have_accessible_name("Mood: Dark")


def test_the_chord_map_is_asked_for_only_when_its_four_values_change(app):
    app.play_sound(**C_MAJOR)  # mode, key, density and spread change
    before = len(app.backend.requests("GET /chord-map"))
    for field, value in (
        ("velocity", 100),
        ("tone", 10),
        ("space", 90),
        ("ring", 2),
    ):
        app.set_number(field, value)
    app.pedal().click()
    app.name.fill("still the same notes")
    app.focus_page()
    for letter in "asdfgh":
        app.press(letter)
    assert len(app.backend.requests("GET /chord-map")) == before
    assert before <= 5


def test_loaded_keyboard_keeps_playing_when_the_backend_stops(app):
    app.play_sound(**C_MAJOR)
    app.backend.stop()
    app.press("s")
    assert len(app.oscs()) == 9
    app.choose_mood("Dark")  # new chords are needed, and can't be fetched
    expect(app.kb.get_by_role("alert")).to_contain_text("Can't reach the backend")
    expect(app.keys).to_be_hidden()
    app.focus_page()
    app.press("a")
    assert len(app.oscs()) == 9  # nothing new: no wrong chords
    app.backend.start()


def test_fast_changes_end_on_the_last_one(app):
    app.play_sound(**C_MAJOR)
    moods = [
        "Dark",
        "Tense",
        "Jazzy",
        "Dreamy",
        "Lo-fi",
        "Bright",
        "Cinematic",
        "Hopeful",
    ]
    for label in moods * 2 + ["Mysterious"]:
        app.choose_mood(label)
    app.page.wait_for_timeout(600)
    app.focus_page()
    app.press("a")
    # Mysterious brought its own starting density and spread; the key stayed C.
    density, spread = int(app.value("density")), int(app.value("spread"))
    chord_map = app.backend.get(
        f"/chord-map?mode=mysterious&key=C&density={density}&spread={spread}"
    )
    want = chord_map["chords"][24]
    names = chord_map["note_names"]  # C Phrygian's own: Db, not C#
    notes = " ".join(names[n % 12] + str(n // 12 - 1) for n in want["notes"])
    expect(app.readout).to_have_text(f"C4: home, chord i in C Phrygian, notes {notes}")


def test_each_next_chord_is_written_under_its_own_key(app):
    app.play_sound(**C_MAJOR)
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


def test_a_phone_shows_one_octave_with_keys_big_enough_to_tap(app):
    app.page.set_viewport_size({"width": 390, "height": 844})
    keys = app.kb.get_by_role("group", name=re.compile("^Piano keys"))
    expect(keys).to_have_accessible_name("Piano keys, C4 to C5")
    expect(keys.locator(".key")).to_have_count(13)
    width = "k => k.getBoundingClientRect().width"
    assert min(keys.locator(".key.white").evaluate_all(f"ks => ks.map({width})")) >= 36
    assert min(keys.locator(".key.black").evaluate_all(f"ks => ks.map({width})")) >= 24
    assert app.js("document.documentElement.scrollWidth") <= 390  # no sideways scroll
    # A good next chord off the octave shown is named, with the side it is on.
    app.focus_page()
    app.press("s")  # D4: in The classic's D Lydian, two of its next chords are lower
    expect(app.kb.locator(".note-away")).to_have_text(["A3, lower:", "B3, lower:"])
    # The octave buttons move the window, up to C6 to C7.
    up = app.kb.get_by_role("button", name="Octave up")
    up.click()
    expect(keys).to_have_accessible_name("Piano keys, C5 to C6")
    up.click()
    expect(keys).to_have_accessible_name("Piano keys, C6 to C7")
    expect(up).to_be_disabled()


def test_a_tablet_shows_two_octaves_with_keys_big_enough_to_tap(app):
    app.page.set_viewport_size({"width": 768, "height": 1024})
    keys = app.kb.get_by_role("group", name=re.compile("^Piano keys"))
    expect(keys).to_have_accessible_name("Piano keys, C4 to C6")
    expect(keys.locator(".key")).to_have_count(25)
    width = "k => k.getBoundingClientRect().width"
    assert min(keys.locator(".key.white").evaluate_all(f"ks => ks.map({width})")) >= 40
    assert min(keys.locator(".key.black").evaluate_all(f"ks => ks.map({width})")) >= 24
    up = app.kb.get_by_role("button", name="Octave up")
    up.click()
    expect(keys).to_have_accessible_name("Piano keys, C5 to C7")
    expect(up).to_be_disabled()  # the window ends on C7, the last key


@pytest.mark.parametrize(
    "size", [(1366, 768), (1280, 720)], ids=["1366x768", "1280x720"]
)
def test_a_laptop_shows_the_keys_the_next_chords_and_the_tools_without_scrolling(
    app, size
):
    width, height = size
    app.page.set_viewport_size({"width": width, "height": height})
    app.focus_page()
    app.press("d")
    notes = app.kb.get_by_role("list", name="Good chords to play next")
    expect(notes.get_by_role("listitem")).to_have_count(3)
    assert app.js("window.scrollY") == 0
    for part in (app.keys, notes, app.kb.locator(".kb-tools")):
        box = part.bounding_box()
        assert box["y"] + box["height"] <= height, part
