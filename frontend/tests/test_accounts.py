"""Accounts in the page: a guest plays the demo presets; an account keeps its own.
The backend's own tests cover who may touch which preset; these cover what a
person sees and can do."""

import urllib.error

import pytest
from conftest import ACCOUNT_BUTTON, COOKIE, DEMOS, App, open_account
from playwright.sync_api import expect

NEWBIE = ("newbie", "newbie-password")


def account(app: App):
    """The account panel, opened from the header when it is closed."""
    return open_account(app.page)


def fill_account(app: App, username: str, password: str) -> None:
    bar = account(app)
    bar.get_by_label("Username").fill(username)
    bar.get_by_label("Password").fill(password)


def can_sign_in(backend, username: str, password: str) -> bool:
    try:
        backend.call(
            "POST", "/auth/login", {"username": username, "password": password}
        )
    except urllib.error.HTTPError as refused:
        refused.close()
        return False
    return True


def test_a_guest_plays_the_demos_but_cannot_save_or_ask(new_page, backend):
    app = App(new_page(), backend).open()
    expect(app.tickets).to_have_count(len(DEMOS))
    # A visitor's first sound: The classic, with the pedal up.
    expect(app.origin).to_have_text("The classic")
    expect(app.pedal()).to_have_attribute("aria-pressed", "false")
    expect(
        app.save.get_by_text("These are the demo presets. Sign in to keep your own.")
    ).to_be_visible()
    expect(app.name).to_have_count(0)
    expect(app.save.get_by_role("button", name="Save", exact=True)).to_have_count(0)
    expect(app.save.get_by_role("button", name="Delete The classic")).to_have_count(0)
    # A guest still loads and shapes the demos: they are only not kept.
    app.load("Storm warning")
    expect(app.origin).to_have_text("Storm warning")
    app.pedal().click()
    expect(app.pedal()).to_have_attribute("aria-pressed", "true")
    # Playing needs no account.
    app.focus_page()
    app.press("a")
    assert app.notes_started() > 0
    assert app.errors == []


def test_create_an_account_in_the_page(new_page, backend):
    app = App(new_page(), backend).open()
    expect(account(app).get_by_label("Password")).to_have_attribute("type", "password")
    fill_account(app, *NEWBIE)
    account(app).get_by_role("button", name="Create account").click()
    expect(app.notice).to_have_text(
        "Welcome, newbie. Your account starts with its own copies of the demo presets."
    )
    expect(account(app).get_by_text("Signed in as newbie.")).to_be_visible()
    expect(app.tickets).to_have_count(len(DEMOS))
    expect(app.name).to_be_visible()
    expect(app.save.get_by_role("button", name="Delete The classic")).to_be_visible()
    # The sound on the table stays: now the account's own copy of The classic.
    expect(app.origin).to_have_text("The classic")
    expect(app.ticket("The classic").locator(".preset-load")).to_have_attribute(
        "aria-current", "true"
    )
    app.page.reload()  # the cookie keeps it signed in
    expect(account(app).get_by_text("Signed in as newbie.")).to_be_visible()
    assert can_sign_in(backend, *NEWBIE)
    assert app.errors == []


def test_the_save_panels_sign_in_comes_back_to_the_name(new_page, backend):
    app = App(new_page(), backend).open()
    app.save.get_by_role("button", name="Sign in").click()
    panel = app.page.get_by_role("region", name="Account")
    expect(panel.get_by_label("Username")).to_be_focused()
    fill_account(app, *NEWBIE)
    panel.get_by_role("button", name="Create account").click()
    expect(app.name).to_be_focused()  # ready to name the sound and save it
    expect(app.name).to_have_value("The classic")


def test_sign_out_and_back_in(app):
    app.name.fill("Mine")
    app.save.get_by_role("button", name="Save as new").click()
    expect(app.notice).to_have_text("Added Mine.")
    account(app).get_by_role("button", name="Sign out").click()
    expect(app.notice).to_have_text("Signed out.")
    expect(app.tickets).to_have_count(len(DEMOS))  # the demos
    expect(app.ticket("Mine")).to_have_count(0)
    # The sound stays on the table, but a guest has no preset called Mine.
    expect(app.origin).to_have_text("Mine · not saved")
    fill_account(app, "tester", "tester-password")
    account(app).get_by_role("button", name="Sign in").click()
    expect(app.notice).to_have_text("Signed in as tester.")
    expect(app.ticket("Mine")).to_have_count(1)
    expect(app.origin).to_have_text("Mine")


def test_a_wrong_password_signs_nobody_in(new_page, backend):
    backend.sign_up()
    app = App(new_page(), backend).open()  # another browser: no cookie
    fill_account(app, "tester", "not-the-password")
    account(app).get_by_role("button", name="Sign in").click()
    expect(account(app).get_by_role("alert")).to_have_text(
        "Wrong username or password."
    )
    expect(account(app).get_by_role("button", name="Sign in")).to_be_enabled()
    expect(account(app).get_by_text("Signed in as")).to_have_count(0)


def test_after_5_sign_ins_it_says_how_long_to_wait(new_page, backend):
    backend.sign_up()
    app = App(new_page(), backend).open()
    sign_in = account(app).get_by_role("button", name="Sign in")
    for _ in range(5):
        fill_account(app, "tester", "not-the-password")
        with app.page.expect_response(lambda r: r.url.endswith("/auth/login")) as r:
            sign_in.click()
        assert r.value.status == 401
    fill_account(app, "tester", "tester-password")  # the right one, but too late
    sign_in.click()
    # The page reads Retry-After from another origin (the backend's port), which
    # works only because the backend exposes that header.
    expect(account(app).get_by_role("alert")).to_have_text(
        "Too many sign-ins for this username. Try again in 15 minutes."
    )
    expect(sign_in).to_be_enabled()
    expect(account(app).get_by_text("Signed in as")).to_have_count(0)


