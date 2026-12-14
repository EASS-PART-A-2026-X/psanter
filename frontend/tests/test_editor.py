"""The one sound on the table: the Mood, Shape, Play and Save panels all show it.
What changes it, what may be undone, and how the page shows where it came from."""

import re

from conftest import DEMOS, App, leaving_asks, signed_in
from playwright.sync_api import expect

# The eight numbers and the pedal, by field name.
THE_CLASSIC = {
    "density": 4,
    "spread": 2,
    "velocity": 64,
    "tone": 0,
    "space": 100,
    "strum_ms": 200,
    "attack_ms": 30,
    "ring_s": 10,
}  # backend/app/seed.py
DREAMY = {
    "density": 4,
    "spread": 2,
    "velocity": 58,
    "tone": 55,
    "space": 70,
    "strum_ms": 60,
    "attack_ms": 120,
    "ring_s": 7,
}  # src/moods.ts
LOFI = {
    "density": 4,
    "spread": 1,
    "velocity": 55,
    "tone": 28,
    "space": 30,
    "strum_ms": 40,
    "attack_ms": 20,
    "ring_s": 2.5,
}
LIT = re.compile(r"\blit\b")
ON = re.compile(r"\bon\b")


def shape(app) -> dict[str, float]:
    return {field: app.value(field) for field in THE_CLASSIC}


def back_to_my_sound(app):
    return app.toast.get_by_role("button", name="Back to my sound")


def what_plays(app) -> tuple[str, str, str]:
    """The Sound, the Layer, and the layer's level ("" with no layer)."""
    level = app.kb.get_by_role("slider", name="Layer level")
    return (
        app.kb.get_by_label("Sound", exact=True).input_value(),
        app.kb.get_by_label("Layer", exact=True).input_value(),
        level.input_value() if level.count() else "",
    )


def test_the_page_opens_with_the_first_preset_on_the_table(app):
    expect(app.origin).to_have_text("The classic")
    expect(app.mood_button()).to_have_accessible_name("Mood: Dreamy")
    assert app.chosen_key() == "D"
    expect(app.hero.locator(".theory")).to_have_text("D Lydian")
    assert shape(app) == THE_CLASSIC
    expect(app.pedal()).to_have_attribute("aria-pressed", "false")  # up at first
    expect(app.name).to_have_value("The classic")
    expect(app.ticket("The classic")).to_have_class(ON)
    assert what_plays(app) == ("piano", "none", "")  # the piano on its own


def test_a_new_mood_brings_its_own_starting_sound_and_can_be_undone(app):
    app.choose_mood("Lo-fi")
    expect(app.notice).to_have_text("Lo-fi brings its own starting sound.")
    assert app.chosen_key() == "D"  # the key stays
    assert shape(app) == LOFI
    expect(app.pedal()).to_have_attribute("aria-pressed", "false")
    expect(app.hero.locator(".theory")).to_have_text("D Major")
    # Still The classic's ticket on the table, but changed: the tag says so.
    expect(app.origin).to_have_text("The classic, edited")
    assert what_plays(app) == ("piano", "none", "")  # a mood keeps them
    back_to_my_sound(app).click()
    expect(app.notice).to_have_text("Back to your sound.")
    expect(app.mood_button()).to_have_accessible_name("Mood: Dreamy")
    assert shape(app) == THE_CLASSIC
    expect(app.origin).to_have_text("The classic")
    expect(back_to_my_sound(app)).to_have_count(0)  # one undo, then it is gone


def test_a_run_of_mood_picks_goes_back_to_the_sound_before_the_first(app):
    app.mood_button().click()
    dreamy = app.hero.get_by_role("radio", name="Dreamy")
    expect(dreamy).to_be_focused()
    app.page.keyboard.press("ArrowDown")  # Bright
    app.page.keyboard.press("ArrowDown")  # Hopeful
    app.page.keyboard.press("ArrowDown")  # Lo-fi
    expect(app.hero.get_by_role("radio", name="Lo-fi")).to_be_focused()
    expect(app.mood_button()).to_have_accessible_name("Mood: Lo-fi")
    assert shape(app) == LOFI
    back_to_my_sound(app).click()
    # Not Hopeful's sound: the one from before the menu was opened.
    expect(app.mood_button()).to_have_accessible_name("Mood: Dreamy")
    assert shape(app) == THE_CLASSIC


