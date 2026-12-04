"""The preset screens: list, add, edit, delete, and what goes wrong."""

from conftest import API, URL
from playwright.sync_api import expect


def add_preset(app, name, **fields):
    app.field(app.add, "Name").fill(name)
    for label, value in fields.items():
        app.field(app.add, label).select_option(value)
    app.add.get_by_role("button", name="Add preset").click()


def test_list_shows_the_demo_presets(app):
    assert app.items.locator("summary").all_inner_texts() == [
        "Soft rain (dreamy, D)",
        "Late study session (lofi, F)",
        "Storm warning (tense, C#)",
    ]


def test_add_shows_a_message_and_the_preset_at_once(app):
    add_preset(app, "Sunday morning", Mode="hopeful", Key="G")
    expect(app.notice).to_have_text("Added Sunday morning.")
    expect(app.items).to_have_count(4)
    assert app.field(app.add, "Name").input_value() == ""  # a fresh form
    app.page.reload()
    expect(app.items).to_have_count(4)
    assert (
        "Sunday morning (hopeful, G)" in app.items.locator("summary").all_inner_texts()
    )
    assert app.backend.requests('"POST /presets HTTP/1.1" 201')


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
}


def test_add_sends_exactly_the_form_values_as_json(app):
    sent = []

    def record(route):
        sent.append(route.request)
        route.continue_()

    app.page.route("**/presets", record)
    app.field(app.add, "Name").fill("Exact JSON")
    app.field(app.add, "Mode").select_option("jazzy")
    app.field(app.add, "Key").select_option("Bb")
    for label, value in [
        ("Density", 5),
        ("Spread", 3),
        ("Velocity", 100),
        ("Tone", 70),
        ("Space", 25),
        ("Strum (ms)", 30),
        ("Attack (ms)", 120),
        ("Ring (s)", 6.5),
    ]:
        app.fill(app.add, label, value)
    app.field(app.add, "Sustain pedal").check()
    app.add.get_by_role("button", name="Add preset").click()
    expect(app.notice).to_have_text("Added Exact JSON.")

    posts = [request for request in sent if request.method == "POST"]
    assert len(posts) == 1
    assert posts[0].headers["content-type"] == "application/json"
    assert posts[0].post_data_json == EXACT  # these keys, these values, nothing else
    stored = next(p for p in app.backend.presets() if p["name"] == "Exact JSON")
    assert stored == {**EXACT, "id": stored["id"]}


def test_edit_survives_a_reload(app):
    late_id = app.backend.preset_id("Late study session")
    row = app.row("Late study session")
    app.field(row, "Name").fill("  Late night  ")
    app.fill(row, "Density", 6)
    app.field(row, "Sustain pedal").check()
    row.get_by_role("button", name="Save changes").click()
    expect(app.notice).to_have_text("Saved Late night.")
    row = app.items.filter(has_text="Late night")
    assert app.field(row, "Name").input_value() == "Late night"  # trimmed, as stored
    app.page.reload()
    stored = next(p for p in app.backend.presets() if p["name"] == "Late night")
    assert (stored["density"], stored["sustain_pedal"], stored["mode"]) == (
        6,
        True,
        "lofi",
    )
    assert app.backend.requests(f'"PATCH /presets/{late_id} HTTP/1.1" 200')


def test_delete_removes_it_from_the_backend_and_keys_follow_ids(app):
    soft_rain_id = app.backend.preset_id("Soft rain")
    first = app.row("Soft rain")
    second_name = app.items.nth(1).locator("summary").inner_text()
    first.get_by_role("button", name="Delete").click()
    expect(app.notice).to_have_text("Deleted Soft rain.")
    expect(app.items).to_have_count(2)
    assert all(p["name"] != "Soft rain" for p in app.backend.presets())
    assert app.backend.requests(f'"DELETE /presets/{soft_rain_id} HTTP/1.1" 204')
    # The preset that is now first did not inherit the deleted one's open form.
    now_first = app.items.nth(0)
    assert now_first.locator("details").get_attribute("open") is None
    assert now_first.locator("summary").inner_text() == second_name


def test_a_name_of_only_spaces_is_stopped_before_any_request(app):
    app.field(app.add, "Name").fill("   ")
    app.add.get_by_role("button", name="Add preset").click()
    expect(app.add.get_by_role("alert")).to_have_text(
        "Give the preset a name before saving."
    )
    assert len(app.backend.presets()) == 3
    assert not app.backend.requests('"POST /presets')


def test_the_browser_blocks_an_empty_name(app):
    app.add.get_by_role("button", name="Add preset").click()
    assert app.field(app.add, "Name").evaluate("e => e.validity.valueMissing")
    assert not app.backend.requests('"POST /presets')


