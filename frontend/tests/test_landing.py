"""The landing page at /: the offer, a keyboard that plays the chosen mood's chords
by itself (from the real backend's chord map, without a sound) and points a
visitor who tries its keys to Start playing, Ask AI examples that change by
themselves, an account window, and the ways into the app at /play/.

Some tests stop the page's clock (Playwright's page.clock): the keyboard's and the
examples' timers then run only when the test moves the clock on, so they don't
wait in real time and every run sees the same thing."""

import math
import re
from urllib.parse import urlsplit

import pytest
from conftest import ACCOUNT_BUTTON, DEMOS, PLAY, URL, signed_in
from playwright.sync_api import expect

KEYBOARD = re.compile("^A keyboard, ")

# Counts the chords the landing keyboard has played: each new one puts a new
# readout on the page. The count is kept on <html>, where expect() can wait for it.
COUNT_CHORDS = """
let chords = 0;
new MutationObserver((changes) => {
  for (const change of changes)
    for (const node of change.addedNodes)
      if (node.nodeType === 1 && node.matches(".readout .now"))
        document.documentElement.dataset.testChords = ++chords;
}).observe(document, { childList: true, subtree: true });
"""

# How many of the effects canvas's pixels have anything drawn on them.
INKED = """() => {
  const canvas = document.querySelector(".show-canvas");
  const { data } = canvas.getContext("2d").getImageData(0, 0, canvas.width, canvas.height);
  let inked = 0;
  for (let i = 3; i < data.length; i += 4) if (data[i]) inked++;
  return inked;
}"""


# Where each arrow to Start playing starts and ends, in the window's px.
ARROW_LINES = """() => [...document.querySelectorAll(".l-arrows .l-arrow")].map((path) => {
  const sheet = path.ownerSVGElement.getBoundingClientRect();
  const start = path.getPointAtLength(0);
  const end = path.getPointAtLength(path.getTotalLength());
  return {
    start: [sheet.x + start.x, sheet.y + start.y],
    end: [sheet.x + end.x, sheet.y + end.y],
  };
})"""
MOVING = "(element) => element.getAnimations({ subtree: true }).length"


def landing(new_page, size=None, clock=False, still=False):
    """The landing page, with its chords in. clock: stop the page's clock once it
    has loaded. still: the visitor asked for less motion."""
    page = new_page()
    if size:
        page.set_viewport_size(size)
    if still:
        page.emulate_media(reduced_motion="reduce")
    if clock:
        page.clock.install()
    page.add_init_script(COUNT_CHORDS)
    page.goto(URL)
    expect(page.get_by_role("img", name=KEYBOARD)).to_be_visible()
    if clock:
        page.clock.pause_at(page.evaluate("Date.now()") + 100)
    return page


def expect_chords(page, count: int) -> None:
    expect(page.locator("html")).to_have_attribute("data-test-chords", str(count))


def play_until(page, chords: int, seconds: float = 5) -> None:
    """Moves the stopped clock on a tenth of a second at a time, until the
    keyboard has played `chords` chords: so the test sees each one as it lands."""
    for _ in range(int(seconds * 10)):
        if page.locator("html").get_attribute("data-test-chords") == str(chords):
            return
        page.clock.run_for(100)
    expect_chords(page, chords)


def keys_marked(page, mark: str) -> list[int]:
    """Which keys, counted from the left, have the class `mark` ("pressed", "next")."""
    return page.eval_on_selector_all(
        ".keys .key",
        f"keys => keys.flatMap((key, i) => key.classList.contains('{mark}') ? [i] : [])",
    )


def test_the_landing_page_says_what_psanter_does_and_links_to_the_app(
    new_page, backend
):
    page = landing(new_page)
    expect(page).to_have_title("Psanter: play a feeling")
    expect(page.get_by_role("heading", level=1)).to_have_text(
        "Play a feeling. One key, a whole chord."
    )
    start = page.get_by_role("link", name="Start playing")
    expect(start).to_have_count(2)  # at the top, and again at the end
    for link in start.all():
        expect(link).to_have_attribute("href", "/play/")
    # The account opens in a window on this page, not in the app.
    expect(page.get_by_role("button", name="Create an account")).to_have_count(2)
    expect(
        page.get_by_role("banner").get_by_role("button", name="Sign in")
    ).to_be_visible()


