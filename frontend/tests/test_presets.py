"""The presets: the tickets in the Save panel, and saving, updating and deleting
the sound on the table, with what goes wrong."""

import json
import re

from conftest import API, DEMOS, PLAY, App, signed_in
from playwright.sync_api import expect


def save_as_new(app, name: str) -> None:
    app.name.fill(name)
    app.save.get_by_role("button", name="Save as new").click()


def test_list_shows_the_demo_presets(app):
    assert app.tickets.locator(".p-name").all_inner_texts() == DEMOS
    assert app.tickets.locator(".p-meta").all_text_contents() == [
        "Dreamy · D",
        "Dreamy · D",
        "Lo-fi · F",
        "Tense · C♯",
    ]
    # The page opens with the first one on the table.
    expect(app.ticket("The classic").locator(".preset-load")).to_have_attribute(
        "aria-current", "true"
    )


def test_each_ticket_shows_its_own_sound_shape(app):
    """A ticket's emblem is its preset's eight numbers drawn small: two presets
    look alike exactly when they sound alike."""
    shapes = app.tickets.locator(".p-fill").evaluate_all(
        "all => all.map(p => p.getAttribute('points'))"
    )
    assert len(set(shapes)) == len(DEMOS)  # the demos all sound different
    first = {k: v for k, v in app.backend.presets()[0].items() if k != "id"}
    app.backend.post({**first, "name": "The classic again"})  # the same sound
    app.save.get_by_role("button", name="Reload presets").click()
    copy = app.ticket("The classic again").locator(".p-fill").get_attribute("points")
    assert copy == shapes[0]


def test_save_as_new_shows_a_message_and_the_ticket_at_once(app):
    app.choose_mood("Hopeful")
    app.choose_key("G")
    save_as_new(app, "Sunday morning")
    expect(app.notice).to_have_text("Added Sunday morning.")
    expect(app.tickets).to_have_count(len(DEMOS) + 1)
    new = app.ticket("Sunday morning")
    expect(new.locator(".preset-load")).to_have_attribute("aria-current", "true")
    expect(new.locator(".p-meta")).to_have_text("Hopeful · G")
    expect(app.origin).to_have_text("Sunday morning")
    app.page.reload()
    expect(app.tickets).to_have_count(len(DEMOS) + 1)
    expect(app.ticket("Sunday morning").locator(".p-meta")).to_have_text("Hopeful · G")
    assert app.backend.requests('"POST /presets HTTP/1.1" 201')


def test_a_confirmed_save_stamps_its_ticket(app):
    save_as_new(app, "Stamped")
    # The stamp comes after the backend's reply, on the new ticket, then goes.
    expect(app.ticket("Stamped")).to_have_class(re.compile(r"\bstamped\b"))
    expect(app.ticket("Stamped")).not_to_have_class(re.compile(r"\bstamped\b"))


# Every field changed from its starting value, so a field the page forgot to send
# or sent wrong would show.
EXACT = {
    "name": "Exact JSON",
    "mode": "jazzy",
    "key": "Bb",
    "density": 5,
    "spread": 3,
    "velocity": 100,
    "tone": 70,
    "space": 25,
    "strum_ms": 30,
    "attack_ms": 120,
    "ring_s": 6.5,
    "sustain_pedal": True,
    "instrument": "harp",
    "layer": "synth",
    "layer_level": 70,
}


def test_save_sends_exactly_the_sound_on_the_table_as_json(app):
    sent = []

    def record(route):
        sent.append(route.request)
        route.continue_()

    app.page.route("**/presets", record)
    app.choose_mood("Jazzy")
    app.choose_key("Bb")
    for field in ("density", "spread", "velocity", "tone", "space"):
        app.set_number(field, EXACT[field])
    app.set_number("strum_ms", 30)
    app.set_number("attack_ms", 120)
    app.set_number("ring_s", 6.5)
    if app.pedal().get_attribute("aria-pressed") != "true":
        app.pedal().click()
    app.kb.get_by_label("Sound", exact=True).select_option("harp")
    app.kb.get_by_label("Layer", exact=True).select_option("synth")
    level = app.kb.get_by_role("slider", name="Layer level")
    level.press("End")
    for _ in range(3):
        level.press("ArrowLeft")
    expect(level).to_have_value("70")
    save_as_new(app, "Exact JSON")
    expect(app.notice).to_have_text("Added Exact JSON.")

    posts = [request for request in sent if request.method == "POST"]
    assert len(posts) == 1
    assert posts[0].headers["content-type"] == "application/json"
    assert posts[0].post_data_json == EXACT  # these keys, these values, nothing else
    stored = next(p for p in app.backend.presets() if p["name"] == "Exact JSON")
    assert stored == {**EXACT, "id": stored["id"]}


