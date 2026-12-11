"""The guided tour: four things to do on the real page (pick a mood, play a key,
play a numbered next chord, record and save a take), then a closing card. It starts
by itself on a first visit only, and the Tour button in the header starts it again.
Each step waits until the player has done it, or presses Next.

Every other test file opens the page as a browser that has seen the tour."""

import re

import pytest
from conftest import DEMOS, App
from playwright.sync_api import expect

# Short enough that the open mood menu and the tour's sheet want the same place.
PHONE = {
    "viewport": {"width": 375, "height": 740},
    "has_touch": True,
    "is_mobile": True,
}


def card(app: App):
    return app.page.get_by_role("region", name="Tour")


def title(app: App):
    return card(app).get_by_role("heading")


def tour_button(app: App):
    return app.page.get_by_role("banner").get_by_role("button", name="Tour")


def next_button(app: App):
    return card(app).get_by_role("button", name="Next")


def recorder(app: App, name: str):
    return app.kb.get_by_role("button", name=name, exact=True)


def go_to(app: App, heading: str) -> None:
    """Press Next until the card has this heading."""
    for _ in range(5):
        if title(app).inner_text().lower() == heading.lower():
            return
        before = title(app).inner_text()
        next_button(app).click()
        expect(title(app)).not_to_have_text(before, ignore_case=True)
    raise AssertionError(f"no step says {heading}")


def covers(outer: dict, inner: dict, slack: float = 1) -> bool:
    return (
        outer["x"] <= inner["x"] + slack
        and outer["y"] <= inner["y"] + slack
        and outer["x"] + outer["width"] >= inner["x"] + inner["width"] - slack
        and outer["y"] + outer["height"] >= inner["y"] + inner["height"] - slack
    )


def frame_is_on(app: App, target) -> None:
    """The tour's frame settles on this part of the page, and the light with it."""
    for _ in range(40):
        box = target.bounding_box()
        frame = app.page.locator(".tour-point").bounding_box()
        light = app.page.locator(".tour-bright").bounding_box()
        near = frame is not None and abs(frame["width"] - box["width"]) < 10
        if near and covers(frame, box) and covers(light, box):
            return
        app.page.wait_for_timeout(50)
    raise AssertionError(f"the frame is at {frame}, the part at {box}")


@pytest.fixture
def first_visit(new_page, backend):
    """The page as a new visitor sees it, with the tour on."""
    opened = App(new_page(tour=True), backend).open()
    expect(title(opened)).to_have_text("Pick a feeling")
    yield opened
    assert opened.errors == [], "the page raised an error"


def test_a_first_visit_is_shown_around_by_doing_each_step(first_visit):
    app = first_visit
    said = app.page.locator(".top-row > [role=status]")
    expect(said).to_have_text(
        "Tour, step 1 of 4. Pick a feeling. Open the menu and choose a mood."
    )
    frame_is_on(app, app.mood_button())
    # The card lies over the Shape panel, which waits out of sight meanwhile.
    expect(app.shape).to_have_count(0)

    app.mood_button().click()
    frame_is_on(app, app.mood_button())
    # The open menu is lit too.
    menu = app.page.locator(".mm-panel").bounding_box()
    app.page.wait_for_timeout(600)  # the light has grown over it
    assert covers(app.page.locator(".tour-bright").bounding_box(), menu)
    app.choose_mood("Jazzy")
    expect(title(app)).to_have_text("Press A")
    frame_is_on(app, app.key("C4"))

    app.press("a", hold_ms=100)
    assert app.notes_started() > 0
    expect(title(app)).to_have_text("Follow the numbers")
    expect(card(app)).to_contain_text("Press 1, 2 or 3.")
    frame_is_on(app, app.kb.locator(".next-number", has_text="1"))

    app.press("2", hold_ms=100)
    expect(title(app)).to_have_text("Record it")
    frame_is_on(app, recorder(app, "Record"))

    recorder(app, "Record").click()
    expect(title(app)).to_have_text("Now play")
    frame_is_on(app, recorder(app, "Stop"))
    app.press("a", hold_ms=200)
    app.press("1", hold_ms=200)
    recorder(app, "Stop").click()
    expect(title(app)).to_have_text("Keep it")
    frame_is_on(app, recorder(app, "Save MIDI"))
    with app.page.expect_download() as caught:
        recorder(app, "Save MIDI").click()
    assert caught.value.suggested_filename.endswith(".mid")

    expect(title(app)).to_have_text("Now make it yours")
    expect(card(app).get_by_role("listitem")).to_have_count(3)
    expect(app.page.locator(".tour-bright")).to_have_count(0)  # the whole page is lit
    card(app).get_by_role("button", name="Start playing").click()
    expect(card(app)).to_have_count(0)
    expect(app.shape).to_be_visible()
    expect(said).to_have_text("")


def test_it_starts_by_itself_only_once(first_visit):
    app = first_visit
    app.page.reload()
    expect(app.tickets).to_have_count(len(DEMOS))
    expect(app.keys).to_be_visible()
    app.page.wait_for_timeout(300)
    expect(card(app)).to_have_count(0)