def test_the_keyboard_plays_the_moods_chords_by_itself_without_a_sound(
    new_page, backend
):
    page = landing(new_page, clock=True)
    keyboard = page.get_by_role(
        "img",
        name="A keyboard, C4 to C6, playing D Lydian chords by itself, without sound",
    )
    expect(keyboard.locator(".key")).to_have_count(25)  # two octaves, C to C
    # Nothing on it to press: playing is for the app. Its only button is Pause.
    expect(page.locator(".l-play").get_by_role("button")).to_have_count(1)

    # First the mood's home chord, D in dreamy, with its good next chords
    # numbered 1 to 3 on their keys.
    play_until(page, 1)
    expect(page.locator(".readout")).to_have_text(
        re.compile(r"home\s*I\s*D4 F#4 A4 E5", re.IGNORECASE)
    )
    marked = keys_marked(page, "next")
    assert len(marked) == 3
    # Then one of those three, by itself.
    play_until(page, 2)
    assert keys_marked(page, "pressed")[0] in marked

    # Not a sound: the page never even starts the browser's audio.
    assert page.evaluate("window.__audio.contexts.length") == 0
    # A screen reader hears the keyboard's name, not a new chord every 2 s.
    expect(page.locator(".l-play .kb-say")).to_have_attribute("aria-hidden", "true")


def test_pause_stops_the_keyboard_and_resume_starts_it_again(new_page, backend):
    page = landing(new_page, clock=True)
    play_until(page, 1)

    page.get_by_role("button", name="Pause the keyboard").click()
    page.clock.run_for(20_000)
    page.wait_for_timeout(200)  # time for a chord to show, if one had come
    expect_chords(page, 1)

    page.get_by_role("button", name="Resume the keyboard").click()
    play_until(page, 2, seconds=1)  # 0.3 s after the keyboard is back


def test_the_keyboard_waits_while_it_is_out_of_sight(new_page, backend):
    page = landing(new_page, clock=True)
    play_until(page, 1)

    page.get_by_role("contentinfo").scroll_into_view_if_needed()
    page.wait_for_timeout(200)  # the browser says the keys are out of sight
    page.clock.run_for(20_000)
    page.wait_for_timeout(200)
    expect_chords(page, 1)

    page.evaluate("scrollTo(0, 0)")
    page.wait_for_timeout(200)
    play_until(page, 2, seconds=1)  # 0.3 s after the keyboard is back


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
    expect(page.get_by_role("img", name=KEYBOARD)).to_have_accessible_name(
        re.compile("playing D Harmonic minor chords")
    )
    # The walk starts again from tense's own home chord.
    expect(page.locator(".readout")).to_contain_text("D4 F4 A4 C#5")


def test_every_mood_has_an_effect_of_its_own(new_page, backend):
    """effects.ts, straight from Vite: each mood's specks for the same chord, drawn
    on a canvas of the test's own."""
    page = landing(new_page)
    moods = page.evaluate(
        """async () => {
          const { EFFECTS, step, draw } = await import("/src/landing/effects.ts");
          const hit = { keys: [100, 160, 220], top: 200, bottom: 400, keyWidth: 50, width: 600 };
          const moods = {};
          for (const [mood, effect] of Object.entries(EFFECTS)) {
            const specks = effect.burst(hit);
            const canvas = document.createElement("canvas");
            canvas.width = 600;
            canvas.height = 500;
            const ctx = canvas.getContext("2d");
            for (const speck of specks) {
              step(speck, effect, 0.3);
              draw(ctx, speck, [200, 40, 40]);
            }
            const { data } = ctx.getImageData(0, 0, 600, 500);
            let inked = 0;
            for (let i = 3; i < data.length; i += 4) if (data[i]) inked++;
            moods[mood] = {
              look: [...new Set(specks.map((speck) => speck.shape))].sort().join(" ")
                + " " + JSON.stringify(effect.move ?? null),
              every: effect.every,
              inked,
            };
          }
          return moods;
        }"""
    )
    assert len(moods) == 9
    for mood, effect in moods.items():
        assert effect["inked"] > 500, f"{mood} draws next to nothing"
        low, high = effect["every"]
        assert 500 <= low < high <= 4000, f"{mood}'s chords come too fast or too slow"
    # No two moods look alike: their specks or their move differ.
    assert len({effect["look"] for effect in moods.values()}) == 9


