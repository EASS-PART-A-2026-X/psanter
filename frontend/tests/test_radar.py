"""The radar chart: a form's eight number fields as one shape, with a point per
field that can be dragged or moved with the keys. It writes into the same fields,
so saving and the keyboard work exactly as when the numbers are typed."""

from conftest import App, signed_in
from playwright.sync_api import expect

C_MAJOR = {"mode": "bright", "key": "C", "density": 3, "spread": 1}

# The radar's name for each axis, and the label of the field it moves.
AXES = {
    "Density": "Density",
    "Spread": "Spread",
    "Space": "Space",
    "Ring": "Ring (s)",
    "Attack": "Attack (ms)",
    "Strum": "Strum (ms)",
    "Velocity": "Velocity",
    "Tone": "Tone",
}


def point(form, axis):
    # Each point is a slider named like "Velocity: soft to loud".
    return form.get_by_role("slider", name=f"{axis}:")


def middle(locator) -> tuple[float, float]:
    box = locator.bounding_box()
    return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2


def drag(app, form, axis, to: str, part: float = 1.0) -> None:
    """Drag a point with the mouse: "out" past the edge of the chart, "in" to its
    centre, or "part" of the way out from the centre."""
    knob = point(form, axis)
    knob.scroll_into_view_if_needed()
    x, y = middle(knob)
    cx, cy = middle(form.locator(".radar .hub"))
    # The chart's outer ring is about 0.29 of the drawing's width from the centre.
    reach = form.locator(".radar svg").bounding_box()["width"] * 0.287
    length = ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5
    ux, uy = (x - cx) / length, (y - cy) / length  # along the point's line
    if to == "in":
        tx, ty = cx, cy
    elif to == "out":
        tx, ty = cx + ux * reach * 1.4, cy + uy * reach * 1.4
    else:  # inner ring at 26/124 of the reach, outer ring at the reach
        inner = reach * 26 / 124
        tx = cx + ux * (inner + part * (reach - inner))
        ty = cy + uy * (inner + part * (reach - inner))
    app.page.mouse.move(x, y)
    app.page.mouse.down()
    app.page.mouse.move(tx, ty, steps=8)
    app.page.mouse.up()


def value(app, form, axis) -> float:
    return float(app.field(form, AXES[axis]).input_value())


def test_each_point_shows_its_field(app):
    row = app.row("Soft rain")
    for axis, label in AXES.items():
        typed = float(app.field(row, label).input_value())
        assert float(point(row, axis).get_attribute("aria-valuenow")) == typed, axis
    density = int(value(app, row, "Density"))
    assert point(row, "Density").get_attribute("aria-valuetext") == f"{density} notes"
    assert point(row, "Velocity").get_attribute("aria-valuemax") == "127"


def test_keys_move_a_point_and_its_field(app):
    density = point(app.add, "Density")
    density.focus()
    density.press("ArrowUp")
    assert value(app, app.add, "Density") == 5
    density.press("ArrowLeft")
    assert value(app, app.add, "Density") == 4
    density.press("End")
    assert value(app, app.add, "Density") == 6
    density.press("ArrowUp")  # already at the top: stays
    assert value(app, app.add, "Density") == 6
    density.press("Home")
    assert value(app, app.add, "Density") == 1
    attack = point(app.add, "Attack")
    attack.focus()
    attack.press("PageUp")  # a tenth of 0 to 2000
    assert value(app, app.add, "Attack") == 200
    attack.press("ArrowRight")  # one step of 10 ms
    assert value(app, app.add, "Attack") == 210
    ring = point(app.add, "Ring")
    ring.focus()
    ring.press("ArrowUp")  # one step of 0.5 s
    assert value(app, app.add, "Ring") == 4.5
    expect(ring).to_have_attribute("aria-valuetext", "4.5 s")
    expect(app.add.locator(".radar-readout")).to_have_text("Ring: 4.5 s, short to long")


def test_keys_do_not_scroll_the_page(app):
    # The first preset: there is page below it, so these keys could scroll it.
    tone = point(app.row("Soft rain"), "Tone")
    tone.focus()
    before = app.page.evaluate("window.scrollY")
    assert app.page.evaluate("document.body.scrollHeight - innerHeight") > before
    for key in ["PageDown", "End", "ArrowDown"]:
        tone.press(key)
    assert app.page.evaluate("window.scrollY") == before


def test_typing_in_a_field_moves_its_point(app):
    app.fill(app.add, "Tone", 90)
    expect(point(app.add, "Tone")).to_have_attribute("aria-valuenow", "90")
    # While a number outside the limits is typed, the point waits at the edge.
    app.field(app.add, "Space").fill("12312")
    expect(point(app.add, "Space")).to_have_attribute("aria-valuenow", "100")
    app.field(app.add, "Space").blur()
    assert value(app, app.add, "Space") == 100


