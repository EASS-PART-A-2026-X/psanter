"""The four states every screen needs (Lecture 5): loading, empty, error, content.

The odd replies are made with page.route(), which stands between the page and the
network: it can hold a request back, answer it with anything, or cut the reply
after the real backend has done the work. The page's api.ts still runs for real.
"""

import json
import re

import pytest
from conftest import API, DEMOS, PLAY, URL, App, signed_in
from playwright.sync_api import expect

LIST = "**/presets?offset=0*"
LIT = re.compile(r"\blit\b")
# The page under a name other than localhost, as a player sees the live site.
LIVE = "http://psanter.test"


def opened_with(page, backend, route=None, handler=None) -> App:
    """The page, with one kind of request answered by `handler` from the start."""
    app = App(page, backend)
    if route:
        app.page.route(route, handler)
    app.page.goto(PLAY)
    return app


def save_as_new(app, name: str) -> None:
    app.name.fill(name)
    app.save.get_by_role("button", name="Save", exact=True).or_(
        app.save.get_by_role("button", name="Save as new")
    ).click()


def changed_late_study_session(app):
    """Load a preset and change it, so its Update button shows."""
    app.load("Late study session")
    app.pedal().click()
    update = app.save.get_by_role("button", name="Update")
    expect(update).to_be_visible()
    return update


# --- the list ---


def test_loading_then_content(new_page, backend):
    held = []
    app = opened_with(new_page(), backend, LIST, lambda route: held.append(route))
    expect(app.save.get_by_text("Loading presets…")).to_be_visible()
    expect(app.kb.get_by_text("Loading the chords…")).to_be_visible()
    assert app.tickets.count() == 0
    held[0].continue_()
    expect(app.tickets).to_have_count(len(DEMOS))
    expect(app.keys).to_be_visible()
    expect(app.page.get_by_text("Loading presets…")).to_have_count(0)


def test_empty_list_says_what_to_do_first(app):
    for preset in app.backend.presets():
        app.backend.delete(preset["id"])
    app.page.reload()
    expect(
        app.save.get_by_text(
            "No presets yet. Shape a sound, give it a name, and press Save."
        )
    ).to_be_visible()
    expect(app.name).to_be_visible()
    # With nothing saved, the table holds dreamy's starting sound in C,
    # with the pedal up, unlike dreamy's.
    expect(app.origin).to_have_text("Not saved")
    expect(app.mood_button()).to_have_accessible_name("Mood: Dreamy")
    assert app.chosen_key() == "C"
    expect(app.pedal()).to_have_attribute("aria-pressed", "false")
    expect(app.keys).to_be_visible()


def test_a_500_on_the_list_is_said_in_words_and_nothing_else_shows(new_page, backend):
    app = opened_with(
        new_page(),
        backend,
        LIST,
        lambda route: route.fulfill(status=500, body="Internal Server Error"),
    )
    expect(app.save.get_by_role("alert").locator("span")).to_have_text(
        "The backend failed (error 500). Check the backend's terminal for the cause, "
        "then try again."
    )
    expect(app.tickets).to_have_count(0)
    expect(app.keys).to_have_count(0)  # no chords to play without the backend
    expect(app.page.get_by_text("Loading")).to_have_count(0)  # not still waiting
    assert app.errors == []


def test_another_server_at_the_address_is_named(new_page, backend):
    app = opened_with(
        new_page(),
        backend,
        LIST,
        lambda route: route.fulfill(status=200, body="<html>a different site</html>"),
    )
    expect(app.save.get_by_role("alert").locator("span")).to_have_text(
        f"The service at {API} did not answer like the Psanter backend. "
        "Check VITE_BACKEND_URL in frontend/.env."
    )
    assert app.errors == []


def test_json_of_the_wrong_shape_is_named_too(new_page, backend):
    app = opened_with(
        new_page(),
        backend,
        LIST,
        lambda route: route.fulfill(status=200, json={"presets": "not a list"}),
    )
    expect(app.save.get_by_role("alert")).to_contain_text(
        "did not answer like the Psanter backend"
    )
    assert app.errors == []


@pytest.mark.parametrize("status", [502, 503, 504])
def test_an_error_page_from_a_server_in_between_says_the_backend_is_not_answering(
    new_page, backend, status
):
    # The backend always answers in JSON; an HTML error page comes from a proxy.
    app = opened_with(
        new_page(),
        backend,
        LIST,
        lambda route: route.fulfill(
            status=status, body="<html>Bad Gateway</html>", content_type="text/html"
        ),
    )
    expect(app.save.get_by_role("alert").locator("span")).to_have_text(
        f"The backend is not answering (error {status}). Start it (uv run fastapi dev "
        "in backend/), then try again."
    )