def test_a_new_mood_keeps_a_shaped_sound(app):
    app.set_number("tone", 90)
    app.choose_mood("Lo-fi")
    expect(app.mood_button()).to_have_accessible_name("Mood: Lo-fi")
    # The player's own shape stays; only the chords change.
    assert shape(app) == {**THE_CLASSIC, "tone": 90}
    expect(app.hero.locator(".theory")).to_have_text("D Major")
    expect(app.toast).to_have_count(0)  # nothing replaced, nothing to undo


def test_another_sound_or_layer_leaves_the_shape_to_the_mood(app):
    # What plays the sound is not its shape: a new mood still brings its own.
    app.kb.get_by_label("Layer", exact=True).select_option("harp")
    app.choose_mood("Lo-fi")
    expect(app.notice).to_have_text("Lo-fi brings its own starting sound.")
    assert shape(app) == LOFI
    assert what_plays(app) == ("piano", "harp", "40")


def test_the_reset_button_brings_back_the_moods_starting_sound(app):
    app.set_number("tone", 90)
    app.shape.get_by_role("button", name="Back to Dreamy's starting sound").click()
    expect(app.notice).to_have_text("Back to Dreamy's starting sound.")
    assert shape(app) == DREAMY
    back_to_my_sound(app).click()
    assert shape(app) == {**THE_CLASSIC, "tone": 90}
    # And it is shaped again, as before the reset: a new mood keeps it.
    app.choose_mood("Lo-fi")
    assert app.value("tone") == 90


def test_loading_a_preset_over_a_changed_sound_can_be_undone(app):
    app.set_number("tone", 90)
    app.kb.get_by_label("Layer", exact=True).select_option("harp")
    app.load("Storm warning")
    expect(app.notice).to_have_text("Loaded Storm warning.")
    expect(app.origin).to_have_text("Storm warning")
    assert what_plays(app) == ("strings", "none", "")  # its own, from the backend
    back_to_my_sound(app).click()
    assert shape(app) == {**THE_CLASSIC, "tone": 90}
    assert what_plays(app) == ("piano", "harp", "40")
    expect(app.origin).to_have_text("The classic, edited")
    expect(app.ticket("The classic").locator(".preset-load")).to_have_attribute(
        "aria-current", "true"
    )


def test_the_sound_and_the_layer_are_part_of_the_preset(app):
    update = app.save.get_by_role("button", name="Update")
    layer = app.kb.get_by_label("Layer", exact=True)
    app.load("Soft rain")  # the piano with a layer, the strings at 40%
    expect(update).to_have_count(0)
    # Another layer, level or sound is a change to the preset, as a radar point is.
    for change in (
        lambda: layer.select_option("harp"),
        lambda: app.kb.get_by_role("slider", name="Layer level").press("ArrowRight"),
        lambda: app.kb.get_by_label("Sound", exact=True).select_option("synth"),
    ):
        change()
        expect(app.origin).to_have_text("Soft rain, edited")
        expect(update).to_be_visible()
        app.load("Soft rain")  # as it was saved
        expect(update).to_have_count(0)
        assert what_plays(app) == ("piano", "strings", "40")


def test_the_key_piano_moves_with_the_arrow_keys_and_plays_nothing(app):
    piano = app.shape.get_by_role("radiogroup", name="Key")
    expect(piano.locator("[tabindex='0']")).to_have_count(1)  # Tab reaches one key
    piano.get_by_role("radio", name="D", exact=True).focus()
    app.page.keyboard.press("ArrowRight")
    expect(piano.get_by_role("radio", name="E♭")).to_be_focused()
    assert app.chosen_key() == "E♭"
    app.page.keyboard.press("ArrowLeft")
    app.page.keyboard.press("ArrowLeft")
    assert app.chosen_key() == "C♯"
    app.page.keyboard.press("End")
    assert app.chosen_key() == "B"
    app.page.keyboard.press("ArrowRight")  # round to the start
    assert app.chosen_key() == "C"
    app.page.keyboard.press("Home")
    expect(app.hero.locator(".theory")).to_have_text("C Lydian")
    assert app.notes_started() == 0 and app.held.count() == 0
    app.choose_key("G")
    expect(piano.get_by_role("radio", name="G", exact=True)).to_be_checked()
    expect(app.hero.locator(".theory")).to_have_text("G Lydian")


