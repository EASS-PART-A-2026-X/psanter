"""One end-to-end flow against the app you are running yourself: a real browser,
the real frontend, the real backend and your real database.

Start the backend and the frontend first, then from frontend/:

    uv run pytest e2e --base-url http://localhost:5173

The preset gets a new name on every run, and the test deletes it through the page
at the end, so your own presets are left as they were. If the test fails halfway,
a preset named "e2e" and 8 letters may stay: delete it in the page.
"""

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
        page.goto("/")
        reached = True
    except Error:
        reached = False  # said below, so the browser's own error is not shown too
    if not reached:
        pytest.fail(
            f"Nothing answers at {base_url}. Start the backend and the frontend "
            "first (see Run and Run the frontend in the README).",
            pytrace=False,
        )
    loaded = page.get_by_role("heading", name="Add a preset")
    problem = page.get_by_role("alert")
    expect(loaded.or_(problem).first).to_be_visible(timeout=15_000)
    if problem.count():
        pytest.fail(f"The page says: {problem.first.inner_text()}", pytrace=False)


def test_add_reload_and_delete_a_preset(page: Page, base_url: str | None):
    name = f"e2e {uuid.uuid4().hex[:8]}"
    open_the_app(page, base_url)
    # Found by role and label, as a person or a screen reader finds them.
    add = page.get_by_role("region", name="Add a preset")
    presets = page.get_by_role("region", name="Presets").get_by_role("listitem")
    title = f"{name} (dreamy, C)"
    mine = presets.filter(has_text=title)
    # The page has more than one status line: each check picks ours by its words.
    status = page.get_by_role("status")

    # Add it: the page says so and lists it.
    add.get_by_label("Name", exact=True).fill(name)
    add.get_by_role("button", name="Add preset").click()
    expect(status.filter(has_text=f"Added {name}.")).to_be_visible()
    expect(mine).to_have_count(1)

    # It was stored by the backend, not only drawn by the page.
    page.reload()
    expect(mine).to_have_count(1)

    # Delete it through the page, as a person would.
    mine.get_by_text(title, exact=True).click()  # opens it
    mine.get_by_role("button", name="Delete").click()
    expect(status.filter(has_text=f"Deleted {name}.")).to_be_visible()
    expect(mine).to_have_count(0)
    page.reload()
    expect(page.get_by_role("heading", name="Add a preset")).to_be_visible()
    expect(mine).to_have_count(0)