def test_the_tour_button_starts_it_again_from_the_first_step(new_page, backend):
    app = App(new_page(), backend).open()
    expect(card(app)).to_have_count(0)
    tour_button(app).click()
    expect(title(app)).to_have_text("Pick a feeling")
    next_button(app).click()
    expect(title(app)).to_have_text("Press A")
    tour_button(app).click()  # in the middle of the tour too
    expect(title(app)).to_have_text("Pick a feeling")
    assert app.errors == []


def test_next_passes_a_step_and_skip_ends_the_tour(first_visit):
    app = first_visit
    for heading in [
        "Press A",
        "Follow the numbers",
        "Record it",
        "Now make it yours",
    ]:
        next_button(app).click()
        expect(title(app)).to_have_text(heading)
        if heading == "Follow the numbers":
            # No chord was played, so there are no numbers on the keys yet.
            expect(card(app)).to_contain_text("Play any key first.")
            frame_is_on(app, app.key("C4"))
    tour_button(app).click()
    card(app).get_by_role("button", name="Skip the tour").click()
    expect(card(app)).to_have_count(0)
    # The card took the focus with it: it goes to the button that brings it back.
    expect(tour_button(app)).to_be_focused()


def test_only_what_a_step_asks_for_finishes_it(first_visit):
    app = first_visit
    app.press("a", hold_ms=50)  # a chord is not a mood
    app.page.wait_for_timeout(1500)
    expect(title(app)).to_have_text("Pick a feeling")

    # The mood that is on counts, if the player chose it.
    app.choose_mood("Dreamy")
    expect(title(app)).to_have_text("Press A")
    app.press("a", hold_ms=50)
    expect(title(app)).to_have_text("Follow the numbers")

    # A key that is not one of the three good next chords.
    numbered = {
        key.get_attribute("aria-label") for key in app.kb.locator(".key.next").all()
    }
    other = next(n for n in ["C6", "D6", "E6", "F6"] if n not in numbered)
    app.key(other).click()
    app.page.wait_for_timeout(1500)
    expect(title(app)).to_have_text("Follow the numbers")
    app.kb.locator(".key.next").first.click()  # clicking one counts as well
    expect(title(app)).to_have_text("Record it")


def test_the_arrow_keys_choose_a_mood_once_the_menu_closes(first_visit):
    # They pick one mood after another with the menu open, which lies over the keys.
    app = first_visit
    app.mood_button().click()
    app.page.keyboard.press("ArrowDown")
    app.page.keyboard.press("ArrowDown")
    app.page.wait_for_timeout(1500)
    expect(title(app)).to_have_text("Pick a feeling")
    app.page.keyboard.press("Escape")
    expect(title(app)).to_have_text("Press A")


def test_the_rest_of_the_page_still_works_under_the_light(first_visit):
    app = first_visit
    app.kb.get_by_role("button", name="Octave up").click()
    expect(app.key("C5").locator(".key-label")).to_have_text("a")
    app.load("Storm warning")
    expect(app.mood_button()).to_have_attribute("aria-label", "Mood: Tense")
    # The account panel opens over the card, not behind it.
    app.page.get_by_role("banner").get_by_role("button", name="Sign in").click()
    field = app.page.get_by_label("Username")
    field.fill("someone")
    box = field.bounding_box()
    middle = [box["x"] + box["width"] / 2, box["y"] + box["height"] / 2]
    assert app.js("([x, y]) => document.elementFromPoint(x, y).tagName", middle) == (
        "INPUT"
    )


def test_escape_closes_a_menu_first_then_the_tour(first_visit):
    app = first_visit
    app.mood_button().click()
    expect(app.hero.get_by_role("radiogroup")).to_be_visible()
    app.page.keyboard.press("Escape")
    expect(app.hero.get_by_role("radiogroup")).to_have_count(0)
    expect(card(app)).to_be_visible()
    app.page.keyboard.press("Escape")
    expect(card(app)).to_have_count(0)


def test_a_take_that_goes_away_goes_back_to_record(first_visit):
    app = first_visit
    go_to(app, "Record it")
    recorder(app, "Record").click()
    expect(title(app)).to_have_text("Now play")
    recorder(app, "Stop").click()  # nothing was played
    expect(title(app)).to_have_text("Record it")

    recorder(app, "Record").click()
    app.press("a", hold_ms=200)
    recorder(app, "Stop").click()
    expect(title(app)).to_have_text("Keep it")
    recorder(app, "Discard").click()
    expect(title(app)).to_have_text("Record it")
    frame_is_on(app, recorder(app, "Record"))


def test_the_page_does_not_move_when_the_tour_starts(new_page, backend):
    app = App(new_page(), backend).open()
    app.page.wait_for_timeout(300)
    before = app.keys.bounding_box()
    tour_button(app).click()
    expect(card(app)).to_be_visible()
    frame_is_on(app, app.mood_button())
    assert app.keys.bounding_box() == before
    assert app.js("document.documentElement.scrollWidth - innerWidth") <= 0