def test_each_chord_lights_the_keys_unless_the_visitor_asks_for_less_motion(
    new_page, backend
):
    page = landing(new_page)
    page.wait_for_function(f"({INKED})() > 0", timeout=5000)

    still = landing(new_page, still=True)
    expect_chords(still, 2)
    assert still.evaluate(INKED) == 0
    # The example is there whole at once, not typed a letter at a time.
    expect(still.locator(".l-caret")).to_have_count(0)
    expect(still.locator(".l-said [aria-hidden]")).to_have_text(
        still.locator(".l-said .sr-only").inner_text()
    )


def test_the_example_types_itself_then_another_takes_its_place(new_page, backend):
    page = landing(new_page, clock=True)
    asked = []  # any request to Ask AI
    page.on(
        "request",
        lambda request: "/presets/suggest" in request.url and asked.append(request),
    )
    slip = page.get_by_role("figure", name="An example")
    said = slip.locator(".l-said .sr-only")  # the whole description, for screen readers
    typed = slip.locator(".l-said [aria-hidden]")  # what the eye sees so far
    first = said.inner_text()
    expect(slip.locator(".l-answer")).not_to_have_class(re.compile("shown"))

    page.clock.run_for(2000)  # a letter every 28 ms
    expect(typed).to_have_text(first)
    expect(slip.locator(".l-answer")).to_have_class(re.compile("shown"))
    expect(slip.get_by_role("definition").first).to_be_visible()

    # A finished example stays 4.5 s, counted from when the mouse leaves it (the
    # mouse on it holds it), so the test knows when the 4.5 s started.
    slip.hover()
    page.mouse.move(0, 0)
    page.clock.run_for(4300)
    expect(said).to_have_text(first)
    page.clock.run_for(400)
    expect(said).not_to_have_text(first)
    # Written by hand: the examples never ask the AI service, so they cost nothing.
    assert asked == []


def test_pause_or_the_mouse_on_it_holds_the_example(new_page, backend):
    page = landing(new_page, clock=True)
    slip = page.get_by_role("figure", name="An example")
    said = slip.locator(".l-said .sr-only")
    first = said.inner_text()

    slip.get_by_role("button", name="Pause the examples").click()
    page.mouse.move(0, 0)  # only the Pause button holds it now
    page.clock.run_for(20_000)
    expect(said).to_have_text(first)

    slip.get_by_role("button", name="Resume the examples").click()
    # The mouse is still on it, after the click: it waits until the mouse leaves.
    page.clock.run_for(20_000)
    expect(said).to_have_text(first)
    page.mouse.move(0, 0)
    page.clock.run_for(7000)
    expect(said).not_to_have_text(first)


