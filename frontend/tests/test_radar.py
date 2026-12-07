"""The radar chart in the Shape panel: the eight numbers of the sound on the table
as one shape, with a point per number that can be dragged or moved with the keys.
It keeps every value inside the backend's limits, so there is nothing to correct
before saving."""

from conftest import App, signed_in
from playwright.sync_api import expect

C_MAJOR = {"mode": "bright", "key": "C", "density": 3, "spread": 1}
# The radar's eight points, clockwise from the top, by the page's names.
AXES = ["Density", "Spread", "Space", "Ring", "Attack", "Strum", "Loudness", "Tone"]
FIELD = {
    "Density": "density",
    "Spread": "spread",
    "Space": "space",
    "Ring": "ring_s",
    "Attack": "attack_ms",
    "Strum": "strum_ms",
    "Loudness": "velocity",
    "Tone": "tone",
}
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
# The touch tests first move Tone up its line: The classic's is 0, where a slide
# to the centre would leave it as it is.
TONE = 35


def point(app, axis):
    # Each point is a slider named like "Loudness: soft to loud".
    return app.shape.get_by_role("slider", name=f"{axis}:")


def middle(locator) -> tuple[float, float]:
    box = locator.bounding_box()
    return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2


def chart(app) -> tuple[float, float, float]:
    """Where the radar's centre is on screen, and how far its outer ring is from
    it: (200, 180) and 124 in the drawing's own units (Radar.tsx)."""
    return app.shape.locator(".radar svg").evaluate(
        """svg => {
          const m = svg.getScreenCTM();
          const c = new DOMPoint(200, 180).matrixTransform(m);
          return [c.x, c.y, 124 * m.a];
        }"""
    )


def centre(app) -> tuple[float, float]:
    cx, cy, _ = chart(app)
    return cx, cy


def drag(app, axis, to: str, part: float = 1.0) -> None:
    """Drag a point with the mouse: "out" past the edge of the chart, "in" to its
    centre, or "part" of the way out from the centre."""
    knob = point(app, axis)
    # In the middle of the window, as a player drags it: at the window's top edge
    # the message at the top of the page could be over it.
    knob.evaluate("k => k.scrollIntoView({ block: 'center' })")
    x, y = middle(knob)
    cx, cy, reach = chart(app)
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


def value(app, axis) -> float:
    return float(point(app, axis).get_attribute("aria-valuenow"))


def values(app) -> dict[str, float]:
    return {axis: value(app, axis) for axis in AXES}


def test_each_point_shows_the_sound_on_the_table(app):
    # The page opens with the first preset, The classic, on the table.
    assert {FIELD[axis]: v for axis, v in values(app).items()} == THE_CLASSIC
    assert point(app, "Density").get_attribute("aria-valuetext") == "4 notes"
    assert point(app, "Loudness").get_attribute("aria-valuemax") == "127"
    app.load("Storm warning")
    expect(point(app, "Density")).to_have_attribute("aria-valuenow", "6")
    expect(point(app, "Ring")).to_have_attribute("aria-valuetext", "2.5 s")


def test_keys_move_a_point_inside_its_limits(app):
    density = point(app, "Density")
    density.focus()
    density.press("ArrowUp")
    assert value(app, "Density") == 5
    density.press("ArrowLeft")
    assert value(app, "Density") == 4
    density.press("End")
    assert value(app, "Density") == 6
    density.press("ArrowUp")  # already at the top: stays
    assert value(app, "Density") == 6
    density.press("Home")
    assert value(app, "Density") == 1
    density.press("ArrowDown")  # already at the bottom: stays
    assert value(app, "Density") == 1
    attack = point(app, "Attack")
    attack.focus()
    attack.press("Home")
    attack.press("PageUp")  # a tenth of 0 to 2000
    assert value(app, "Attack") == 200
    attack.press("ArrowRight")  # one step of 10 ms
    assert value(app, "Attack") == 210
    ring = point(app, "Ring")
    ring.focus()
    ring.press("ArrowDown")  # one step of 0.5 s, down from the top
    assert value(app, "Ring") == 9.5
    expect(ring).to_have_attribute("aria-valuetext", "9.5 s")
    # The box beside the radar shows the point in hand, between its two ends.
    expect(app.shape.locator(".axis-read")).to_have_text("Ring9.5 sshortlong")


