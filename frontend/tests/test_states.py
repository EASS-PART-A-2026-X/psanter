"""The four states every screen needs (Lecture 5): loading, empty, error, content.

The odd replies are made with page.route(), which stands between the page and the
network: it can hold a request back, answer it with anything, or cut the reply
after the real backend has done the work. The page's api.ts still runs for real.
"""

import json

import pytest
from conftest import API, App
from playwright.sync_api import expect

LIST = "**/presets?offset=0*"


def opened_with(new_page, backend, route=None, handler=None) -> App:
    """The page, with one kind of request answered by `handler` from the start."""
    app = App(new_page(), backend)
    if route:
        app.page.route(route, handler)
    app.page.goto(app_url())
    return app


def app_url() -> str:
    from conftest import URL

    return URL


# --- the list ---


def test_loading_then_content(new_page, backend):
    held = []
    app = opened_with(new_page, backend, LIST, lambda route: held.append(route))
    expect(app.page.get_by_text("Loading presets…")).to_be_visible()
    assert app.items.count() == 0
    held[0].continue_()
    expect(app.items).to_have_count(3)
    expect(app.page.get_by_text("Loading presets…")).to_have_count(0)


def test_empty_list_says_what_to_do_first(app):
    for preset in app.backend.presets():
        app.backend.delete(preset["id"])
    app.page.reload()
    expect(
        app.page.get_by_text("No presets yet. Add your first one below.")
    ).to_be_visible()
    expect(app.page.get_by_role("heading", name="Add a preset")).to_be_visible()
    # With nothing saved, the keyboard plays the add form's starting values.
    expect(
        app.kb.get_by_text("Playing: a new sound (dreamy, C), not saved yet")
    ).to_be_visible()


def test_a_500_on_the_list_is_said_in_words_and_nothing_else_shows(new_page, backend):
    app = opened_with(
        new_page,
        backend,
        LIST,
        lambda route: route.fulfill(status=500, body="Internal Server Error"),
    )
    expect(app.page.get_by_role("alert")).to_have_text(
        "The backend failed (error 500). Check the backend's terminal for the cause, "
        "then reload this page."
    )
    expect(app.page.get_by_role("heading", name="Add a preset")).to_be_hidden()
    expect(app.page.get_by_role("heading", name="Keyboard")).to_have_count(0)
    assert app.errors == []


def test_another_server_at_the_address_is_named(new_page, backend):
    app = opened_with(
        new_page,
        backend,
        LIST,
        lambda route: route.fulfill(status=200, body="<html>a different site</html>"),
    )
    expect(app.page.get_by_role("alert")).to_have_text(
        f"The service at {API} did not answer like the Psanter backend. "
        "Check VITE_BACKEND_URL in frontend/.env."
    )
    assert app.errors == []


def test_json_of_the_wrong_shape_is_named_too(new_page, backend):
    app = opened_with(
        new_page,
        backend,
        LIST,
        lambda route: route.fulfill(status=200, json={"presets": "not a list"}),
    )
    expect(app.page.get_by_role("alert")).to_contain_text(
        "did not answer like the Psanter backend"
    )
    assert app.errors == []


@pytest.mark.parametrize("status", [502, 503, 504])
def test_an_error_page_from_a_server_in_between_says_the_backend_is_not_answering(
    new_page, backend, status
):
    # The backend always answers in JSON; an HTML error page comes from a proxy.
    app = opened_with(
        new_page,
        backend,
        LIST,
        lambda route: route.fulfill(
            status=status, body="<html>Bad Gateway</html>", content_type="text/html"
        ),
    )
    expect(app.page.get_by_role("alert")).to_have_text(
        f"The backend is not answering (error {status}). Start it (uv run fastapi dev "
        "in backend/) and reload this page."
    )


def test_a_backend_that_hangs_shows_loading_then_too_slow(new_page, backend):
    app = opened_with(new_page, backend, LIST, lambda route: None)  # never answered
    expect(app.page.get_by_text("Loading presets…")).to_be_visible()
    expect(app.page.get_by_role("alert")).to_have_text(
        "The backend took too long to answer. Reload this page to try again.",
        timeout=15_000,  # the page gives up after 10 seconds
    )


