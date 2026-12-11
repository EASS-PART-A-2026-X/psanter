"""The key with the arrow keys: left and right move it one step from anywhere on the
page, and two small boxes beside the Key label show it and do the same. A tip above
them says so once, for three seconds, 8 seconds after the player first clicks or
presses a key.

The tip's tests stop the page's clock (Playwright's page.clock), so 8 seconds pass
when the test says, not in real time."""

import pytest
from conftest import DEMOS, App
from playwright.sync_api import expect


def step(app: App, name: str):
    return app.shape.get_by_role("button", name=name, exact=True)


def tip(app: App):
    return app.page.locator(".key-tip")


def test_the_arrow_keys_move_the_key_one_step(app):
    app.choose_key("B")
    app.focus_page()
    app.page.keyboard.press("ArrowRight")  # from the last key, round to the first
    assert app.chosen_key() == "C"
    app.page.keyboard.press("ArrowRight")
    assert app.chosen_key() == "C♯"
    app.page.keyboard.press("ArrowLeft")
    app.page.keyboard.press("ArrowLeft")
    assert app.chosen_key() == "B"
    # Screen readers hear it, for the focus hasn't moved.
    expect(app.shape.locator(".key-steps [role=status]")).to_have_text("Key: B")
    # The keyboard plays the new key's chords.
    with app.page.expect_response("**/chord-map?*key=C&*"):
        app.page.keyboard.press("ArrowRight")
    app.press("a")
    expect(app.readout).to_contain_text("C")
    assert app.errors == []


def test_the_box_of_a_held_arrow_key_sinks(app):
    app.focus_page()
    app.page.keyboard.down("ArrowLeft")
    expect(step(app, "Key down")).to_have_class("key-step down")
    expect(step(app, "Key up")).to_have_class("key-step")
    key = app.chosen_key()
    app.page.keyboard.down("ArrowLeft")  # held down, a key repeats: one step only
    assert app.chosen_key() == key
    app.page.keyboard.up("ArrowLeft")
    expect(step(app, "Key down")).to_have_class("key-step")


def test_the_boxes_move_the_key_too(app):
    app.choose_key("C")
    step(app, "Key up").click()
    assert app.chosen_key() == "C♯"
    step(app, "Key down").click()
    step(app, "Key down").click()
    assert app.chosen_key() == "B"


def test_the_arrow_keys_still_belong_to_the_controls_that_use_them(app):
    app.choose_key("D")
    app.focus_page()
    before = app.value("density")
    app.slider("density").press("ArrowRight")  # the radar's point
    assert app.value("density") > before
    assert app.chosen_key() == "D"
    app.page.get_by_role("radio", name="Match system").press("ArrowRight")
    assert app.chosen_key() == "D"
    app.page.get_by_role("radio", name="Match system").press("ArrowLeft")
    app.mood_button().click()
    app.hero.get_by_role("radio", name="Dreamy").press("ArrowRight")
    assert app.chosen_key() == "D"
    app.page.keyboard.press("Escape")
    app.kb.get_by_role("combobox", name="Layer").press("ArrowRight")
    assert app.chosen_key() == "D"
    # The small piano: one step, not two.
    app.shape.get_by_role("radio", checked=True).press("ArrowRight")
    assert app.chosen_key() == "E♭"


@pytest.mark.parametrize("modifier", ["Alt", "Control", "Meta", "Shift"])
def test_an_arrow_key_with_a_modifier_is_the_browsers(app, modifier):
    key = app.chosen_key()
    app.focus_page()
    # Sent to the page only: a real Alt+Left would leave it.
    app.js(
        "window.dispatchEvent(new KeyboardEvent('keydown', "
        f"{{key: 'ArrowLeft', {modifier_flag(modifier)}: true}}))"
    )
    assert app.chosen_key() == key


def modifier_flag(modifier: str) -> str:
    return {"Control": "ctrlKey"}.get(modifier, f"{modifier.lower()}Key")


def with_clock(new_page, backend, **options) -> App:
    """The app, which may show its tip, with its clock stopped once it has loaded."""
    page = new_page(offer=True, **options)
    page.clock.install()
    app = App(page, backend).open()
    page.clock.pause_at(page.evaluate("Date.now()") + 100)
    return app


def test_a_tip_shows_the_arrow_keys_once_for_three_seconds(new_page, backend):
    app = with_clock(new_page, backend)
    app.page.clock.run_for(60_000)  # nothing happens before the player does
    expect(tip(app)).to_have_count(0)
    app.focus_page()
    app.page.clock.run_for(7_500)
    expect(tip(app)).to_have_count(0)
    app.page.clock.run_for(1_000)
    expect(tip(app)).to_be_visible()
    # It points at the two boxes, from just above them.
    boxes, says = step(app, "Key up").bounding_box(), tip(app).bounding_box()
    assert 5 < boxes["y"] - (says["y"] + says["height"]) < 20
    assert says["x"] < boxes["x"] < says["x"] + says["width"]
    app.page.clock.run_for(3_000)
    expect(tip(app)).to_have_count(0)

    app.page.reload()  # once only
    expect(app.tickets).to_have_count(len(DEMOS))
    app.focus_page()
    app.page.clock.run_for(15_000)
    expect(tip(app)).to_have_count(0)
    assert app.errors == []


def test_no_tip_for_a_player_who_found_the_arrow_keys(new_page, backend):
    app = with_clock(new_page, backend)
    app.focus_page()
    app.page.keyboard.press("ArrowRight")
    app.page.clock.run_for(15_000)
    expect(tip(app)).to_have_count(0)


def test_no_tip_on_a_phone(new_page, backend):
    app = with_clock(
        new_page,
        backend,
        viewport={"width": 390, "height": 844},
        has_touch=True,
        is_mobile=True,
    )
    step(app, "Key up").tap()  # the boxes work there too
    app.page.clock.run_for(15_000)
    expect(tip(app)).to_have_count(0)


def test_the_tip_waits_for_the_tour(new_page, backend):
    app = with_clock(new_page, backend, tour=True)
    app.focus_page()
    app.page.clock.run_for(15_000)
    expect(tip(app)).to_have_count(0)
    app.page.get_by_role("button", name="Skip the tour").click()
    app.focus_page()
    app.page.clock.run_for(8_500)
    expect(tip(app)).to_be_visible()