def test_keys_do_not_scroll_the_page(app):
    tone = point(app, "Tone")
    tone.focus()
    before = app.page.evaluate("window.scrollY")
    # There is page below the radar, so these keys could scroll it.
    assert app.page.evaluate("document.body.scrollHeight - innerHeight") > before
    for key in ["PageDown", "End", "ArrowDown"]:
        tone.press(key)
    assert app.page.evaluate("window.scrollY") == before


def test_dragging_out_and_in_reaches_both_limits(app):
    drag(app, "Loudness", "out")
    assert value(app, "Loudness") == 127
    drag(app, "Loudness", "in")
    assert value(app, "Loudness") == 1
    drag(app, "Ring", "in")  # The classic's rings the longest
    assert value(app, "Ring") == 0.5
    drag(app, "Tone", "out")  # from the bottom of its range to the top
    assert value(app, "Tone") == 100
    drag(app, "Spread", "in")
    assert value(app, "Spread") == 1


def test_a_drag_snaps_to_whole_steps(app):
    drag(app, "Attack", "part", 0.5)
    attack = value(app, "Attack")
    assert 800 <= attack <= 1200 and attack % 10 == 0, attack
    drag(app, "Strum", "part", 0.3)
    strum = value(app, "Strum")
    assert 40 <= strum <= 80 and strum % 5 == 0, strum
    drag(app, "Ring", "part", 0.5)
    ring = value(app, "Ring")
    assert 4 <= ring <= 6 and ring * 2 == int(ring * 2), ring


def test_a_press_on_the_centre_or_with_another_button_changes_nothing(app):
    point(app, "Loudness").scroll_into_view_if_needed()
    before = values(app)
    app.page.mouse.click(*centre(app))
    # Near the far end of Loudness's line: a left press there would set it to 127.
    x, y = middle(point(app, "Loudness"))
    cx, cy = centre(app)
    end = (cx + (x - cx) * 1.4, cy + (y - cy) * 1.4)
    app.page.mouse.click(*end, button="right")
    app.page.mouse.click(*end, button="middle")
    assert values(app) == before


def test_the_dashed_outline_is_the_moods_starting_sound(app):
    shape = app.shape.locator("polygon.shape")
    start = app.shape.locator("polygon.saved")
    # No legend on screen: the radar's name says what its dashed outline is.
    radar = app.shape.get_by_role("group", name="Sound shape")
    expect(radar).to_have_accessible_name(
        "Sound shape. Dashed outline: Dreamy's starting sound."
    )
    assert shape.get_attribute("points") != start.get_attribute("points")
    app.shape.get_by_role("button", name="Back to Dreamy's starting sound").click()
    expect(shape).to_have_attribute("points", start.get_attribute("points"))
    point(app, "Tone").focus()
    app.page.keyboard.press("End")
    assert shape.get_attribute("points") != start.get_attribute("points")
    app.load("Late study session")
    expect(radar).to_have_accessible_name(
        "Sound shape. Dashed outline: Lo-fi's starting sound."
    )


def test_a_dragged_shape_is_saved_and_survives_a_reload(app):
    app.load("Late study session")
    drag(app, "Loudness", "out")
    drag(app, "Density", "in")
    app.save.get_by_role("button", name="Update").click()
    expect(app.notice).to_have_text("Saved changes to Late study session.")
    stored = next(p for p in app.backend.presets() if p["name"] == "Late study session")
    assert (stored["velocity"], stored["density"]) == (127, 1)
    app.page.reload()
    app.load("Late study session")
    expect(point(app, "Loudness")).to_have_attribute("aria-valuenow", "127")
    expect(point(app, "Density")).to_have_attribute("aria-valuenow", "1")


def test_the_keyboard_hears_a_drag_at_once(app):
    app.play_sound(**C_MAJOR)
    drag(app, "Density", "out")
    app.page.wait_for_timeout(400)  # the new chord map arrives
    assert app.backend.requests("density=6")
    app.press("a")
    expect(app.readout).to_contain_text("C4: home, chord I in C Major, notes ")
    notes = app.readout.inner_text().split("notes ")[1].split()
    assert len(notes) == 6, notes