def test_dragging_out_and_in_reaches_both_limits(app):
    drag(app, app.add, "Velocity", "out")
    assert value(app, app.add, "Velocity") == 127
    drag(app, app.add, "Velocity", "in")
    assert value(app, app.add, "Velocity") == 1
    drag(app, app.add, "Ring", "out")
    assert value(app, app.add, "Ring") == 10
    drag(app, app.add, "Spread", "in")
    assert value(app, app.add, "Spread") == 1


def test_a_drag_snaps_to_whole_steps(app):
    drag(app, app.add, "Attack", "part", 0.5)
    attack = value(app, app.add, "Attack")
    assert 800 <= attack <= 1200 and attack % 10 == 0, attack
    drag(app, app.add, "Strum", "part", 0.3)
    strum = value(app, app.add, "Strum")
    assert 40 <= strum <= 80 and strum % 5 == 0, strum
    drag(app, app.add, "Ring", "part", 0.5)
    ring = value(app, app.add, "Ring")
    assert 4 <= ring <= 6 and ring * 2 == int(ring * 2), ring


def test_a_press_on_the_centre_or_with_another_button_changes_nothing(app):
    hub = app.add.locator(".radar .hub")
    hub.scroll_into_view_if_needed()
    before = {axis: value(app, app.add, axis) for axis in AXES}
    app.page.mouse.click(*middle(hub))
    # Near the far end of Velocity's line: a left press there would set it to 127.
    x, y = middle(point(app.add, "Velocity"))
    cx, cy = middle(hub)
    end = (cx + (x - cx) * 1.4, cy + (y - cy) * 1.4)
    app.page.mouse.click(*end, button="right")
    app.page.mouse.click(*end, button="middle")
    assert {axis: value(app, app.add, axis) for axis in AXES} == before


def test_the_dashed_outline_is_the_saved_shape(app):
    row = app.row("Soft rain")
    shape, saved = row.locator("polygon.shape"), row.locator("polygon.saved")
    assert shape.get_attribute("points") == saved.get_attribute("points")
    point(row, "Tone").focus()
    app.page.keyboard.press("End")
    assert shape.get_attribute("points") != saved.get_attribute("points")
    # No legend on screen: the radar's name says what its dashed outline is.
    expect(row.get_by_role("group", name="Sound shape")).to_have_accessible_name(
        "Sound shape. Dashed outline: Saved."
    )
    expect(app.add.get_by_role("group", name="Sound shape")).to_have_accessible_name(
        "Sound shape. Dashed outline: Starting values."
    )


def test_a_dragged_shape_is_saved_and_survives_a_reload(app):
    row = app.row("Late study session")
    drag(app, row, "Velocity", "out")
    drag(app, row, "Density", "in")
    row.get_by_role("button", name="Save changes").click()
    expect(app.notice).to_have_text("Saved Late study session.")
    stored = next(p for p in app.backend.presets() if p["name"] == "Late study session")
    assert (stored["velocity"], stored["density"]) == (127, 1)
    # The form now shows what was stored, so the two outlines agree again.
    row = app.row("Late study session")
    shape, saved = row.locator("polygon.shape"), row.locator("polygon.saved")
    assert shape.get_attribute("points") == saved.get_attribute("points")
    app.page.reload()
    row = app.row("Late study session")
    expect(point(row, "Velocity")).to_have_attribute("aria-valuenow", "127")


def test_the_keyboard_hears_a_drag_at_once(app):
    app.play_draft(**C_MAJOR)
    drag(app, app.add, "Density", "out")
    expect(
        app.kb.get_by_text("Playing: a new sound (bright, C), not saved yet")
    ).to_be_visible()
    app.page.wait_for_timeout(400)  # the new chord map arrives
    assert app.backend.requests("density=6")
    app.press("a")
    expect(app.readout).to_contain_text("C4: chord I in C Major, notes ")
    notes = app.readout.inner_text().split("notes ")[1].split()
    assert len(notes) == 6, notes


def test_a_letter_key_still_plays_while_a_point_is_focused(app):
    app.play_draft(**C_MAJOR)
    point(app.add, "Tone").focus()
    app.page.keyboard.down("a")
    expect(app.readout).to_have_text("C4: chord I in C Major, notes C4 E4 G4")
    app.page.keyboard.up("a")


def test_a_correction_note_goes_when_the_radar_sets_the_field(app):
    app.fill(app.add, "Space", 12312)
    note = app.add.locator("small.corrected")
    expect(note).to_have_text("12312 is too high: set to 100.")
    point(app.add, "Space").focus()
    app.page.keyboard.press("Home")
    assert value(app, app.add, "Space") == 0
    expect(note).to_have_count(0)


