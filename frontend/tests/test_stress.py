"""Trying to break the keyboard: odd key presses, bad values, overload."""

from conftest import hz, peak_for, started_after_the_first
from playwright.sync_api import expect

ONE_NOTE = {"mode": "bright", "key": "C", "density": 1, "spread": 1, "velocity": 80}
LIST = "**/presets?offset=0*"


def play_unchecked(app, **changes) -> None:
    """Put a sound with values the backend never sends on the table, as if it had:
    the list's reply is changed on its way to the page. The radar keeps what the
    player shapes inside the limits, so only the synth's own limits stand between
    these numbers and the speakers."""
    name = app.play_sound(**{**ONE_NOTE, "density": 6})

    def changed(route):
        presets = route.fetch().json()
        for preset in presets:
            if preset["name"] == name:
                preset.update(changes)
        route.fulfill(json=presets)

    app.page.route(LIST, changed)
    app.save.get_by_role("button", name="Reload presets").click()
    app.ticket(name).locator(".preset-load").click()  # load it again, changed
    app.page.wait_for_timeout(300)
    app.focus_page()


def test_a_hebrew_layout_and_caps_lock_still_play(app):
    app.play_sound(**ONE_NOTE)
    app.key_event("keydown", "KeyA", "ש")  # the A key with a Hebrew layout
    expect(app.key("C4")).to_have_attribute("aria-pressed", "true")
    app.key_event("keyup", "KeyA", "ש")
    expect(app.key("C4")).to_have_attribute("aria-pressed", "false")
    app.key_event("keydown", "KeyA", "A")  # Caps Lock
    app.key_event("keyup", "KeyA", "A")
    assert [round(o["freq"], 1) for o in app.oscs()][::3] == [hz(60), hz(60)]


def test_shift_pressed_while_a_key_is_down_does_not_stick(app):
    app.play_sound(**ONE_NOTE)
    app.key_event("keydown", "Semicolon", ";")
    expect(app.key("E5")).to_have_attribute("aria-pressed", "true")
    app.key_event("keyup", "Semicolon", ":")  # Shift changed the letter meanwhile
    expect(app.key("E5")).to_have_attribute("aria-pressed", "false")
    app.key_event("keydown", "Semicolon", ";")
    app.key_event("keyup", "Semicolon", ";")
    assert len(app.oscs()) == 6  # and it plays again


def test_shortcuts_and_other_mouse_buttons_play_nothing(app):
    app.play_sound(**ONE_NOTE)
    for shortcut in ("Control+a", "Alt+s", "Meta+d"):
        app.page.keyboard.press(shortcut)
    app.focus_page()
    app.key("G4").click(button="right")
    app.key("G4").click(button="middle")
    app.page.keyboard.press("Escape")
    assert app.osc_count() == 0
    assert app.held.count() == 0


def test_dragging_off_the_keyboard_releases(app):
    app.play_sound(**ONE_NOTE)
    app.key("E4").scroll_into_view_if_needed()
    box = app.key("E4").bounding_box()
    app.page.mouse.move(box["x"] + 3, box["y"] + 100)
    app.page.mouse.down()
    expect(app.held).to_have_count(1)
    app.page.mouse.move(box["x"] + 300, box["y"] - 200)
    app.page.mouse.up()
    expect(app.held).to_have_count(0)


def test_many_keys_at_once_and_losing_focus(app):
    app.play_sound(**ONE_NOTE)
    for letter in "asdfghjkl":
        app.page.keyboard.down(letter)
    expect(app.held).to_have_count(9)
    app.js("window.dispatchEvent(new Event('blur'))")  # the window loses focus
    expect(app.held).to_have_count(0)
    for letter in "asdfghjkl":
        app.page.keyboard.up(letter)


def test_octave_change_while_a_key_is_down(app):
    app.play_sound(**ONE_NOTE)
    app.page.keyboard.down("a")
    app.kb.get_by_role("button", name="Octave down").click()
    app.page.keyboard.up("a")
    expect(app.held).to_have_count(0)
    app.press("a")
    assert [round(o["freq"], 1) for o in app.oscs()][::3] == [hz(60), hz(48)]


def test_values_the_backend_never_sends_never_reach_the_speakers(app):
    play_unchecked(
        app,
        velocity=5000,
        tone=-50,
        space=9999,
        strum_ms=99999,
        attack_ms=100000000,
        ring_s=100000000,
    )
    app.page.keyboard.down("a")
    app.page.wait_for_timeout(100)
    oscs = app.oscs()
    assert max(app.peaks()) <= peak_for(127, notes=6) + 1e-9  # no louder than 127
    # Strum held to 200 ms a note.
    assert started_after_the_first(app) == [0.0, 0.2, 0.4, 0.6, 0.8, 1.0]
    # Each oscillator is told to stop within attack 2 s + ring 10 s of its start.
    assert max(o["lastStop"] - (o["start"] - o["now"]) for o in oscs) < 12.5
    app.page.keyboard.up("a")


def test_every_sound_field_empty_still_plays(app):
    play_unchecked(
        app,
        velocity=None,
        tone=None,
        space=None,
        strum_ms=None,
        attack_ms=None,
        ring_s=None,
    )
    app.press("a")
    assert len(app.oscs()) == 18
    assert 0 < max(app.peaks()) < 0.01  # the quietest allowed, not silence or a crash


def test_overload_is_held_to_48_notes(app):
    app.play_sound(**{**ONE_NOTE, "density": 6, "velocity": 127}, ring=10, pedal=True)
    for i in range(150):
        app.press("asdfghjk"[i % 8])
    started = app.osc_count()
    app.page.wait_for_timeout(500)  # "ended" events arrive a moment after a burst
    assert started == 150 * 18
    assert app.alive() <= 48 * 3
    before = app.osc_count()
    app.press("a")
    assert app.osc_count() - before == 18  # and it still plays


def test_a_key_held_long_after_its_note_ended(app):
    app.play_sound(**ONE_NOTE, ring=0.5)
    app.press("a", hold_ms=1300)
    app.press("a")
    assert len(app.oscs()) == 6