def test_error_then_reload_recovers(new_page, backend):
    app = opened_with(new_page, backend, LIST, lambda route: route.abort())
    expect(app.page.get_by_role("alert")).to_contain_text("Can't reach the backend")
    app.page.unroute(LIST)
    app.page.reload()
    expect(app.items).to_have_count(3)
    expect(app.page.get_by_role("alert")).to_have_count(0)


# --- writes ---


def test_saving_is_shown_while_the_write_is_on_its_way(app):
    held = []
    late_id = app.backend.preset_id("Late study session")
    app.page.route(f"**/presets/{late_id}", lambda route: held.append(route))
    row = app.row("Late study session")
    row.get_by_role("button", name="Save changes").click()
    expect(row.get_by_role("button", name="Saving…")).to_be_disabled()
    expect(row.get_by_role("button", name="Delete")).to_be_disabled()
    held[0].continue_()
    expect(app.notice).to_have_text("Saved Late study session.")
    row = app.row("Late study session")
    expect(row.get_by_role("button", name="Save changes")).to_be_enabled()


def test_deleting_is_shown_while_the_delete_is_on_its_way(app):
    held = []
    storm_id = app.backend.preset_id("Storm warning")
    app.page.route(f"**/presets/{storm_id}", lambda route: held.append(route))
    row = app.row("Storm warning")
    row.get_by_role("button", name="Delete").click()
    expect(row.get_by_role("button", name="Deleting…")).to_be_disabled()
    held[0].continue_()
    expect(app.notice).to_have_text("Deleted Storm warning.")


def test_a_lost_reply_after_a_write_says_it_may_have_been_saved(app):
    def save_then_lose_the_reply(route):
        if route.request.method != "POST":
            return route.continue_()
        route.fetch()  # the real backend gets it and stores the preset
        route.abort()  # but the reply never reaches the page

    app.page.route("**/presets", save_then_lose_the_reply)
    app.field(app.add, "Name").fill("Lost reply")
    app.add.get_by_role("button", name="Add preset").click()
    expect(app.add.get_by_role("alert")).to_have_text(
        "No reply from the backend, so the preset may or may not have been saved. "
        "Check that the backend is running, then reload this page before you try again."
    )
    assert app.field(app.add, "Name").input_value() == "Lost reply"  # the draft stays
    assert app.notice.inner_text() == ""  # no success claimed
    # It was saved: reloading, as the message says, shows it once.
    app.page.unroute("**/presets")
    app.page.reload()
    expect(app.items.filter(has_text="Lost reply")).to_have_count(1)


def test_a_500_on_a_write_is_said_in_words(app):
    app.page.route(
        "**/presets",
        lambda route: (
            route.fulfill(status=500, body="boom")
            if route.request.method == "POST"
            else route.continue_()
        ),
    )
    app.field(app.add, "Name").fill("Will fail")
    app.add.get_by_role("button", name="Add preset").click()
    expect(app.add.get_by_role("alert")).to_contain_text(
        "The backend failed (error 500)"
    )
    assert app.field(app.add, "Name").input_value() == "Will fail"


# --- the keyboard's chords ---


def test_a_failed_chord_map_is_said_in_words(new_page, backend):
    app = opened_with(
        new_page,
        backend,
        "**/chord-map*",
        lambda route: route.fulfill(status=500, body="boom"),
    )
    expect(app.kb.get_by_role("alert")).to_contain_text(
        "The backend failed (error 500)"
    )
    expect(app.items).to_have_count(3)  # the presets still work
    assert app.errors == []


def test_a_chord_map_of_the_wrong_shape_is_refused(new_page, backend):
    def short_map(route):
        body = route.fetch().json()
        body["chords"] = body["chords"][:10]  # only 10 of the 61 keys
        route.fulfill(
            status=200, body=json.dumps(body), content_type="application/json"
        )

    app = opened_with(new_page, backend, "**/chord-map*", short_map)
    expect(app.kb.get_by_role("alert")).to_contain_text(
        "did not answer like the Psanter backend"
    )
    assert app.errors == []


# --- edge cases found by QA ---


def test_a_404_on_the_list_is_not_called_a_missing_preset(new_page, backend):
    app = opened_with(
        new_page,
        backend,
        LIST,
        lambda route: route.fulfill(status=404, json={"detail": "Not Found"}),
    )
    expect(app.page.get_by_role("alert")).to_have_text(
        f"The service at {API} did not answer like the Psanter backend. "
        "Check VITE_BACKEND_URL in frontend/.env."
    )