def test_a_press_on_the_keys_draws_arrows_to_start_playing(new_page, backend):
    page = landing(new_page, clock=True)
    start = page.get_by_role("link", name="Start playing").first
    button = start.bounding_box()
    keys = page.get_by_role("img", name=KEYBOARD).bounding_box()
    pressed = (keys["x"] + keys["width"] * 0.2, keys["y"] + keys["height"] * 0.7)
    page.mouse.click(*pressed)

    arrows = page.evaluate(ARROW_LINES)
    assert len(arrows) == 3
    for arrow in arrows:
        # From the press, to just under Start playing, across its width.
        assert math.dist(arrow["start"], pressed) <= 12
        x, y = arrow["end"]
        assert button["x"] <= x <= button["x"] + button["width"]
        assert 0 < y - (button["y"] + button["height"]) <= 12
    assert page.locator(".l-arrows").evaluate(MOVING) > 0  # drawn in like a pen
    expect(page.get_by_role("status").filter(has_text="Start")).to_have_text(
        "To play the keys yourself, use Start playing."
    )
    # The keys still play nothing, and the page stays.
    assert page.evaluate("window.__audio.contexts.length") == 0
    expect(page).to_have_url(f"{URL}/")

    # Start playing answers when the arrows reach it; then they go.
    page.clock.run_for(800)
    expect(start).to_have_class(re.compile("l-called"))
    page.clock.run_for(2000)
    expect(page.locator(".l-arrows .l-arrow")).to_have_count(0)
    expect(start).not_to_have_class(re.compile("l-called"))


def test_the_apps_letter_keys_draw_arrows_from_their_own_key(new_page, backend):
    page = landing(new_page, clock=True)
    arrows = page.locator(".l-arrows .l-arrow")
    page.keyboard.press("l")  # D5 in the app, at its first octave, as on these keys
    expect(arrows).to_have_count(3)
    d5 = page.locator(".keys .key").nth(14).bounding_box()  # C4 is the first
    for arrow in page.evaluate(ARROW_LINES):
        assert d5["x"] <= arrow["start"][0] <= d5["x"] + d5["width"]
    page.clock.run_for(3000)
    expect(arrows).to_have_count(0)

    # A shortcut isn't a try at the keys, and typing in the account window is
    # only typing.
    page.keyboard.press("Control+l")
    page.get_by_role("button", name="Create an account").first.click()
    page.get_by_role("dialog").get_by_label("Username").press_sequentially("alas")
    expect(arrows).to_have_count(0)


def test_with_less_motion_the_arrows_appear_whole(new_page, backend):
    page = landing(new_page, still=True)
    page.get_by_role("img", name=KEYBOARD).click()
    expect(page.locator(".l-arrows .l-arrow")).to_have_count(3)
    assert page.locator(".l-arrows").evaluate(MOVING) == 0


def test_start_playing_stands_out_and_moves_when_the_mouse_is_on_it(new_page, backend):
    page = landing(new_page)
    start = page.get_by_role("link", name="Start playing").first
    other = page.get_by_role("button", name="Create an account").first
    assert start.bounding_box()["height"] > other.bounding_box()["height"]
    arrow = start.locator(".l-go svg")
    expect(arrow).to_have_css("animation-name", "none")
    start.hover()
    # It lifts off its shadow, and its arrow shoots through.
    expect(start).to_have_css("translate", "-3px -3px")
    expect(arrow).to_have_css("animation-name", "l-go")

    still = landing(new_page, still=True)
    start = still.get_by_role("link", name="Start playing").first
    start.hover()
    expect(start.locator(".l-go svg")).to_have_css("animation-name", "none")


def test_create_an_account_in_a_window_on_the_landing_page(new_page, backend):
    page = landing(new_page)
    opener = page.get_by_role("button", name="Create an account").first
    opener.click()
    window = page.get_by_role("dialog", name="Create an account")
    expect(window).to_be_visible()
    expect(window.get_by_label("Username")).to_be_focused()
    expect(page).to_have_url(f"{URL}/")  # still on the landing page

    # Escape closes it, and the focus goes back to the button that opened it.
    page.keyboard.press("Escape")
    expect(window).to_be_hidden()
    expect(opener).to_be_focused()
    # So do the close button, and a click on the dimmed page around it.
    opener.click()
    window.get_by_role("button", name="Close").click()
    expect(window).to_be_hidden()
    opener.click()
    page.mouse.click(5, 5)
    expect(window).to_be_hidden()

    opener.click()
    window.get_by_label("Username").fill("newbie")
    window.get_by_label("Password").fill("newbie-password")
    window.get_by_role("button", name="Create account").click()
    # Into the app, signed in.
    expect(page).to_have_url(PLAY)
    expect(
        page.get_by_role("banner").get_by_role("button", name=ACCOUNT_BUTTON)
    ).to_have_accessible_name("Account: newbie")