def test_a_hint_shows_on_focus_and_hover_and_escape_closes_it(app):
    about_key = app.shape.get_by_role("button", name="About Key")
    key_tip = app.shape.locator("#key-hint")
    expect(key_tip).to_be_hidden()
    about_key.focus()
    expect(key_tip).to_be_visible()
    expect(key_tip).to_have_text("The note the chords are built on.")
    app.page.keyboard.press("Escape")
    expect(key_tip).to_be_hidden()
    app.shape.get_by_role("button", name="About Pedal").hover()
    expect(app.shape.locator("#pedal-hint")).to_have_text(
        "Keeps the notes ringing after you let go of a key."
    )
    # Hidden or not, a screen reader hears it with what it describes.
    expect(
        app.shape.get_by_role("radiogroup", name="Key")
    ).to_have_accessible_description("The note the chords are built on.")
    expect(app.pedal()).to_have_accessible_description(
        "Keeps the notes ringing after you let go of a key."
    )


def test_a_tapped_hint_stays_open_until_a_tap_elsewhere(new_page, backend):
    # A finger enters the "?" and leaves it again in the same tap: hover is for a
    # mouse, or the description would close the moment it opens.
    page = new_page(
        has_touch=True, is_mobile=True, viewport={"width": 390, "height": 844}
    )
    app = App(signed_in(page, backend), backend).open()
    pedal_tip = app.shape.locator("#pedal-hint")
    app.shape.get_by_role("button", name="About Pedal").tap()
    app.page.wait_for_timeout(300)
    assert pedal_tip.is_visible()
    app.shape.locator("#shape-heading").tap()  # a tap anywhere else closes it
    expect(pedal_tip).to_be_hidden()
    # Safari on an iPhone doesn't move the focus to a tapped button, so it can't
    # lose it either: the tap elsewhere has to close the description by itself.
    about_key = app.shape.get_by_role("button", name="About Key")
    about_key.evaluate("b => b.addEventListener('mousedown', e => e.preventDefault())")
    about_key.tap()
    expect(app.shape.locator("#key-hint")).to_be_visible()
    assert not about_key.evaluate("b => b === document.activeElement")
    app.shape.locator("#shape-heading").tap()
    expect(app.shape.locator("#key-hint")).to_be_hidden()
    assert app.errors == []


def test_the_next_step_lights_its_panel(app):
    def lit():
        return [
            name
            for name, panel in (
                ("play", app.kb),
                ("shape", app.shape),
                ("save", app.save),
            )
            if LIT.search(panel.get_attribute("class") or "")
        ]

    assert lit() == ["play"]  # first, hear it
    app.focus_page()
    app.press("a")
    expect(app.shape).to_have_class(LIT)  # then shape it
    assert lit() == ["shape"]
    app.set_number("tone", 90)
    expect(app.save).to_have_class(LIT)  # changed: keep it
    assert lit() == ["save"]
    app.save.get_by_role("button", name="Update").click()
    expect(app.notice).to_have_text("Saved changes to The classic.")
    expect(app.shape).to_have_class(LIT)  # saved as it is: shape it again
    assert lit() == ["shape"]


def test_the_loaded_ticket_is_punched_and_moves_with_each_load(app):
    classic, storm = app.ticket("The classic"), app.ticket("Storm warning")
    expect(classic).to_have_class(ON)
    expect(storm).not_to_have_class(ON)
    app.load("Storm warning")
    expect(storm).to_have_class(ON)
    expect(classic).not_to_have_class(ON)
    expect(classic.locator(".preset-load")).not_to_have_attribute(
        "aria-current", "true"
    )
    app.set_number("tone", 10)
    expect(storm).to_have_class(ON)  # changed, but it still came from this ticket


def test_the_tag_says_where_the_sound_came_from(app):
    app.name.fill("Classic two")
    expect(app.origin).to_have_text("The classic, edited")
    app.save.get_by_role("button", name="Save as new").click()
    expect(app.notice).to_have_text("Added Classic two.")
    expect(app.origin).to_have_text("Classic two")
    expect(back_to_my_sound(app)).to_have_count(0)  # a save replaces nothing
    app.save.get_by_role("button", name="Delete Classic two").click()
    app.save.get_by_role("button", name="Confirm: delete Classic two").click()
    expect(app.notice).to_have_text("Deleted Classic two.")
    # The sound stays on the table, but nothing keeps it now.
    expect(app.origin).to_have_text("Classic two · not saved")
    expect(app.save.get_by_role("button", name="Save", exact=True)).to_be_visible()
    app.name.fill("")
    expect(app.origin).to_have_text("Not saved")