def test_a_lost_reply_after_a_delete_says_deleted_not_saved(app):
    def delete_then_lose_the_reply(route):
        if route.request.method != "DELETE":
            return route.continue_()
        route.fetch()
        route.abort()

    storm_id = app.backend.preset_id("Storm warning")
    app.page.route(f"**/presets/{storm_id}", delete_then_lose_the_reply)
    row = app.row("Storm warning")
    row.get_by_role("button", name="Delete").click()
    expect(row.get_by_role("alert")).to_have_text(
        "No reply from the backend, so the preset may or may not have been deleted. "
        "Check that the backend is running, then reload this page before you try again."
    )
    assert all(p["id"] != storm_id for p in app.backend.presets())  # it was deleted
    app.page.unroute(f"**/presets/{storm_id}")
    app.page.reload()
    expect(app.items).to_have_count(2)


def test_a_save_that_hangs_ends_in_a_sentence_and_free_buttons(app):
    late_id = app.backend.preset_id("Late study session")
    app.page.route(f"**/presets/{late_id}", lambda route: None)  # never answered
    row = app.row("Late study session")
    row.get_by_role("button", name="Save changes").click()
    expect(row.get_by_role("button", name="Saving…")).to_be_disabled()
    expect(row.get_by_role("alert")).to_contain_text(
        "may or may not have been saved", timeout=15_000
    )
    expect(row.get_by_role("button", name="Save changes")).to_be_enabled()


def test_a_write_that_worked_followed_by_a_failed_refresh(app):
    app.field(app.add, "Name").fill("Refresh fails")
    app.page.route(LIST, lambda route: route.fulfill(status=500, body="x"))
    app.add.get_by_role("button", name="Add preset").click()
    # Both are true and both are said: the preset was added, the list is not fresh.
    expect(app.notice).to_have_text("Added Refresh fails.")
    expect(app.page.get_by_role("alert")).to_contain_text(
        "The backend failed (error 500)"
    )
    assert any(p["name"] == "Refresh fails" for p in app.backend.presets())
    assert app.errors == []


def test_the_chord_map_recovers_after_a_failure(new_page, backend):
    calls = []

    def fail_the_first(route):
        calls.append(1)
        if len(calls) == 1:
            route.fulfill(status=500, body="x")
        else:
            route.continue_()

    app = opened_with(new_page, backend, "**/chord-map*", fail_the_first)
    expect(app.kb.get_by_role("alert")).to_be_visible()
    app.fill(app.row("Soft rain"), "Density", 4)
    expect(app.keys).to_be_visible()
    expect(app.kb.get_by_role("alert")).to_have_count(0)


def test_a_crash_in_the_page_shows_a_sentence_not_a_blank_page(new_page, backend):
    page = new_page()
    # Make a function the page calls while drawing throw, as a bug would.
    page.add_init_script(
        """
        const trim = String.prototype.trim;
        String.prototype.trim = function () {
          if (window.__crash) throw new Error("a bug");
          return trim.call(this);
        };
        """
    )
    app = App(page, backend).open()
    page.evaluate("window.__crash = true")
    app.field(app.add, "Name").fill("x")
    app.add.get_by_role("button", name="Play on the keyboard").click()
    expect(page.get_by_role("alert")).to_have_text(
        "Something went wrong in the page. Reload it to start again. "
        "Your saved presets are safe in the backend."
    )
    page.evaluate("window.__crash = false")
    page.reload()
    expect(app.items).to_have_count(3)  # and a reload brings it back


def test_empty_list_then_the_first_preset(app):
    for preset in app.backend.presets():
        app.backend.delete(preset["id"])
    app.page.reload()
    expect(
        app.page.get_by_text("No presets yet. Add your first one below.")
    ).to_be_visible()
    app.field(app.add, "Name").fill("First one")
    app.add.get_by_role("button", name="Add preset").click()
    expect(app.notice).to_have_text("Added First one.")
    expect(app.items).to_have_count(1)
    expect(app.page.get_by_text("No presets yet")).to_have_count(0)
    expect(
        app.kb.get_by_text("Playing: First one (dreamy, C)", exact=True)
    ).to_be_visible()