def test_update_survives_a_reload(app):
    late_id = app.backend.preset_id("Late study session")
    before = next(p for p in app.backend.presets() if p["id"] == late_id)
    app.load("Late study session")
    app.name.fill("  Late night  ")
    app.set_number("density", 6)
    app.pedal().click()
    app.save.get_by_role("button", name="Update").click()
    expect(app.notice).to_have_text("Saved changes to Late night.")
    expect(app.name).to_have_value("Late night")  # trimmed, as stored
    expect(app.tickets).to_have_count(len(DEMOS))  # changed in place, not added
    app.page.reload()
    stored = next(p for p in app.backend.presets() if p["name"] == "Late night")
    assert (stored["density"], stored["sustain_pedal"], stored["mode"]) == (
        6,
        not before["sustain_pedal"],
        "lofi",
    )
    assert app.backend.requests(f'"PATCH /presets/{late_id} HTTP/1.1" 200')


def test_update_shows_only_for_a_changed_preset_and_leads_when_the_name_stays(app):
    app.load("Late study session")
    update = app.save.get_by_role("button", name="Update")
    expect(update).to_have_count(0)  # nothing changed yet
    app.set_number("density", 5)
    # The same name: Update is the main action, and Enter does it. Save as new
    # would make a second preset with the same name.
    expect(update).to_have_class("primary")
    app.name.press("Enter")
    expect(app.notice).to_have_text("Saved changes to Late study session.")
    expect(update).to_have_count(0)
    expect(app.tickets).to_have_count(len(DEMOS))
    # A new name: Save as new is the main action again.
    app.name.fill("Late study, denser")
    expect(update).to_have_class("secondary")
    app.name.press("Enter")
    expect(app.notice).to_have_text("Added Late study, denser.")
    expect(app.tickets).to_have_count(len(DEMOS) + 1)


def test_delete_asks_first_and_removes_it_from_the_backend(app):
    classic_id = app.backend.preset_id("The classic")
    ticket = app.ticket("The classic")
    ticket.get_by_role("button", name="Delete The classic").click()
    # The same button now asks, with no time limit; Escape takes it back.
    confirm = ticket.get_by_role("button", name="Confirm: delete The classic")
    expect(confirm).to_be_focused()
    app.page.keyboard.press("Escape")
    expect(confirm).to_have_count(0)
    assert len(app.backend.presets()) == len(DEMOS)
    ticket.get_by_role("button", name="Delete The classic").click()
    confirm.click()
    expect(app.notice).to_have_text("Deleted The classic.")
    expect(app.tickets).to_have_count(len(DEMOS) - 1)
    assert all(p["name"] != "The classic" for p in app.backend.presets())
    assert app.backend.requests(f'"DELETE /presets/{classic_id} HTTP/1.1" 204')
    # The ticket that is now first did not inherit the deleted one's question.
    expect(app.tickets.nth(0).locator(".p-name")).to_have_text("Soft rain")
    expect(
        app.tickets.nth(0).get_by_role("button", name="Delete Soft rain")
    ).to_be_visible()


def test_a_blank_name_is_stopped_before_any_request(app):
    for blank in ("", "   "):
        save_as_new(app, blank)
        expect(app.save.get_by_role("alert")).to_have_text(
            "Give the preset a name before saving."
        )
        expect(app.name).to_be_focused()
        expect(app.name).to_have_attribute("aria-invalid", "true")
    assert len(app.backend.presets()) == len(DEMOS)
    assert not app.backend.requests('"POST /presets')


