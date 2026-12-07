"""Expressive mode: each mood's own scene over the whole page. It starts off; its
button (an icon beside the colour theme) turns it on and off, and this browser
remembers the choice. A note points to the button once, 20 seconds after the
player first clicks or presses a key.

The note's tests stop the page's clock (Playwright's page.clock), so 20 seconds
pass when the test says, not in real time."""

import re

from conftest import DEMOS, App
from playwright.sync_api import expect

MOODS = [
    "Dreamy",
    "Bright",
    "Hopeful",
    "Lo-fi",
    "Jazzy",
    "Dark",
    "Mysterious",
    "Tense",
    "Cinematic",
]

# The page's colour tokens, as rgb() or rgba() strings.
TOKENS = """() => {
  const root = getComputedStyle(document.documentElement);
  const probe = document.createElement("div");
  document.body.append(probe);
  const colours = {};
  for (const name of ["--bg", "--panel", "--ink", "--muted", "--accent", "--on-accent"]) {
    probe.style.color = root.getPropertyValue(name);
    colours[name] = getComputedStyle(probe).color;
  }
  probe.remove();
  return colours;
}"""


def button(app: App):
    return app.page.get_by_role("banner").get_by_role("button", name="Expressive mode")


def note(app: App):
    return app.page.get_by_role("dialog", name="Try expressive mode")


def is_on(app: App) -> bool:
    return app.js("'expressive' in document.documentElement.dataset")


def theme_radios(app: App):
    return app.page.get_by_role("radiogroup", name="Colour theme").get_by_role("radio")


def colour(text: str) -> tuple[list[float], float]:
    numbers = [float(n) for n in re.findall(r"[\d.]+", text)]
    return numbers[:3], (numbers[3] if len(numbers) > 3 else 1.0)


def luminance(rgb: list[float]) -> float:
    """WCAG's relative luminance."""

    def channel(value: float) -> float:
        value /= 255
        return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4

    red, green, blue = (channel(value) for value in rgb)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(a: list[float], b: list[float]) -> float:
    light, dark = sorted([luminance(a), luminance(b)], reverse=True)
    return (light + 0.05) / (dark + 0.05)


def with_clock(new_page, backend) -> App:
    """The app, which may offer expressive mode, with its clock stopped once it
    has loaded."""
    page = new_page(offer=True)
    page.clock.install()
    app = App(page, backend).open()
    page.clock.pause_at(page.evaluate("Date.now()") + 100)
    return app


def test_expressive_mode_starts_off_and_its_button_turns_it_on_and_off(
    new_page, backend
):
    app = App(new_page(), backend).open()
    expect(button(app)).to_have_attribute("aria-pressed", "false")
    assert not is_on(app)
    plain = app.js("getComputedStyle(document.body).backgroundImage")

    button(app).click()
    expect(button(app)).to_have_attribute("aria-pressed", "true")
    assert is_on(app)
    assert app.js("getComputedStyle(document.body).backgroundImage") != plain
    # It sets the colours, so the theme's choice waits until it is off.
    for radio in theme_radios(app).all():
        expect(radio).to_be_disabled()

    app.page.reload()  # this browser remembers it
    expect(button(app)).to_have_attribute("aria-pressed", "true")
    assert is_on(app)

    button(app).click()
    expect(button(app)).to_have_attribute("aria-pressed", "false")
    assert not is_on(app)
    expect(theme_radios(app).first).to_be_enabled()
    app.page.reload()
    expect(button(app)).to_have_attribute("aria-pressed", "false")
    assert app.errors == []


def test_each_mood_has_a_scene_of_its_own_with_readable_text(new_page, backend):
    app = App(new_page(), backend).open()
    button(app).click()
    scenes = set()
    for mood in MOODS:
        app.choose_mood(mood)
        scene = app.js("getComputedStyle(document.body).backgroundImage")
        assert scene != "none", f"{mood} has no scene"
        scenes.add(scene)
        tokens = {name: colour(value) for name, value in app.js(TOKENS).items()}
        # A panel is tinted glass: its colour over the scene's ground.
        (glass, alpha), (ground, _) = tokens["--panel"], tokens["--bg"]
        panel = [g * alpha + b * (1 - alpha) for g, b in zip(glass, ground)]
        ink, muted = tokens["--ink"][0], tokens["--muted"][0]
        accent, on_accent = tokens["--accent"][0], tokens["--on-accent"][0]
        assert luminance(ground) < 0.02, f"{mood}'s ground isn't dark"
        assert contrast(ink, panel) >= 7, mood
        assert contrast(muted, panel) >= 4.5, mood
        assert contrast(accent, panel) >= 4.5, mood
        assert contrast(on_accent, accent) >= 4.5, mood
    assert len(scenes) == 9  # no two moods share a scene
    assert app.errors == []


def test_a_note_points_to_the_button_20_seconds_after_the_first_click(
    new_page, backend
):
    app = with_clock(new_page, backend)
    # Not before the player has done anything.
    app.page.clock.run_for(60_000)
    expect(note(app)).to_have_count(0)

    app.focus_page()
    app.page.clock.run_for(19_000)
    expect(note(app)).to_have_count(0)
    app.page.clock.run_for(1_500)
    expect(note(app)).to_be_visible()
    expect(app.page.locator(".expressive [role=status]")).to_contain_text(
        "Its button is at the top"
    )
    # It points at the button, just under it.
    point = note(app).bounding_box()
    under = button(app).bounding_box()
    assert under["y"] + under["height"] < point["y"] < under["y"] + under["height"] + 30
    # It doesn't take the focus: the letter keys still play the piano.
    assert app.js("document.activeElement === document.body")
    app.press("a")
    assert app.notes_started() > 0

    note(app).get_by_role("button", name="No thanks").click()
    expect(note(app)).to_have_count(0)
    assert not is_on(app)

    # Once only: not after a reload either.
    app.page.reload()
    expect(app.tickets).to_have_count(len(DEMOS))
    app.focus_page()
    app.page.clock.run_for(60_000)
    expect(note(app)).to_have_count(0)
    assert app.errors == []


def test_turn_it_on_from_the_note(new_page, backend):
    app = with_clock(new_page, backend)
    app.focus_page()
    app.page.clock.run_for(20_500)
    note(app).get_by_role("button", name="Turn it on").click()
    expect(note(app)).to_have_count(0)
    expect(button(app)).to_have_attribute("aria-pressed", "true")
    assert is_on(app)


def test_no_note_for_a_player_who_found_the_button(new_page, backend):
    app = with_clock(new_page, backend)
    button(app).click()  # on
    button(app).click()  # and off again
    app.focus_page()
    app.page.clock.run_for(60_000)
    expect(note(app)).to_have_count(0)
