"""The colour theme: the page follows the system until the player picks Light or
Dark, and keeps that choice in this browser."""

import pytest
from conftest import URL, App
from playwright.sync_api import expect

PAPER = "rgb(230, 226, 216)"  # --bg in the light theme
NIGHT = "rgb(18, 17, 14)"  # --bg in the dark theme


def background(app: App) -> str:
    return app.js("getComputedStyle(document.body).backgroundColor")


def theme(app: App, name: str):
    return app.page.get_by_role("radiogroup", name="Colour theme").get_by_role(
        "radio", name=name
    )


def test_the_page_follows_the_system_theme(new_page, backend):
    page = new_page()
    page.emulate_media(color_scheme="dark")
    app = App(page, backend).open()
    expect(theme(app, "Match system")).to_be_checked()
    assert background(app) == NIGHT
    page.emulate_media(color_scheme="light")
    assert background(app) == PAPER  # it follows a change while open, too
    assert app.errors == []


def test_a_chosen_theme_is_kept_after_a_reload(new_page, backend):
    page = new_page()
    page.emulate_media(color_scheme="light")
    app = App(page, backend).open()
    theme(app, "Dark").click()
    expect(theme(app, "Dark")).to_be_checked()
    assert background(app) == NIGHT  # the choice beats the system's light
    page.reload()
    expect(theme(app, "Dark")).to_be_checked()
    assert background(app) == NIGHT
    theme(app, "Match system").click()
    assert app.js("document.documentElement.dataset.theme") is None
    assert background(app) == PAPER
    assert app.errors == []


def test_the_arrow_keys_move_the_choice(new_page, backend):
    app = App(new_page(), backend).open()
    theme(app, "Match system").focus()
    app.page.keyboard.press("ArrowRight")
    expect(theme(app, "Light")).to_be_checked()
    expect(theme(app, "Light")).to_be_focused()
    app.page.keyboard.press("ArrowLeft")
    app.page.keyboard.press("ArrowLeft")  # from the first, round to the last
    expect(theme(app, "Dark")).to_be_checked()
    # Only the chosen one is reached with Tab.
    assert [
        theme(app, n).get_attribute("tabindex")
        for n in ("Match system", "Light", "Dark")
    ] == ["-1", "-1", "0"]


@pytest.mark.parametrize("path", ["/", "/play/"])
def test_dark_reader_is_asked_to_leave_the_page_alone(new_page, backend, path):
    # Dark Reader, a browser extension that darkens pages, switches itself off
    # where it finds this tag in the head. Psanter has a dark theme of its own.
    page = new_page()
    page.goto(f"{URL}{path}")
    expect(page.locator('head > meta[name="darkreader-lock"]')).to_have_count(1)