def test_a_422_from_the_backend_is_shown_in_words(app):
    # Get past the page's own limits, as someone with the browser's dev tools could:
    # the radar never goes past them, so the request is changed on its way out.
    def too_dense(route):
        body = {**route.request.post_data_json, "density": 9}
        route.continue_(post_data=json.dumps(body))

    app.page.route("**/presets", too_dense)
    save_as_new(app, "Too dense")
    expect(app.save.get_by_role("alert")).to_have_text(
        "Please fix: density: Input should be less than or equal to 6"
    )
    expect(app.name).to_have_value("Too dense")  # the page kept it
    assert len(app.backend.presets()) == len(DEMOS)


def test_user_text_is_shown_as_text(app):
    nasty = "<b>b</b><img src=x onerror=alert(1)>[prize](http://e.co)"
    save_as_new(app, nasty)
    expect(app.notice).to_have_text(f"Added {nasty}.")
    ticket = app.tickets.filter(has_text="[prize]")
    assert ticket.locator("b, img, a").count() == 0
    assert nasty in ticket.locator(".p-name").inner_text()
    assert (
        app.hero.locator(".preset-tag b, .preset-tag img, .preset-tag a").count() == 0
    )
    expect(app.origin).to_have_text(nasty)


def test_delete_shows_only_on_the_ticket_pointed_at_or_reached(app):
    # Each ticket's × stays hidden, keeping its place, until that ticket is
    # pointed at or reached with the keyboard: the list stays calm.
    def delete(name):
        return app.ticket(name).locator(".preset-del")

    app.page.mouse.move(0, 0)
    for name in DEMOS:
        expect(delete(name)).to_have_css("opacity", "0")
    app.ticket("Late study session").hover()
    expect(delete("Late study session")).to_have_css("opacity", "1")
    expect(delete("The classic")).to_have_css("opacity", "0")
    # From the keyboard: Tab from The classic's ticket reaches its ×, then the
    # next ticket, whose × shows in turn.
    app.page.mouse.move(0, 0)
    app.ticket("The classic").locator(".preset-load").focus()
    app.page.keyboard.press("Tab")
    expect(app.save.get_by_role("button", name="Delete The classic")).to_be_focused()
    expect(delete("The classic")).to_have_css("opacity", "1")
    app.page.keyboard.press("Tab")
    expect(delete("The classic")).to_have_css("opacity", "0")
    expect(delete("Soft rain")).to_have_css("opacity", "1")


def test_on_a_touch_screen_every_delete_shows(browser, frontend_server, backend):
    # A finger can't point at a ticket without pressing it, so a phone shows all.
    context = browser.new_context(
        has_touch=True, is_mobile=True, viewport={"width": 390, "height": 844}
    )
    try:
        app = App(signed_in(context.new_page(), backend), backend).open()
        assert app.js("matchMedia('(hover: none)').matches")
        for name in DEMOS:
            expect(app.ticket(name).locator(".preset-del")).to_have_css("opacity", "1")
        assert app.errors == []
    finally:
        context.close()


def test_updating_a_preset_deleted_elsewhere_offers_to_save_it_anew(app):
    app.load("Late study session")
    app.backend.delete(app.backend.preset_id("Late study session"))
    app.set_number("density", 6)
    app.save.get_by_role("button", name="Update").click()
    expect(app.save.get_by_role("alert")).to_have_text(
        "That preset was deleted, maybe in another tab. Save the sound as a new "
        "preset to keep it."
    )
    # The list as it is now: the ticket is gone, and so is Update.
    expect(app.ticket("Late study session")).to_have_count(0)
    expect(app.save.get_by_role("button", name="Update")).to_have_count(0)
    assert app.value("density") == 6  # the sound stays on the table
    app.save.get_by_role("button", name="Save", exact=True).click()
    expect(app.notice).to_have_text("Added Late study session.")


def test_deleting_a_preset_deleted_elsewhere_says_so(app):
    app.backend.delete(app.backend.preset_id("Storm warning"))
    ticket = app.ticket("Storm warning")
    ticket.get_by_role("button", name="Delete Storm warning").click()
    ticket.get_by_role("button", name="Confirm: delete Storm warning").click()
    expect(app.save.get_by_role("alert")).to_have_text(
        "That preset was already deleted, maybe in another tab."
    )
    expect(ticket).to_have_count(0)