def test_a_422_from_the_backend_is_shown_in_words(app):
    # Get past both frontend checks, as someone with the browser's dev tools could.
    app.field(app.add, "Name").fill("Too dense")
    app.field(app.add, "Density").evaluate(
        "e => { e.removeAttribute('max'); e.value = '9'; }"
    )
    app.add.get_by_role("button", name="Add preset").click()
    expect(app.add.get_by_role("alert")).to_have_text(
        "Please fix: density: Input should be less than or equal to 6"
    )
    assert app.field(app.add, "Name").input_value() == "Too dense"  # the form kept it
    assert len(app.backend.presets()) == 3


def test_user_text_is_shown_as_text(app):
    nasty = "<b>b</b><img src=x onerror=alert(1)>[prize](http://e.co)"
    add_preset(app, nasty)
    expect(app.notice).to_have_text(f"Added {nasty}.")
    row = app.items.filter(has_text="[prize]")
    assert row.locator("summary b, summary img, summary a").count() == 0
    assert nasty in row.locator("summary").inner_text()


def test_a_preset_deleted_elsewhere_gives_a_sentence(app):
    app.backend.delete(app.backend.preset_id("Late study session"))
    row = app.row("Late study session")
    row.get_by_role("button", name="Save changes").click()
    expect(row.get_by_role("alert")).to_have_text(
        "That preset no longer exists. Reload this page to see the current list."
    )
    row.get_by_role("button", name="Delete").click()
    expect(row.get_by_role("alert")).to_contain_text("no longer exists")


def test_backend_stopped(app):
    row = app.row("Late study session")
    app.backend.stop()
    row.get_by_role("button", name="Save changes").click()
    expect(row.get_by_role("alert")).to_have_text(
        "No reply from the backend, so the preset may or may not have been saved. "
        "Check that the backend is running, then reload this page before you try again."
    )
    app.page.reload()
    expect(app.page.get_by_role("alert")).to_have_text(
        f"Can't reach the backend at {API}. Start it (uv run fastapi dev in backend/) "
        "and reload this page."
    )
    assert app.items.count() == 0
    assert app.page.get_by_text("Loading presets").count() == 0
    app.backend.start()
    app.page.reload()
    expect(app.items).to_have_count(3)  # it recovers


def test_fast_clicks_store_one_preset(app):
    app.field(app.add, "Name").fill("Double click")
    app.add.get_by_role("button", name="Add preset").dblclick()
    expect(app.notice).to_have_text("Added Double click.")
    app.field(app.add, "Name").fill("Triple click")
    app.add.get_by_role("button", name="Add preset").evaluate(
        "b => { b.click(); b.click(); b.click(); }"
    )
    expect(app.notice).to_have_text("Added Triple click.")
    app.page.wait_for_timeout(400)
    names = [p["name"] for p in app.backend.presets()]
    assert names.count("Double click") == 1 and names.count("Triple click") == 1


def test_enter_submits_and_other_alphabets_work(app):
    name = app.field(app.add, "Name")
    name.fill("Enter key")
    name.press("Enter")
    expect(app.notice).to_have_text("Added Enter key.")
    hebrew = "לילה גשום 🌧️"
    add_preset(app, hebrew)
    expect(app.notice).to_have_text(f"Added {hebrew}.")
    assert any(p["name"] == hebrew for p in app.backend.presets())
    name.fill("x" * 61)
    assert len(name.input_value()) == 60  # the input cuts a longer name


def test_typing_in_one_preset_survives_saving_another(app):
    one, other = app.row("Soft rain"), app.row("Late study session")
    app.field(one, "Name").fill("Half typed")
    app.fill(other, "Density", 2)
    other.get_by_role("button", name="Save changes").click()
    expect(app.notice).to_have_text("Saved Late study session.")
    assert app.field(one, "Name").input_value() == "Half typed"


def test_more_than_100_presets_are_all_listed(app):
    for i in range(100):
        app.backend.post({"name": f"Bulk {i:03}", "mode": "dark", "key": "A"})
    app.page.reload()
    expect(app.items).to_have_count(103)
    add_preset(app, "Number 104")
    expect(app.notice).to_have_text("Added Number 104.")
    # The message and the list arrive together: no waiting is needed here.
    assert app.items.filter(has_text="Number 104 (dreamy, C)").count() == 1
    assert app.items.count() == 104


def test_page_opened_at_another_origin_is_refused_by_the_browser(new_page, backend):
    page = new_page()
    page.goto(URL.replace("localhost", "127.0.0.1"))
    # The backend is running: the page must not tell the user to start it.
    expect(page.get_by_role("alert")).to_have_text(
        "Can't read the backend's replies from this address. "
        "Open this page at http://localhost:5183 instead."
    )
