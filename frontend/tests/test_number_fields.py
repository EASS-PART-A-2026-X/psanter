"""Numbers outside their limits: marked while typed, corrected on leaving the field."""

import pytest
from playwright.sync_api import expect

CRIMSON = "rgb(220, 20, 60)"


@pytest.mark.parametrize(
    ("field", "typed", "becomes", "note"),
    [
        ("Space", "12312", "100", "12312 is too high: set to 100."),
        ("Density", "0", "1", "0 is too low: set to 1."),
        ("Density", "4.5", "5", "4.5 was rounded to 5."),
        ("Velocity", "-5", "1", "-5 is too low: set to 1."),
        ("Attack (ms)", "1e30", "2000", "1e30 is too high: set to 2000."),
        ("Ring (s)", "0.26", "0.5", "0.26 is too low: set to 0.5."),
        ("Ring (s)", "3.14", "3.1", "3.14 was rounded to 3.1."),
        ("Ring (s)", "10.04", "10", "10.04 is too high: set to 10."),
        ("Spread", "", "2", "It can't be empty: put back."),
        # Values that are fine, the limits included, are left exactly as typed.
        ("Strum (ms)", "200", "200", ""),
        ("Tone", "0", "0", ""),
        ("Ring (s)", "0.5", "0.5", ""),
        ("Velocity", "127", "127", ""),
    ],
)
def test_a_number_is_brought_inside_its_limits(app, field, typed, becomes, note):
    row = app.row("Soft rain")
    box = app.field(row, field)
    box.fill(typed)
    app.field(row, "Name").focus()  # the cursor leaves the field
    assert box.input_value() == becomes
    assert app.correction(row, field) == note


def test_a_bad_number_is_marked_in_red_while_it_is_typed(app):
    row = app.row("Soft rain")
    box = app.field(row, "Space")
    assert box.evaluate("e => getComputedStyle(e).outlineColor") != CRIMSON
    box.fill("12312")
    assert box.evaluate("e => getComputedStyle(e).outlineColor") == CRIMSON
    hint = box.locator("xpath=..").locator("small").first
    assert hint.evaluate("e => getComputedStyle(e).color") == CRIMSON
    app.field(row, "Name").focus()
    assert box.evaluate("e => getComputedStyle(e).outlineColor") != CRIMSON


def test_a_good_value_afterwards_clears_the_note(app):
    row = app.row("Soft rain")
    app.fill(row, "Space", 12312)
    assert app.correction(row, "Space") == "12312 is too high: set to 100."
    app.fill(row, "Space", 30)
    assert app.correction(row, "Space") == ""


def test_the_keyboard_follows_the_corrected_value(app):
    row = app.row("Soft rain")  # the preset that is on the keyboard
    app.field(row, "Density").fill("9")
    expect(app.kb.get_by_role("alert")).to_contain_text("Please fix: density")
    app.field(row, "Name").focus()
    expect(app.keys).to_be_visible()
    assert app.field(row, "Density").input_value() == "6"
    assert app.kb.get_by_role("alert").count() == 0
    app.focus_page()
    app.press("a")
    assert len(app.oscs()) == 18  # six notes


def test_typing_a_bad_number_and_clicking_add_at_once_saves_the_corrected_one(app):
    app.field(app.add, "Name").fill("Range test")
    app.field(app.add, "Density").fill("9")
    app.add.get_by_role("button", name="Add preset").click()
    expect(app.notice).to_have_text("Added Range test.")
    saved = next(p for p in app.backend.presets() if p["name"] == "Range test")
    assert saved["density"] == 6


def test_enter_in_the_field_with_a_bad_number_is_refused_by_the_browser(app):
    app.field(app.add, "Name").fill("Enter test")
    space = app.field(app.add, "Space")
    space.fill("12312")
    space.press("Enter")
    app.page.wait_for_timeout(300)
    assert space.evaluate("e => e.validity.rangeOverflow")
    assert len(app.backend.presets()) == 3


def test_the_reported_case_then_save(app):
    row = app.row("Soft rain")
    app.field(row, "Space").fill("12312")
    row.get_by_role("button", name="Save changes").click()
    expect(app.notice).to_have_text("Saved Soft rain.")
    stored = next(p for p in app.backend.presets() if p["name"] == "Soft rain")
    assert stored["space"] == 100