def test_the_loaded_ticket_shows_the_keyboard_focus(app):
    shape = app.ticket("The classic").locator(".p-shape")
    resting = shape.evaluate("e => getComputedStyle(e).filter")
    app.ticket("The classic").locator(".preset-load").focus()
    # The outline takes the mood's ink, and is drawn thicker.
    focused = shape.evaluate("e => getComputedStyle(e).filter")
    assert focused != resting
    accent = app.js(
        "getComputedStyle(document.documentElement).getPropertyValue('--accent')"
    )
    assert (
        shape.evaluate("e => getComputedStyle(e).getPropertyValue('--line')") == accent
    )


def test_backend_stopped(app):
    app.load("Late study session")
    app.set_number("density", 6)
    app.backend.stop()
    app.save.get_by_role("button", name="Update").click()
    expect(app.save.locator("#save-error")).to_have_text(
        "No reply from the backend, so the preset may or may not have been saved. "
        "Look for it in the list before you try again."
    )
    # The page tried to reload the list by itself, and says why it can't.
    alert = app.save.locator(".alert")
    expect(alert.locator("span")).to_have_text(
        f"Can't reach the backend at {API}. Start it (uv run fastapi dev in backend/), "
        "then try again."
    )
    app.backend.start()
    alert.get_by_role("button", name="Reload list").click()
    expect(app.tickets).to_have_count(len(DEMOS))  # it recovers, without a page reload
    expect(alert).to_have_count(0)


def test_fast_clicks_store_one_preset(app):
    app.name.fill("Double click")
    app.save.get_by_role("button", name="Save as new").dblclick()
    expect(app.notice).to_have_text("Added Double click.")
    app.name.fill("Triple click")
    app.save.get_by_role("button", name="Save as new").evaluate(
        "b => { b.click(); b.click(); b.click(); }"
    )
    expect(app.notice).to_have_text("Added Triple click.")
    app.page.wait_for_timeout(400)
    names = [p["name"] for p in app.backend.presets()]
    assert names.count("Double click") == 1 and names.count("Triple click") == 1


def test_enter_saves_and_other_alphabets_work(app):
    app.name.fill("Enter key")
    app.name.press("Enter")
    expect(app.notice).to_have_text("Added Enter key.")
    hebrew = "לילה גשום 🌧️"
    save_as_new(app, hebrew)
    expect(app.notice).to_have_text(f"Added {hebrew}.")
    assert any(p["name"] == hebrew for p in app.backend.presets())
    app.name.fill("x" * 61)
    assert len(app.name.input_value()) == 60  # the field cuts a longer name


def test_a_half_typed_name_survives_a_list_reload(app):
    app.name.fill("Half typed")
    app.backend.post({"name": "Added elsewhere", "mode": "dark", "key": "A"})
    app.save.get_by_role("button", name="Reload presets").click()
    expect(app.tickets).to_have_count(len(DEMOS) + 1)
    expect(app.name).to_have_value("Half typed")
    expect(app.origin).to_have_text("The classic, edited")


def test_more_than_100_presets_are_all_listed(app):
    for i in range(100):
        app.backend.post({"name": f"Bulk {i:03}", "mode": "dark", "key": "A"})
    app.page.reload()
    expect(app.tickets).to_have_count(len(DEMOS) + 100)
    last = len(DEMOS) + 101
    save_as_new(app, f"Number {last}")
    expect(app.notice).to_have_text(f"Added Number {last}.")
    # The message and the list arrive together: no waiting is needed here.
    assert app.ticket(f"Number {last}").count() == 1
    assert (
        app.ticket(f"Number {last}").locator(".p-meta").text_content() == "Dreamy · D"
    )
    assert app.tickets.count() == last


def test_page_opened_at_another_origin_is_refused_by_the_browser(new_page, backend):
    page = new_page()
    page.goto(PLAY.replace("localhost", "127.0.0.1"))
    # The backend is running: the page must not tell the user to start it.
    save = page.get_by_role("region", name="Save")
    expect(save.get_by_role("alert").locator("span")).to_have_text(
        "Can't read the backend's replies from this address. "
        "Open this page at http://localhost:5183 instead."
    )
