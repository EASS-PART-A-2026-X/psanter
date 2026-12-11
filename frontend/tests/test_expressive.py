"""Expressive mode: each mood's own scene over the whole page. It starts off; its
button (an icon beside the colour theme) turns it on and off, and this browser
remembers the choice. On a mood change one scene turns into the next. A note points to the button once, 20 seconds after the
player first clicks or presses a key.

The note's tests stop the page's clock (Playwright's page.clock), so 20 seconds
pass when the test says, not in real time."""

import re

import pytest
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


# The scene behind the page: its lights, and the pattern that is on.
SCENE = """() => {
  const look = (selector) => {
    const style = getComputedStyle(document.querySelector(selector));
    return [style.transform, style.color, style.opacity, style.backgroundImage];
  };
  return [".light-1", ".light-2", ".light-3", ".pattern.on"].map(look);
}"""

# Stop the mood change that is under way exactly half way through, or finish it.
HALF_WAY = """() => {
  for (const change of document.getAnimations()) {
    if (!(change instanceof CSSTransition)) continue;
    change.pause();
    change.currentTime = change.effect.getComputedTiming().endTime / 2;
  }
}"""
FINISH = """() => {
  for (const change of document.getAnimations())
    if (change instanceof CSSTransition) change.finish();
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
    expect(app.page.locator(".scene")).to_be_visible()
    # It sets the colours, so the theme's choice waits until it is off.
    for radio in theme_radios(app).all():
        expect(radio).to_be_disabled()

    app.page.reload()  # this browser remembers it
    expect(button(app)).to_have_attribute("aria-pressed", "true")
    assert is_on(app)

    button(app).click()
    expect(button(app)).to_have_attribute("aria-pressed", "false")
    assert not is_on(app)
    expect(app.page.locator(".scene")).to_be_hidden()
    expect(theme_radios(app).first).to_be_enabled()
    app.page.reload()
    expect(button(app)).to_have_attribute("aria-pressed", "false")
    assert app.errors == []


def test_each_mood_has_a_scene_of_its_own_with_readable_text(new_page, backend):
    # With less motion, a scene is there at once: no need to wait for it.
    app = App(new_page(reduced_motion="reduce"), backend).open()
    button(app).click()
    scenes = set()
    for mood in MOODS:
        app.choose_mood(mood)
        scene = app.js(SCENE)
        lit = [colour(look[1])[1] for look in scene[:3]]
        assert max(lit) > 0, f"{mood} has no light"
        scenes.add(str(scene))
        tokens = {name: colour(value) for name, value in app.js(TOKENS).items()}
        ink, muted = tokens["--ink"][0], tokens["--muted"][0]
        accent, on_accent = tokens["--accent"][0], tokens["--on-accent"][0]
        # A panel is partly see-through. The lightest one is the next step's, whose
        # frame is the mood's colour in full: text has the least contrast there.
        veil, alpha = tokens["--panel"]
        panel = [v * alpha + a * (1 - alpha) for v, a in zip(veil, accent)]
        assert luminance(tokens["--bg"][0]) < 0.02, f"{mood}'s ground isn't dark"
        assert contrast(ink, panel) >= 7, mood
        assert contrast(muted, panel) >= 4.5, mood
        assert contrast(accent, panel) >= 4.5, mood
        assert contrast(on_accent, accent) >= 4.5, mood
    assert len(scenes) == 9  # no two moods share a scene
    # A blur behind a panel left a line across it whenever part of the page was
    # drawn again (only in a real window, so no screenshot here can show it).
    panels = app.page.locator(".plate > .in")
    blurs = panels.evaluate_all(
        "all => all.map(e => getComputedStyle(e).backdropFilter)"
    )
    assert set(blurs) == {"none"}
    assert app.errors == []


def test_one_mood_turns_into_the_next(new_page, backend):
    app = App(new_page(), backend).open()
    button(app).click()
    app.js(FINISH)
    # So slow that the change is still under way when the test stops it.
    app.page.add_style_tag(
        content="html, .light, .pattern { transition-duration: 60s !important }"
    )
    tokens_before, scene_before = app.js(TOKENS), app.js(SCENE)
    app.choose_mood("Jazzy")
    app.js(HALF_WAY)
    tokens, scene = app.js(TOKENS), app.js(SCENE)
    name = app.page.locator(".mm-trigger")
    expect(name).to_contain_text("Jazzy")  # what it says changes at once
    # Text stays readable on the way.
    (veil, alpha), (accent, _) = colour(tokens["--panel"]), colour(tokens["--accent"])
    panel = [v * alpha + a * (1 - alpha) for v, a in zip(veil, accent)]
    assert contrast(colour(tokens["--ink"])[0], panel) >= 7
    assert contrast(colour(tokens["--muted"])[0], panel) >= 4.5
    # The next step's plate keeps up with the page's colour, and never trails it.
    frame, full = app.js("""() => {
      const probe = document.createElement("div");
      probe.style.backgroundColor = "color-mix(in oklab, var(--accent), var(--accent))";
      document.body.append(probe);
      const colours = [document.querySelector(".plate.lit"), probe].map(
        (element) => getComputedStyle(element).backgroundColor);
      probe.remove();
      return colours;
    }""")
    assert colour(frame)[0] == pytest.approx(colour(full)[0], abs=0.01)

    app.js(FINISH)
    tokens_after, scene_after = app.js(TOKENS), app.js(SCENE)
    for token in ("--bg", "--panel", "--accent"):
        ends = zip(colour(tokens_before[token])[0], colour(tokens_after[token])[0])
        for (start, end), now in zip(ends, colour(tokens[token])[0]):
            assert min(start, end) <= now <= max(start, end)
        assert tokens[token] not in (tokens_before[token], tokens_after[token])
    for light in range(3):  # on its way from one place to the other
        assert scene[light][0] not in (scene_before[light][0], scene_after[light][0])
    assert 0 < float(scene[3][2]) < 1  # the dots are fading in
    expect(app.page.locator(".title-box")).to_have_count(1)  # the old name is gone
    assert app.errors == []


def test_with_less_motion_the_scene_changes_at_once(new_page, backend):
    app = App(new_page(reduced_motion="reduce"), backend).open()
    button(app).click()
    app.choose_mood("Jazzy")
    assert app.page.locator(".title-box").count() == 1
    assert not app.js(
        "document.getAnimations().some((change) => change instanceof CSSTransition)"
    )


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