def test_a_backend_that_hangs_shows_loading_then_too_slow(new_page, backend):
    app = opened_with(new_page(), backend, LIST, lambda route: None)  # never answered
    expect(app.save.get_by_text("Loading presets…")).to_be_visible()
    expect(app.save.get_by_role("alert").locator("span")).to_have_text(
        "The backend took too long to answer. Try again.",
        timeout=15_000,  # the page gives up after 10 seconds
    )


def test_reload_list_recovers_without_reloading_the_page(new_page, backend):
    app = opened_with(new_page(), backend, LIST, lambda route: route.abort())
    alert = app.save.get_by_role("alert")
    expect(alert).to_contain_text("Can't reach the backend")
    app.page.unroute(LIST)
    alert.get_by_role("button", name="Reload list").click()
    expect(app.tickets).to_have_count(len(DEMOS))
    expect(alert).to_have_count(0)
    expect(app.keys).to_be_visible()  # and the chords come with the list


def test_the_play_panel_says_why_and_tries_again_when_the_list_fails(new_page, backend):
    app = opened_with(new_page(), backend, LIST, lambda route: route.abort())
    alert = app.kb.get_by_role("alert")
    expect(alert).to_contain_text("Can't reach the backend")
    expect(app.kb).not_to_have_class(LIT)  # nothing to play: not the next step yet
    app.page.unroute(LIST)
    alert.get_by_role("button", name="Try again").click()
    expect(app.keys).to_be_visible()
    expect(alert).to_have_count(0)
    expect(app.tickets).to_have_count(len(DEMOS))
    expect(app.origin).to_have_text("The classic")  # the first, as on a good start
    expect(app.kb).to_have_class(LIT)


def as_the_live_site(page):
    """Serve the page at LIVE: the frontend's server answers for it."""
    page.route(
        f"{LIVE}/**",
        lambda route: route.fulfill(
            response=route.fetch(url=URL + route.request.url.removeprefix(LIVE))
        ),
    )
    return page


# The live site's backend lets the page read its replies.
FROM_LIVE = {
    "Access-Control-Allow-Origin": LIVE,
    "Access-Control-Allow-Credentials": "true",
}


@pytest.mark.parametrize(
    ("reply", "said"),
    [
        (
            lambda route: route.abort(),
            "Can't reach Psanter's server. Check your connection, then try again.",
        ),
        (
            lambda route: route.fulfill(status=500, body="boom", headers=FROM_LIVE),
            "Psanter's server ran into a problem (error 500). Try again in a minute.",
        ),
    ],
    ids=["unreachable", "500"],
)
def test_a_player_on_the_live_site_is_not_told_how_to_run_the_servers(
    new_page, backend, reply, said
):
    page = as_the_live_site(new_page())
    page.route(LIST, reply)
    page.goto(f"{LIVE}/play/")
    save = page.get_by_role("region", name="Save")
    expect(save.get_by_role("alert").locator("span")).to_have_text(said)


# --- writes ---


def test_saving_is_shown_while_the_write_is_on_its_way(app):
    held = []
    late_id = app.backend.preset_id("Late study session")
    update = changed_late_study_session(app)
    app.page.route(f"**/presets/{late_id}", lambda route: held.append(route))
    update.click()
    expect(app.save.get_by_role("button", name="Saving…")).to_be_disabled()
    expect(app.save.get_by_role("button", name="Save as new")).to_be_disabled()
    expect(app.save.get_by_role("button", name="Delete The classic")).to_be_disabled()
    held[0].continue_()
    expect(app.notice).to_have_text("Saved changes to Late study session.")
    # Saved as it is now: nothing left to update, and Save as new is free again.
    expect(app.save.get_by_role("button", name="Update")).to_have_count(0)
    expect(app.save.get_by_role("button", name="Save as new")).to_be_enabled()


