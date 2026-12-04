"""Accounts in the page: a guest plays the demo presets; an account keeps its own.
The backend's own tests cover who may touch which preset; these cover what a
person sees and can do."""

import urllib.error

from conftest import ACCOUNT_BUTTON, COOKIE, App, open_account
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
    expect(app.items).to_have_count(3)
    expect(
        app.page.get_by_text("These are the demo presets. Sign in to keep your own.")
    ).to_be_visible()
    row = app.row("Soft rain")
    expect(row.get_by_role("button", name="Save changes")).to_have_count(0)
    expect(row.get_by_role("button", name="Delete")).to_have_count(0)
    expect(row.get_by_text("Sign in to save your own presets.")).to_be_visible()
    expect(app.add.get_by_role("button", name="Add preset")).to_have_count(0)
    expect(app.add.get_by_label("Describe a feeling")).to_have_count(0)
    expect(
        app.add.get_by_text("Sign in to ask the AI for a preset that fits a feeling.")
    ).to_be_visible()
    # Playing needs no account.
    app.focus_page()
    app.press("a")
    assert app.osc_count() > 0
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
    expect(app.items).to_have_count(3)
    row = app.row("Soft rain")
    expect(row.get_by_role("button", name="Save changes")).to_be_visible()
    expect(app.add.get_by_label("Describe a feeling")).to_be_visible()
    app.page.reload()  # the cookie keeps it signed in
    expect(account(app).get_by_text("Signed in as newbie.")).to_be_visible()
    assert can_sign_in(backend, *NEWBIE)
    assert app.errors == []


def test_sign_out_and_back_in(app):
    app.fill(app.add, "Name", "Mine")
    app.add.get_by_role("button", name="Add preset").click()
    expect(app.notice).to_have_text("Added Mine.")
    account(app).get_by_role("button", name="Sign out").click()
    expect(app.notice).to_have_text("Signed out.")
    expect(app.items).to_have_count(3)  # the demos
    expect(app.items.filter(has_text="Mine")).to_have_count(0)
    fill_account(app, "tester", "tester-password")
    account(app).get_by_role("button", name="Sign in").click()
    expect(app.notice).to_have_text("Signed in as tester.")
    expect(app.items.filter(has_text="Mine")).to_have_count(1)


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
    # Signed out in another tab: this page still shows the account.
    with app.backend.call("POST", "/auth/logout"):
        pass
    row = app.row("Late study session")
    row.get_by_role("button", name="Save changes").click()
    expect(row.get_by_role("alert")).to_have_text(
        "You're not signed in any more. Sign in again, then try once more."
    )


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
    expect(app.items).to_have_count(3)  # back to the demos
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
    page.get_by_role("heading", name="Presets").click()  # a click anywhere else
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