def test_the_mood_menu_closes_with_escape_and_gives_the_focus_back(app):
    app.mood_button().click()
    expect(app.mood_button()).to_have_attribute("aria-expanded", "true")
    app.page.keyboard.press("Escape")
    expect(app.mood_button()).to_have_attribute("aria-expanded", "false")
    expect(app.mood_button()).to_be_focused()
    app.mood_button().click()
    app.hero.get_by_role("radio", name="Jazzy").click()  # a click picks and closes
    expect(app.mood_button()).to_have_attribute("aria-expanded", "false")
    expect(app.mood_button()).to_have_accessible_name("Mood: Jazzy")


# --- going back, and what comes next ---


def test_back_to_my_sound_stays_on_the_preset_line_after_the_message_goes(app):
    app.load("Storm warning")
    back = app.hero.get_by_role("button", name="Back to my sound")
    expect(back).to_be_visible()
    back.click()
    expect(app.notice).to_have_text("Back to your sound.")
    assert shape(app) == THE_CLASSIC
    expect(app.origin).to_have_text("The classic")
    expect(back).to_have_count(0)  # one undo, then it is gone


def test_ctrl_z_goes_back_to_my_sound_except_in_a_text_field(app):
    app.load("Storm warning")
    app.name.focus()
    app.page.keyboard.press("Control+z")  # there, it undoes the typing
    expect(app.origin).to_have_text("Storm warning")
    app.focus_page()
    app.page.keyboard.press("Control+z")
    expect(app.notice).to_have_text("Back to your sound.")
    expect(app.origin).to_have_text("The classic")


def test_shaping_after_a_load_drops_the_way_back(app):
    app.load("Storm warning")
    expect(back_to_my_sound(app)).to_be_visible()
    app.set_number("tone", 90)
    # Going back now would lose this change: the way back is no longer offered.
    expect(app.toast).to_have_count(0)
    expect(app.hero.get_by_role("button", name="Back to my sound")).to_have_count(0)
    app.focus_page()
    app.page.keyboard.press("Control+z")
    assert app.value("tone") == 90
    expect(app.origin).to_have_text("Storm warning, edited")


def test_saved_changes_can_be_undone(app):
    app.set_number("tone", 90)
    app.save.get_by_role("button", name="Update").click()
    expect(app.notice).to_have_text("Saved changes to The classic.")
    app.toast.get_by_role("button", name="Undo").click()
    expect(app.notice).to_have_text(
        "The classic is back as it was. The new sound is still on the keyboard."
    )
    [stored] = [p for p in app.backend.presets() if p["name"] == "The classic"]
    assert stored["tone"] == THE_CLASSIC["tone"]
    assert app.value("tone") == 90  # still on the table, one Update from saved
    expect(app.origin).to_have_text("The classic, edited")
    expect(app.save.get_by_role("button", name="Update")).to_be_visible()


def test_a_deleted_preset_can_be_brought_back(app):
    [before] = [p for p in app.backend.presets() if p["name"] == "The classic"]
    app.save.get_by_role("button", name="Delete The classic").click()
    app.save.get_by_role("button", name="Confirm: delete The classic").click()
    expect(app.notice).to_have_text("Deleted The classic.")
    expect(app.origin).to_have_text("The classic · not saved")
    app.toast.get_by_role("button", name="Undo").click()
    expect(app.notice).to_have_text("The classic is back.")
    expect(app.tickets).to_have_count(len(DEMOS))
    # Saved again as it was, and on the table again, as before the delete.
    [again] = [p for p in app.backend.presets() if p["name"] == "The classic"]
    assert {**again, "id": 0} == {**before, "id": 0}
    expect(app.origin).to_have_text("The classic")
    expect(app.ticket("The classic")).to_have_class(ON)


def test_leaving_with_a_sound_not_saved_as_it_is_asks_first(app):
    assert not leaving_asks(app)  # the first preset, as it is stored
    app.set_number("tone", 90)
    assert leaving_asks(app), "changed"
    app.save.get_by_role("button", name="Update").click()
    expect(app.notice).to_have_text("Saved changes to The classic.")
    assert not leaving_asks(app), "saved"


def test_a_guest_is_not_asked_before_leaving(new_page, backend):
    # A guest can't save: asking would only stand in the way.
    app = App(new_page(), backend).open()
    app.set_number("tone", 90)
    assert not leaving_asks(app)