@pytest.mark.parametrize(
    ("retry_after", "when"),
    [
        pytest.param("61", "in 2 minutes", id="a-second-over-is-a-whole-minute"),
        pytest.param("60", "in 1 minute", id="one-minute"),
        pytest.param("1", "in 1 minute", id="a-second-is-a-minute"),
        pytest.param(None, "later", id="no-retry-after"),
    ],
)
def test_the_wait_is_said_in_whole_minutes_rounded_up(
    new_page, backend, retry_after, when
):
    app = App(new_page(), backend).open()
    headers = {
        "Access-Control-Allow-Origin": backend.origin,
        "Access-Control-Allow-Credentials": "true",
        "Access-Control-Expose-Headers": "Retry-After",
    }
    if retry_after:
        headers["Retry-After"] = retry_after
    app.page.route(
        "**/auth/login",
        lambda route: route.fulfill(status=429, headers=headers, json={}),
    )
    fill_account(app, "tester", "tester-password")
    account(app).get_by_role("button", name="Sign in").click()
    expect(account(app).get_by_role("alert")).to_have_text(
        f"Too many sign-ins for this username. Try again {when}."
    )


def test_a_taken_username_says_so(new_page, backend):
    backend.sign_up()
    app = App(new_page(), backend).open()
    fill_account(app, "Tester", "another-password")
    account(app).get_by_role("button", name="Create account").click()
    expect(account(app).get_by_role("alert")).to_have_text(
        "That username is taken. Choose another one."
    )


def test_the_page_checks_before_it_sends(new_page, backend):
    app = App(new_page(), backend).open()
    sent = []
    app.page.on("request", lambda r: sent.append(r.url) if "/auth/" in r.url else None)
    fill_account(app, "ya", "newbie-password")
    account(app).get_by_role("button", name="Create account").click()
    expect(account(app).get_by_role("alert")).to_have_text(
        "A username has 3 to 30 letters, digits, _ or -, with no spaces."
    )
    fill_account(app, "newbie", "short")
    account(app).get_by_role("button", name="Create account").click()
    expect(account(app).get_by_role("alert")).to_have_text(
        "Choose a password of at least 8 characters."
    )
    app.page.wait_for_timeout(300)
    assert [url for url in sent if not url.endswith("/auth/me")] == []


def test_a_sign_in_ended_elsewhere_says_sign_in_again(app):
    app.load("Late study session")
    app.pedal().click()
    # Signed out in another tab: this page still shows the account.
    with app.backend.call("POST", "/auth/logout"):
        pass
    app.save.get_by_role("button", name="Update").click()
    expect(app.save.get_by_role("alert")).to_have_text(
        "You're not signed in any more. Sign in again, then try once more."
    )
    # The page shows the guest's view, and the changed sound is still there.
    expect(app.save.get_by_text("These are the demo presets.")).to_be_visible()
    expect(app.mood_button()).to_have_accessible_name("Mood: Lo-fi")
    expect(app.pedal()).to_have_attribute("aria-pressed", "true")


def test_delete_the_account(app):
    bar = account(app)
    bar.get_by_role("button", name="Delete account").click()
    expect(bar.get_by_text("Delete tester and all its presets?")).to_be_visible()
    bar.get_by_role("button", name="Keep it").click()
    expect(bar.get_by_text("Signed in as tester.")).to_be_visible()
    bar.get_by_role("button", name="Delete account").click()
    bar.get_by_role("button", name="Yes, delete it").click()
    expect(app.notice).to_have_text("Deleted the account tester and its presets.")
    expect(account(app).get_by_role("button", name="Sign in")).to_be_visible()
    expect(app.tickets).to_have_count(len(DEMOS))  # back to the demos
    assert not can_sign_in(app.backend, "tester", "tester-password")
    cookies = app.page.context.cookies()
    assert [c for c in cookies if c["name"] == COOKIE] == []  # the browser forgot it


def test_the_account_menu_opens_closes_and_gives_the_focus_back(new_page, backend):
    app = App(new_page(), backend).open()
    page = app.page
    button = page.get_by_role("banner").get_by_role("button", name=ACCOUNT_BUTTON)
    panel = page.get_by_role("region", name="Account")
    expect(button).to_have_text("Sign in")
    expect(button).to_have_accessible_name("Sign in or create an account")
    expect(panel).to_be_hidden()
    button.click()
    expect(button).to_have_attribute("aria-expanded", "true")
    expect(panel.get_by_label("Username")).to_be_focused()  # ready to type
    page.keyboard.press("Escape")
    expect(panel).to_be_hidden()
    expect(button).to_be_focused()  # back where the player was
    button.click()
    app.save.get_by_role("heading", name="Save").click()  # a click anywhere else
    expect(panel).to_be_hidden()
    assert app.errors == []


def test_the_account_button_shows_who_is_signed_in(app):
    button = app.page.get_by_role("banner").get_by_role("button", name=ACCOUNT_BUTTON)
    expect(button).to_have_text("tester")
    expect(button).to_have_accessible_name("Account: tester")
    button.click()
    panel = app.page.get_by_role("region", name="Account")
    expect(panel.get_by_role("button", name="Sign out")).to_be_focused()
    panel.get_by_role("button", name="Delete account").click()
    panel.get_by_role("button", name="Keep it").click()
    # Keep it removes the question: the focus goes back to Delete account.
    expect(panel.get_by_role("button", name="Delete account")).to_be_focused()