def test_a_letter_key_still_plays_while_a_point_is_focused(app):
    app.play_sound(**C_MAJOR)
    point(app, "Tone").focus()
    app.page.keyboard.down("a")
    expect(app.readout).to_have_text("C4: home, chord I in C Major, notes C4 E4 G4")
    app.page.keyboard.up("a")
    assert value(app, "Tone") == 50  # the letter did not move the point


def test_tab_reaches_every_point_in_order(app):
    app.shape.get_by_role("button", name="Back to Dreamy's starting sound").focus()
    reached = []
    for _ in AXES:
        app.page.keyboard.press("Tab")
        reached.append(
            app.page.evaluate("document.activeElement.getAttribute('aria-label')")
        )
    assert [name.split(":")[0] for name in reached] == AXES


def test_clicking_a_label_changes_nothing(app):
    before = values(app)
    for axis in AXES:
        label = app.shape.locator(".radar text.label", has_text=axis)
        label.scroll_into_view_if_needed()
        label.click()
    assert values(app) == before


def test_a_release_the_radar_never_hears_ends_the_drag(app):
    knob = point(app, "Loudness")
    knob.scroll_into_view_if_needed()
    app.page.mouse.move(*middle(knob))
    app.page.mouse.down()
    # As when the button is let go outside the window: the radar gets no pointerup.
    app.shape.locator(".radar svg").evaluate("svg => svg.releasePointerCapture(1)")
    app.page.mouse.move(5, 5)
    app.page.mouse.up()
    before = value(app, "Loudness")
    app.page.mouse.move(*centre(app), steps=5)
    assert value(app, "Loudness") == before  # moving alone drags nothing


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
    knob = point(app, "Loudness")
    knob.scroll_into_view_if_needed()
    (x, y), (cx, cy) = middle(knob), centre(app)
    scrolled = app.page.evaluate("scrollY")
    touch("touchStart", (x, y))
    for k in range(1, 6):
        touch("touchMove", (x + (cx - x) * k / 5, y + (cy - y) * k / 5))
    touch("touchEnd")
    assert value(app, "Loudness") == 1
    assert app.page.evaluate("scrollY") == scrolled


def test_a_second_finger_does_not_take_over_the_drag(new_page, backend):
    app = App(new_page(), backend).open()
    app.set_number("tone", TONE)
    touch = touchscreen(app.page)
    loudness, tone = point(app, "Loudness"), point(app, "Tone")
    loudness.scroll_into_view_if_needed()
    v, t, mid = middle(loudness), middle(tone), centre(app)
    touch("touchStart", v)
    touch("touchStart", v, t)  # a second finger lands on Tone
    touch("touchMove", mid, t)  # the first finger slides to the centre
    touch("touchEnd")
    assert value(app, "Loudness") == 1
    assert value(app, "Tone") == TONE  # untouched


def test_another_pointer_cannot_move_or_end_the_drag(new_page, backend):
    app = App(new_page(), backend).open()
    app.set_number("tone", TONE)
    touch = touchscreen(app.page)
    loudness, tone = point(app, "Loudness"), point(app, "Tone")
    loudness.scroll_into_view_if_needed()
    v, t, mid = middle(loudness), middle(tone), centre(app)
    # A second finger lands on Tone and slides to the centre: nothing moves.
    touch("touchStart", v)
    touch("touchStart", v, t)
    touch("touchMove", v, mid)
    assert (value(app, "Loudness"), value(app, "Tone")) == (
        THE_CLASSIC["velocity"],
        TONE,
    )
    touch("touchEnd")
    # While a finger drags, a mouse click on the chart (a touch-screen laptop has
    # both) does not end the finger's drag.
    touch("touchStart", v)
    app.page.mouse.click(*middle(app.shape.locator(".radar .ring").first))
    touch("touchMove", mid)
    touch("touchEnd")
    assert value(app, "Loudness") == 1


def test_on_a_phone_nothing_below_the_radar_moves(new_page, backend):
    page = new_page()
    page.set_viewport_size({"width": 375, "height": 740})
    app = App(signed_in(page, backend), backend).open()
    top = "b => b.getBoundingClientRect().top + window.scrollY"
    pedal, play = app.pedal(), app.kb
    where = (pedal.evaluate(top), play.evaluate(top))
    for axis in AXES:  # the box beside the radar now names this point
        point(app, axis).focus()
        assert (pedal.evaluate(top), play.evaluate(top)) == where, axis