def test_deleting_is_shown_while_the_delete_is_on_its_way(app):
    held = []
    storm_id = app.backend.preset_id("Storm warning")
    app.page.route(f"**/presets/{storm_id}", lambda route: held.append(route))
    app.save.get_by_role("button", name="Delete Storm warning").click()
    app.save.get_by_role("button", name="Confirm: delete Storm warning").click()
    delete = app.ticket("Storm warning").locator(".preset-del")
    expect(delete).to_have_text("…")
    expect(delete).to_be_disabled()
    expect(app.save.get_by_role("button", name="Save as new")).to_be_disabled()
    held[0].continue_()
    expect(app.notice).to_have_text("Deleted Storm warning.")
    expect(app.tickets).to_have_count(len(DEMOS) - 1)


def test_a_lost_reply_after_a_write_says_it_may_have_been_saved(app):
    def save_then_lose_the_reply(route):
        if route.request.method != "POST":
            return route.continue_()
        route.fetch()  # the real backend gets it and stores the preset
        route.abort()  # but the reply never reaches the page

    app.page.route("**/presets", save_then_lose_the_reply)
    save_as_new(app, "Lost reply")
    expect(app.save.get_by_role("alert")).to_have_text(
        "No reply from the backend, so the preset may or may not have been saved. "
        "Look for it in the list before you try again."
    )
    expect(app.name).to_have_value("Lost reply")  # the draft stays
    assert app.notice.inner_text() == ""  # no success claimed
    # It was saved: the page reloads the list by itself, and the list shows it once.
    expect(app.ticket("Lost reply")).to_have_count(1)


def test_a_500_on_a_write_is_said_in_words(app):
    app.page.route(
        "**/presets",
        lambda route: (
            route.fulfill(status=500, body="boom")
            if route.request.method == "POST"
            else route.continue_()
        ),
    )
    save_as_new(app, "Will fail")
    expect(app.save.get_by_role("alert")).to_contain_text(
        "The backend failed (error 500)"
    )
    expect(app.name).to_have_value("Will fail")
    expect(app.tickets).to_have_count(len(DEMOS))


# --- the keyboard's chords ---


def test_a_failed_chord_map_is_said_in_words(new_page, backend):
    app = opened_with(
        new_page(),
        backend,
        "**/chord-map*",
        lambda route: route.fulfill(status=500, body="boom"),
    )
    expect(app.kb.get_by_role("alert")).to_contain_text(
        "The backend failed (error 500)"
    )
    expect(app.tickets).to_have_count(len(DEMOS))  # the presets still work
    assert app.errors == []


def test_a_chord_map_of_the_wrong_shape_is_refused(new_page, backend):
    def short_map(route):
        body = route.fetch().json()
        body["chords"] = body["chords"][:10]  # only 10 of the 61 keys
        route.fulfill(
            status=200, body=json.dumps(body), content_type="application/json"
        )

    app = opened_with(new_page(), backend, "**/chord-map*", short_map)
    expect(app.kb.get_by_role("alert")).to_contain_text(
        "did not answer like the Psanter backend"
    )
    assert app.errors == []


def test_a_chord_map_without_note_names_is_refused(new_page, backend):
    # From a backend older than the page: it can't name the notes, so it is refused
    # in words rather than breaking the page.
    def no_names(route):
        body = route.fetch().json()
        del body["note_names"]
        route.fulfill(
            status=200, body=json.dumps(body), content_type="application/json"
        )

    app = opened_with(new_page(), backend, "**/chord-map*", no_names)
    expect(app.kb.get_by_role("alert")).to_contain_text(
        "did not answer like the Psanter backend"
    )
    assert app.errors == []


def test_the_chord_map_recovers_after_a_failure(new_page, backend):
    calls = []

    def fail_the_first(route):
        calls.append(1)
        if len(calls) == 1:
            route.fulfill(status=500, body="x")
        else:
            route.continue_()

    app = opened_with(new_page(), backend, "**/chord-map*", fail_the_first)
    expect(app.kb.get_by_role("alert")).to_be_visible()
    app.set_number("density", 5)  # The classic has 4: a new map is asked for
    expect(app.keys).to_be_visible()
    expect(app.kb.get_by_role("alert")).to_have_count(0)


def test_a_chord_map_that_failed_first_can_be_asked_for_again(new_page, backend):
    calls = []

    def fail_the_first(route):
        calls.append(1)
        if len(calls) == 1:
            route.fulfill(status=500, body="x")
        else:
            route.continue_()

    app = opened_with(new_page(), backend, "**/chord-map*", fail_the_first)
    alert = app.kb.get_by_role("alert")
    expect(alert).to_contain_text("The backend failed (error 500)")
    alert.get_by_role("button", name="Try again").click()
    expect(app.keys).to_be_visible()
    expect(alert).to_have_count(0)


