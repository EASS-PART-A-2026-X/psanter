"""The landing page at /: the offer, a keyboard that plays the chosen mood's chords
with the real backend's chord map, and the two ways into the app at /play/."""

import re

import pytest
from conftest import PLAY, URL
from playwright.sync_api import expect

# What a screen reader hears about the chord played last.
READOUT = ".readout > .sr-only"


def landing(new_page, size=None):
    page = new_page()
    if size:
        page.set_viewport_size(size)
    page.goto(URL)
    expect(page.get_by_role("group", name=re.compile("^Piano keys"))).to_be_visible()
    return page


def notes_started(page) -> int:
    """Notes the audio system was asked to play (the piano plays recordings)."""
    return page.evaluate("window.__audio.recordings.length")


def test_the_landing_page_says_what_psanter_does_and_links_to_the_app(
    new_page, backend
):
    page = landing(new_page)
    expect(page).to_have_title("Psanter: play a feeling")
    expect(page.get_by_role("heading", level=1)).to_have_text(
        "Play a feeling. One key, a whole chord."
    )
    start = page.get_by_role("link", name="Start playing")
    create = page.get_by_role("link", name="Create an account")
    expect(start).to_have_count(2)  # at the top, and again at the end
    expect(create).to_have_count(2)
    for link in start.all():
        expect(link).to_have_attribute("href", "/play/")
    for link in create.all():
        expect(link).to_have_attribute("href", "/play/#account")
    expect(page.get_by_role("link", name="Sign in")).to_have_attribute(
        "href", "/play/#account"
    )


def test_a_key_on_the_landing_page_plays_the_moods_chord(new_page, backend):
    page = landing(new_page)
    keys = page.get_by_role("group", name="Piano keys, C4 to C6")
    expect(keys.get_by_role("button")).to_have_count(25)  # two octaves, C to C
    # Only the keys: the app's tools stay in the app.
    expect(page.get_by_role("button", name="Octave up")).to_have_count(0)
    expect(page.get_by_role("button", name="Record")).to_have_count(0)

    page.wait_for_load_state("networkidle")  # the piano's recordings are in
    keys.get_by_role("button", name="D4", exact=True).click()
    expect(page.locator(READOUT)).to_have_text(
        "D4: home, chord I in D Lydian, notes D4 F#4 A4 E5"
    )
    # On the piano, as in the app: 4 recordings, as dreamy starts with 4 notes.
    page.wait_for_function("window.__audio.recordings.length >= 4")
    assert notes_started(page) == 4
    # Its three good next chords are written under their keys.
    expect(page.get_by_role("list", name="Good chords to play next")).to_be_visible()


def test_the_letter_keys_play_on_the_landing_page(new_page, backend):
    page = landing(new_page)
    page.get_by_role("heading", level=1).click()  # the page has the focus
    page.keyboard.press("d")  # the third white key from C4: E4
    expect(page.locator(READOUT)).to_contain_text("E4:")


def test_choosing_a_mood_changes_the_chords(new_page, backend):
    page = landing(new_page)
    moods = page.get_by_role("group", name="Moods")
    expect(moods.get_by_role("button")).to_have_count(9)
    expect(moods.get_by_role("button", name="Dreamy")).to_have_attribute(
        "aria-pressed", "true"
    )

    moods.get_by_role("button", name="Tense").click()
    expect(moods.get_by_role("button", name="Tense")).to_have_attribute(
        "aria-pressed", "true"
    )
    expect(moods.get_by_role("button", name="Dreamy")).to_have_attribute(
        "aria-pressed", "false"
    )
    expect(page.locator(".scale")).to_contain_text("Sharp, on edge · in D")
    expect(page.locator(".scale .theory")).to_have_text("D Harmonic minor")
    page.get_by_role("button", name="D4", exact=True).click()
    expect(page.locator(READOUT)).to_contain_text("in D Harmonic minor")


def test_create_an_account_opens_the_app_with_the_account_menu(new_page, backend):
    page = landing(new_page)
    page.get_by_role("link", name="Create an account").first.click()
    expect(page).to_have_url(PLAY)  # the #account is gone from the address
    account = page.get_by_role("region", name="Account")
    expect(account.get_by_role("button", name="Create account")).to_be_visible()
    expect(account.get_by_label("Username")).to_be_focused()

    # A reload doesn't open it again.
    page.reload()
    expect(page.locator(".ticket")).to_have_count(3)
    expect(account).to_have_count(0)


def test_start_playing_opens_the_app_as_a_guest(new_page, backend):
    page = landing(new_page)
    page.get_by_role("link", name="Start playing").first.click()
    expect(page).to_have_url(PLAY)
    expect(page.locator(".ticket")).to_have_count(3)  # the demo presets
    expect(page.get_by_role("region", name="Account")).to_have_count(0)


def test_without_the_chords_the_landing_page_says_so_and_tries_again(new_page, backend):
    page = new_page()
    down = [True]  # the backend can't be reached until the test says so
    page.route(
        "**/chord-map*",
        lambda route: route.abort() if down[0] else route.continue_(),
    )
    page.goto(URL)
    alert = page.get_by_role("alert")
    expect(alert).to_contain_text("Can't reach the backend")
    expect(page.locator(".keys")).to_have_count(0)

    down[0] = False
    alert.get_by_role("button", name="Try again").click()
    expect(page.get_by_role("group", name="Piano keys, C4 to C6")).to_be_visible()
    expect(alert).to_have_count(0)


@pytest.mark.parametrize(
    "size",
    [{"width": 1366, "height": 768}, {"width": 1280, "height": 720}],
    ids=["1366x768", "1280x720"],
)
def test_a_laptop_shows_the_keys_and_the_main_button_without_scrolling(
    new_page, backend, size
):
    page = landing(new_page, size)
    keys = page.locator(".keys").bounding_box()
    start = page.get_by_role("link", name="Start playing").first.bounding_box()
    assert keys["y"] + keys["height"] <= size["height"]
    assert start["y"] + start["height"] <= size["height"]


def test_a_phone_gets_one_octave_and_no_sideways_scrolling(new_page, backend):
    page = landing(new_page, {"width": 390, "height": 844})
    keys = page.get_by_role("group", name="Piano keys, C4 to C5")
    expect(keys.get_by_role("button")).to_have_count(13)
    assert page.evaluate("document.documentElement.scrollWidth") <= 390