def test_the_tour_waits_for_chords_it_can_play(new_page, backend):
    page = new_page(tour=True)
    page.route("**/chord-map*", lambda route: route.fulfill(status=500))
    page.goto("http://localhost:5183/play/")
    app = App(page, backend)
    retry = app.kb.get_by_role("alert").get_by_role("button")
    expect(retry).to_be_visible()
    expect(card(app)).to_have_count(0)
    # Nobody saw it, so it still starts by itself once the chords are there.
    page.unroute("**/chord-map*")
    retry.click()
    expect(title(app)).to_have_text("Pick a feeling")


def test_the_note_about_expressive_mode_waits_for_the_tour(new_page, backend):
    page = new_page(offer=True, tour=True)
    page.clock.install()
    app = App(page, backend).open()
    expect(card(app)).to_be_visible()
    note = page.get_by_role("dialog", name="Try expressive mode")
    app.focus_page()
    page.clock.run_for(60_000)
    expect(note).to_have_count(0)

    card(app).get_by_role("button", name="Skip the tour").click()
    app.focus_page()
    page.clock.run_for(21_000)
    expect(note).to_be_visible()
    # A tour started over the note puts it away until the tour is over.
    tour_button(app).click()
    expect(note).to_have_count(0)
    assert app.errors == []


def test_on_a_phone_the_card_is_a_sheet_and_the_part_is_above_it(new_page, backend):
    app = App(new_page(tour=True, **PHONE), backend).open()
    app.mood_button().tap()
    # The open menu is over the sheet, down to its last button.
    last = app.hero.get_by_role("button", name="Sign in")
    box, sheet = last.bounding_box(), card(app).bounding_box()
    middle = [box["x"] + box["width"] / 2, box["y"] + box["height"] / 2]
    assert middle[1] > sheet["y"], "the sheet is not in the way: nothing to check"
    assert app.js(
        "([x, y]) => document.elementFromPoint(x, y).closest('.mm-panel') !== null",
        middle,
    )
    app.hero.get_by_role("radio", name="Cinematic", exact=True).tap()
    expect(title(app)).to_have_text("Tap a key")  # no letter keys on a phone

    def above_the_sheet(target) -> None:
        for _ in range(60):  # the page scrolls there smoothly
            box, sheet = target.bounding_box(), card(app).bounding_box()
            if box["y"] >= 0 and box["y"] + box["height"] <= sheet["y"]:
                break
            app.page.wait_for_timeout(50)
        else:
            raise AssertionError(f"the part is at {box}, the sheet at {sheet}")
        frame_is_on(app, target)

    sheet = card(app).bounding_box()
    assert 740 - 20 < sheet["y"] + sheet["height"] <= 740
    above_the_sheet(app.key("C4"))
    app.key("C4").tap()
    expect(title(app)).to_have_text("Follow the numbers")
    expect(card(app)).to_contain_text("Tap a numbered key.")
    above_the_sheet(app.kb.locator(".key .next-number").first)
    app.kb.locator(".key.next").first.tap()
    expect(title(app)).to_have_text("Record it")
    above_the_sheet(recorder(app, "Record"))
    assert app.js("document.documentElement.scrollWidth - innerWidth") <= 0
    # The Shape panel is in its own place here, and in use.
    expect(app.shape).to_be_visible()
    assert app.errors == []


MOVING = """() => document.getAnimations()
  .filter((a) => a.effect.target.closest(".tour-card, .tour-light"))
  .filter((a) => a.playState === "running")
  .map((a) => a.animationName ?? a.transitionProperty)"""


def test_the_pictures_move_for_under_five_seconds(first_visit):
    # WCAG 2.2.2: what starts moving by itself stops within five seconds.
    app = first_visit
    for heading in ["Press A", "Follow the numbers", "Record it"]:
        go_to(app, heading)
        app.page.wait_for_timeout(400)
        assert app.js(MOVING) != [], f"{heading} has no moving picture"
        app.page.wait_for_timeout(4800)
        assert app.js(MOVING) == [], heading


def test_less_motion_shows_each_picture_still(new_page, backend):
    app = App(new_page(tour=True, reduced_motion="reduce"), backend).open()
    frame_is_on(app, app.mood_button())
    for heading in ["Pick a feeling", "Press A", "Follow the numbers", "Record it"]:
        go_to(app, heading)
        app.page.wait_for_timeout(150)
        # The arrow may fade, which moves nothing.
        assert set(app.js(MOVING)) <= {"tour-fade"}, heading
        expect(card(app).locator(".tour-art")).to_be_visible()
    # What each picture rests on: a lit chord, not a dark piano.
    tour_button(app).click()
    go_to(app, "Press A")
    expect(card(app).locator(".art-lit").first).to_have_css("opacity", "1")
    assert app.errors == []


def test_blocked_storage_does_not_stop_the_tour(new_page, backend):
    page = new_page(tour=True)
    page.add_init_script(
        "Object.defineProperty(window, 'localStorage',"
        " { get() { throw new DOMException('blocked', 'SecurityError'); } })"
    )
    app = App(page, backend).open()
    expect(title(app)).to_have_text("Pick a feeling")
    card(app).get_by_role("button", name=re.compile("Skip")).click()
    expect(card(app)).to_have_count(0)
    assert app.errors == []