def test_chords_that_fail_later_can_be_asked_for_again(app):
    app.page.route("**/chord-map*", lambda route: route.fulfill(status=500, body="x"))
    app.set_number("density", 2)  # new chords are asked for, and fail
    alert = app.kb.get_by_role("alert")
    expect(alert).to_contain_text("The backend failed (error 500)")
    expect(app.keys).to_be_hidden()
    # Nor is the player told to press keys that are hidden.
    expect(app.kb.locator(".readout")).to_be_hidden()
    retry = alert.get_by_role("button")
    retry.click()
    expect(retry).to_have_text("Try again")  # it failed again, and can be pressed again
    expect(alert).to_contain_text("The backend failed (error 500)")
    app.page.unroute("**/chord-map*")
    retry.click()
    expect(app.keys).to_be_visible()
    expect(alert).to_have_count(0)


# --- edge cases found by QA ---


def test_a_404_on_the_list_is_not_called_a_missing_preset(new_page, backend):
    app = opened_with(
        new_page(),
        backend,
        LIST,
        lambda route: route.fulfill(status=404, json={"detail": "Not Found"}),
    )
    expect(app.save.get_by_role("alert").locator("span")).to_have_text(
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
    app.save.get_by_role("button", name="Delete Storm warning").click()
    app.save.get_by_role("button", name="Confirm: delete Storm warning").click()
    expect(app.save.get_by_role("alert")).to_have_text(
        "No reply from the backend, so the preset may or may not have been deleted. "
        "Look for it in the list before you try again."
    )
    assert all(p["id"] != storm_id for p in app.backend.presets())  # it was deleted
    # The page reloads the list by itself: the ticket is gone.
    expect(app.tickets).to_have_count(len(DEMOS) - 1)


def test_a_save_that_hangs_ends_in_a_sentence_and_free_buttons(app):
    late_id = app.backend.preset_id("Late study session")
    update = changed_late_study_session(app)
    app.page.route(f"**/presets/{late_id}", lambda route: None)  # never answered
    update.click()
    expect(app.save.get_by_role("button", name="Saving…")).to_be_disabled()
    expect(app.save.get_by_role("alert")).to_contain_text(
        "may or may not have been saved", timeout=15_000
    )
    expect(app.save.get_by_role("button", name="Update")).to_be_enabled()


def test_a_write_that_worked_followed_by_a_failed_refresh(app):
    app.page.route(LIST, lambda route: route.fulfill(status=500, body="x"))
    save_as_new(app, "Refresh fails")
    # Both are true and both are said: the preset was added, the list is not fresh.
    expect(app.notice).to_have_text("Added Refresh fails.")
    expect(app.save.get_by_role("alert").locator("span")).to_contain_text(
        "The backend failed (error 500)"
    )
    # The list on screen is the old one, but the sound is saved: never "not saved".
    expect(app.origin).to_have_text("Refresh fails")
    assert any(p["name"] == "Refresh fails" for p in app.backend.presets())
    app.page.unroute(LIST)
    app.save.get_by_role("button", name="Reload list").click()
    expect(app.tickets).to_have_count(len(DEMOS) + 1)
    expect(app.ticket("Refresh fails").locator(".preset-load")).to_have_attribute(
        "aria-current", "true"
    )
    assert app.errors == []


def test_a_crash_in_the_page_shows_a_sentence_not_a_blank_page(new_page, backend):
    page = signed_in(new_page(), backend)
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
    app.name.fill("x")  # the page draws the name again, and trim() throws
    expect(page.get_by_role("alert")).to_have_text(
        "Something went wrong in the page. Reload it to start again. "
        "Your saved presets are safe in the backend."
    )
    page.evaluate("window.__crash = false")
    page.reload()
    expect(app.tickets).to_have_count(len(DEMOS))  # and a reload brings it back


def test_empty_list_then_the_first_preset(app):
    for preset in app.backend.presets():
        app.backend.delete(preset["id"])
    app.page.reload()
    expect(app.save.get_by_text("No presets yet.")).to_be_visible()
    save_as_new(app, "First one")
    expect(app.notice).to_have_text("Added First one.")
    expect(app.tickets).to_have_count(1)
    expect(app.page.get_by_text("No presets yet")).to_have_count(0)
    expect(app.origin).to_have_text("First one")
    expect(app.ticket("First one").locator(".preset-load")).to_have_attribute(
        "aria-current", "true"
    )