def test_sign_in_in_a_window_on_the_landing_page(new_page, backend):
    backend.sign_up("tester", "tester-password")
    page = landing(new_page)
    page.get_by_role("banner").get_by_role("button", name="Sign in").click()
    window = page.get_by_role("dialog", name="Sign in")
    expect(window).to_be_visible()

    # A wrong password is said in the window, which stays open.
    window.get_by_label("Username").fill("tester")
    window.get_by_label("Password").fill("not-the-password")
    window.get_by_role("button", name="Sign in").click()
    expect(window.get_by_role("alert")).to_have_text("Wrong username or password.")
    expect(page).to_have_url(f"{URL}/")

    window.get_by_label("Password").fill("tester-password")
    window.get_by_role("button", name="Sign in").click()
    expect(page).to_have_url(PLAY)
    expect(
        page.get_by_role("banner").get_by_role("button", name=ACCOUNT_BUTTON)
    ).to_have_accessible_name("Account: tester")


def test_a_signed_in_visitor_goes_straight_to_their_presets(new_page, backend):
    page = signed_in(new_page(), backend)
    page.goto(URL)
    expect(page.get_by_role("link", name="My presets")).to_have_attribute(
        "href", "/play/"
    )
    expect(page.get_by_role("button", name="Sign in")).to_have_count(0)
    expect(page.get_by_role("button", name="Create an account")).to_have_count(0)


def test_start_playing_opens_the_app_as_a_guest(new_page, backend):
    page = landing(new_page)
    page.get_by_role("link", name="Start playing").first.click()
    expect(page).to_have_url(PLAY)
    expect(page.locator(".ticket")).to_have_count(len(DEMOS))  # the demo presets
    expect(page.get_by_role("region", name="Account")).to_have_count(0)


def test_the_apps_name_leads_back_to_the_landing_page(new_page, backend):
    page = new_page()
    page.goto(PLAY)
    expect(page.locator(".ticket")).to_have_count(len(DEMOS))
    page.get_by_role("banner").get_by_role("link", name="Psanter").click()
    expect(page).to_have_url(f"{URL}/")
    expect(page.get_by_role("img", name=KEYBOARD)).to_be_visible()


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
    expect(page.get_by_role("img", name=KEYBOARD)).to_be_visible()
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
    keyboard = page.get_by_role("img", name=re.compile("^A keyboard, C4 to C5,"))
    expect(keyboard.locator(".key")).to_have_count(13)
    assert page.evaluate("document.documentElement.scrollWidth") <= 390


@pytest.mark.parametrize("path", ["/", "/play/"])
def test_a_shared_link_has_a_banner(new_page, backend, path):
    # A chat such as Discord reads these tags when someone shares a link. It needs a
    # full address, so the tag names the live site; the same file has to be here.
    page = new_page()
    page.goto(f"{URL}{path}")

    def tag(name: str) -> str:
        found = page.locator(
            f'head > meta[property="{name}"], head > meta[name="{name}"]'
        )
        return found.get_attribute("content")

    banner = urlsplit(tag("og:image"))
    assert (banner.scheme, banner.netloc) == ("https", "psanter.duckdns.org")
    size = page.evaluate(
        """async (src) => {
          const image = new Image();
          image.src = src;
          await image.decode();
          return [image.naturalWidth, image.naturalHeight];
        }""",
        banner.path,
    )
    assert size == [int(tag("og:image:width")), int(tag("og:image:height"))]
    assert tag("og:image:alt")
    assert tag("twitter:card") == "summary_large_image"  # the big picture