def test_tab_reaches_every_point_after_the_fields(app):
    app.field(app.add, "Sustain pedal").focus()
    reached = []
    for _ in AXES:
        app.page.keyboard.press("Tab")
        reached.append(
            app.page.evaluate("document.activeElement.getAttribute('aria-label')")
        )
    assert [name.split(":")[0] for name in reached] == [
        "Density",
        "Spread",
        "Space",
        "Ring",
        "Attack",
        "Strum",
        "Velocity",
        "Tone",
    ]


def test_clicking_a_label_changes_nothing(app):
    before = {axis: value(app, app.add, axis) for axis in AXES}
    for axis in AXES:
        label = app.add.locator(".radar text.label", has_text=axis)
        label.scroll_into_view_if_needed()
        label.click()
    assert {axis: value(app, app.add, axis) for axis in AXES} == before


def test_a_release_the_radar_never_hears_ends_the_drag(app):
    knob = point(app.add, "Velocity")
    knob.scroll_into_view_if_needed()
    app.page.mouse.move(*middle(knob))
    app.page.mouse.down()
    # As when the button is let go outside the window: the radar gets no pointerup.
    app.add.locator(".radar svg").evaluate("svg => svg.releasePointerCapture(1)")
    app.page.mouse.move(5, 5)
    app.page.mouse.up()
    before = value(app, app.add, "Velocity")
    app.page.mouse.move(*middle(app.add.locator(".radar .hub")), steps=5)
    assert value(app, app.add, "Velocity") == before  # moving alone drags nothing


def touchscreen(page):
    """Real touch input, finger by finger, through the browser's own protocol."""
    cdp = page.context.new_cdp_session(page)
    cdp.send("Emulation.setTouchEmulationEnabled", {"enabled": True})

    def send(kind: str, *fingers: tuple[float, float]) -> None:
        points = [{"x": x, "y": y, "id": i} for i, (x, y) in enumerate(fingers)]
        cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": points})

    return send


def test_one_finger_drags_a_point_without_scrolling(new_page, backend):
    app = App(new_page(), backend).open()
    touch = touchscreen(app.page)
    knob = point(app.add, "Velocity")
    knob.scroll_into_view_if_needed()
    (x, y), (cx, cy) = middle(knob), middle(app.add.locator(".radar .hub"))
    scrolled = app.page.evaluate("scrollY")
    touch("touchStart", (x, y))
    for k in range(1, 6):
        touch("touchMove", (x + (cx - x) * k / 5, y + (cy - y) * k / 5))
    touch("touchEnd")
    assert value(app, app.add, "Velocity") == 1
    assert app.page.evaluate("scrollY") == scrolled


def test_a_second_finger_does_not_take_over_the_drag(new_page, backend):
    app = App(new_page(), backend).open()
    touch = touchscreen(app.page)
    velocity, tone = point(app.add, "Velocity"), point(app.add, "Tone")
    velocity.scroll_into_view_if_needed()
    v, t, hub = middle(velocity), middle(tone), middle(app.add.locator(".radar .hub"))
    touch("touchStart", v)
    touch("touchStart", v, t)  # a second finger lands on Tone
    touch("touchMove", hub, t)  # the first finger slides to the centre
    touch("touchEnd")
    assert value(app, app.add, "Velocity") == 1
    assert value(app, app.add, "Tone") == 50  # untouched


def test_another_pointer_cannot_move_or_end_the_drag(new_page, backend):
    app = App(new_page(), backend).open()
    touch = touchscreen(app.page)
    velocity, tone = point(app.add, "Velocity"), point(app.add, "Tone")
    velocity.scroll_into_view_if_needed()
    v, t, hub = middle(velocity), middle(tone), middle(app.add.locator(".radar .hub"))
    # A second finger lands on Tone and slides to the centre: nothing moves.
    touch("touchStart", v)
    touch("touchStart", v, t)
    touch("touchMove", v, hub)
    assert (value(app, app.add, "Velocity"), value(app, app.add, "Tone")) == (80, 50)
    touch("touchEnd")
    # While a finger drags, a mouse click on the chart (a touch-screen laptop has
    # both) does not end the finger's drag.
    touch("touchStart", v)
    app.page.mouse.click(*middle(app.add.locator(".radar .ring").first))
    touch("touchMove", hub)
    touch("touchEnd")
    assert value(app, app.add, "Velocity") == 1


def test_on_a_phone_nothing_below_the_radar_moves(new_page, backend):
    page = new_page()
    page.set_viewport_size({"width": 375, "height": 740})
    app = App(signed_in(page, backend), backend).open()
    button = app.add.get_by_role("button", name="Add preset")
    top = "b => b.getBoundingClientRect().top + window.scrollY"
    where = button.evaluate(top)
    for axis in AXES:  # the line under the radar now names this point
        point(app.add, axis).focus()
        assert button.evaluate(top) == where, axis
