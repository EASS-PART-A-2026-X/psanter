"""End-to-end flows against the app you are running yourself: a real browser, the
real frontend, the real backend, the real AI service and your real database.

Start all three services first, then from frontend/:

    uv run pytest e2e --base-url http://localhost:5173

Each test creates its own account, named "e2e-" and 8 random letters, through the
page, and deletes it through the page at the end, with its presets: your own
accounts and presets are left as they were. If a test fails halfway, such an
account may stay: sign in as it (password "e2e-password") and click Delete account.
"""

import re
import uuid

import pytest
from playwright.sync_api import Error, Page, expect

COMMAND = "uv run pytest e2e --base-url http://localhost:5173"


def open_the_app(page: Page, base_url: str | None) -> None:
    """Open the page and wait for the list. If the app is not ready, stop with one
    sentence, and the page's own message when it shows one."""
    if not base_url:
        pytest.fail(f"Say where the frontend is: {COMMAND}", pytrace=False)
    try:
        page.goto("/play/")
        reached = True
    except Error:
        reached = False  # said below, so the browser's own error is not shown too
    if not reached:
        pytest.fail(
            f"Nothing answers at {base_url}. Start the backend and the frontend "
            "first (see Run and Run the frontend in the README).",
            pytrace=False,
        )
    loaded = page.get_by_role("list", name="Presets")
    problem = page.get_by_role("alert")
    expect(loaded.or_(problem).first).to_be_visible(timeout=15_000)
    if problem.count():
        pytest.fail(f"The page says: {problem.first.inner_text()}", pytrace=False)


PASSWORD = "e2e-password"


def account_panel(page: Page):
    """The account panel under the header's account button, opened if closed."""
    panel = page.get_by_role("region", name="Account")
    if not panel.is_visible():
        name = re.compile(r"^(Sign in or create an account|Account: .+)$")
        page.get_by_role("banner").get_by_role("button", name=name).click()
    expect(panel).to_be_visible()
    return panel


def sign_up(page: Page) -> str:
    """A new account through the page, as a person makes one."""
    username = f"e2e-{uuid.uuid4().hex[:8]}"
    account = account_panel(page)
    account.get_by_label("Username").fill(username)
    account.get_by_label("Password").fill(PASSWORD)
    account.get_by_role("button", name="Create account").click()
    # The welcome appears once the account's own list has arrived.
    status = page.get_by_role("status").filter(has_text="Welcome")
    expect(status).to_contain_text(f"Welcome, {username}.")
    return username


def delete_account(page: Page, username: str) -> None:
    """Through the page too: the account and its presets are gone afterwards."""
    account = account_panel(page)
    account.get_by_role("button", name="Delete account").click()
    account.get_by_role("button", name="Yes, delete it").click()
    status = page.get_by_role("status").filter(has_text="Deleted the account")
    expect(status).to_have_text(f"Deleted the account {username} and its presets.")


def ticket(page: Page, name: str):
    """A preset's ticket in the Save panel, found by its exact name."""
    tickets = page.get_by_role("list", name="Presets").get_by_role("listitem")
    exact = re.compile(f"^{re.escape(name)}$")
    return tickets.filter(has=page.locator(".p-name", has_text=exact))


def test_save_reload_and_delete_a_preset(page: Page, base_url: str | None):
    name = f"e2e {uuid.uuid4().hex[:8]}"
    open_the_app(page, base_url)
    username = sign_up(page)  # saving needs an account
    # Found by role and label, as a person or a screen reader finds them.
    save = page.get_by_role("region", name="Save")
    mine = ticket(page, name)
    # The page has more than one status line: each check picks ours by its words.
    status = page.get_by_role("status")

    # Save the sound on the table under a new name: the page says so and lists it.
    save.get_by_label("Preset name", exact=True).fill(name)
    save.get_by_role("button", name=re.compile(r"^Save( as new)?$")).click()
    expect(status.filter(has_text=f"Added {name}.")).to_be_visible()
    expect(mine).to_have_count(1)

    # It was stored by the backend, not only drawn by the page.
    page.reload()
    expect(mine).to_have_count(1)

    # Delete it through the page, as a person would: the ×, then Delete.
    save.get_by_role("button", name=f"Delete {name}", exact=True).click()
    save.get_by_role("button", name=f"Confirm: delete {name}").click()
    expect(status.filter(has_text=f"Deleted {name}.")).to_be_visible()
    expect(mine).to_have_count(0)
    page.reload()
    expect(page.get_by_role("list", name="Presets")).to_be_visible()
    expect(mine).to_have_count(0)
    delete_account(page, username)


def test_ask_ai_puts_a_sound_on_the_table_and_saves_nothing(
    page: Page, base_url: str | None
):
    open_the_app(page, base_url)
    username = sign_up(page)  # Ask AI needs an account
    mood = page.get_by_role("region", name="Mood")
    presets = page.get_by_role("list", name="Presets").get_by_role("listitem")
    before = presets.count()

    mood.get_by_role("button", name="or describe a feeling").click()
    mood.get_by_label("Describe a feeling").fill("rainy night, a bit sad")
    mood.get_by_role("button", name="Ask AI").click()
    # The backend tries the AI service for up to about a minute, then says why
    # not; the page itself waits 100 seconds.
    suggested = page.get_by_role("status").filter(has_text="Suggested ")
    problem = mood.get_by_role("alert")
    expect(suggested.or_(problem).first).to_be_visible(timeout=100_000)
    if problem.count():
        pytest.fail(f"The page says: {problem.first.inner_text()}", pytrace=False)

    # The suggestion is on the table, under its own name, and nowhere else.
    name = page.get_by_role("region", name="Save").get_by_label("Preset name")
    expect(name).not_to_have_value("")
    expect(mood.locator(".preset-tag")).to_contain_text(" · not saved")
    page.reload()
    expect(presets).to_have_count(before)
    delete_account(page, username)
