"""Ask AI: a feeling in words puts a sound on the table. It lives in the mood menu,
opened by "or describe a feeling". A real browser, the real frontend and the real
backend; the real AI service (with its fake model) where a test asks for
`ai_service`. Odd replies are made with page.route(), as in test_states.py."""

import json

from conftest import DEMOS, App, signed_in
from playwright.sync_api import expect

ASK = "**/presets/suggest"
DESCRIPTION = "rainy night, a bit sad"
# What the backend's POST /presets/suggest returns when a real model answers.
RAINY = {
    "name": "Rainy night",
    "mode": "jazzy",
    "key": "Bb",
    "density": 4,
    "spread": 2,
    "velocity": 60,
    "tone": 35,
    "space": 70,
    "strum_ms": 40,
    "attack_ms": 120,
    "ring_s": 6.0,
    "sustain_pedal": True,
}
UNAVAILABLE = (
    "The AI service is not available right now. Try again in a minute; "
    "everything else still works."
)
UNUSABLE = (
    "The AI answered with something Psanter can't use. Try again, or describe "
    "the feeling in other words."
)


def box(app: App):
    return app.hero.get_by_label("Describe a feeling")


def ask(app: App, description: str = DESCRIPTION) -> None:
    if not box(app).is_visible():
        app.hero.get_by_role("button", name="or describe a feeling").click()
    box(app).fill(description)
    app.hero.get_by_role("button", name="Ask AI").click()


def problem(app: App):
    """The AI's failure, in the menu while it is open, under the title after."""
    return app.hero.get_by_role("alert")


def test_a_suggestion_puts_its_sound_on_the_table_and_saves_nothing(app, ai_service):
    sound = app.kb.get_by_label("Sound", exact=True)
    layer = app.kb.get_by_label("Layer", exact=True)
    level = app.kb.get_by_role("slider", name="Layer level")
    # The classic is the piano on its own: another sound, and a layer at 40%.
    sound.select_option("harp")
    layer.select_option("strings")
    expect(level).to_have_value("40")
    ask(app)
    # TestModel's answer: the smallest preset that passes every check.
    expect(app.notice).to_have_text(
        "Suggested a (Dreamy, C). It's on the keyboard; press Save to keep it."
    )
    expect(app.mood_button()).to_have_attribute("aria-expanded", "false")
    expect(app.mood_button()).to_have_accessible_name("Mood: Dreamy")
    assert app.chosen_key() == "C"
    expect(app.name).to_have_value("a")
    expect(app.slider("density")).to_have_attribute("aria-valuenow", "1")
    expect(app.slider("ring")).to_have_attribute("aria-valuenow", "0.5")
    expect(app.pedal()).to_have_attribute("aria-pressed", "false")
    expect(app.origin).to_have_text("a · not saved")
    expect(app.tickets.locator("[aria-current]")).to_have_count(0)
    # The AI shapes the sound; what plays it stays as the player had it.
    expect(sound).to_have_value("harp")
    expect(layer).to_have_value("strings")
    expect(level).to_have_value("40")
    assert len(app.backend.presets()) == len(DEMOS)  # nothing saved yet
    assert app.backend.requests('POST /presets/suggest HTTP/1.1" 200')

    app.save.get_by_role("button", name="Save", exact=True).click()
    expect(app.notice).to_have_text("Added a.")
    [saved] = [p for p in app.backend.presets() if p["name"] == "a"]
    assert (saved["instrument"], saved["layer"], saved["layer_level"]) == (
        "harp",
        "strings",
        40,
    )
    expect(app.tickets).to_have_count(len(DEMOS) + 1)
    expect(app.origin).to_have_text("a")
    expect(app.ticket("a").locator(".preset-load")).to_have_attribute(
        "aria-current", "true"
    )


def test_with_the_ai_service_stopped_the_page_says_so_and_still_works(app):
    # Nothing answers on the AI service's port, so the backend's call is refused.
    ask(app)
    expect(problem(app)).to_have_text(UNAVAILABLE, timeout=5_000)  # at once
    assert app.backend.requests('POST /presets/suggest HTTP/1.1" 503')
    expect(box(app)).to_have_value(DESCRIPTION)
    expect(app.hero.get_by_role("button", name="Ask AI")).not_to_have_attribute(
        "aria-disabled", "true"
    )
    expect(app.origin).to_have_text("The classic")  # the sound is untouched
    # Everything else still works: the list, the keyboard, saving by hand.
    expect(app.tickets).to_have_count(len(DEMOS))
    app.name.fill("By hand")
    # The menu closes when the page is used, and the reason stays in sight.
    expect(problem(app)).to_have_text(UNAVAILABLE)
    app.save.get_by_role("button", name="Save as new").click()
    expect(app.notice).to_have_text("Added By hand.")


def test_asking_shows_the_wait_and_sends_one_request(app):
    held = []
    app.page.route(ASK, lambda route: held.append(route))
    app.hero.get_by_role("button", name="or describe a feeling").click()
    box(app).fill(DESCRIPTION)
    # Three clicks in the same instant, before the page can draw the wait.
    app.hero.get_by_role("button", name="Ask AI").evaluate(
        "b => { b.click(); b.click(); b.click(); }"
    )
    button = app.hero.get_by_role("button", name="Asking…")
    expect(button).to_have_attribute("aria-disabled", "true")
    expect(button.locator(".spinner")).to_be_visible()
    # The backend gives up within a minute (no new try after 27 s), so the page
    # promises no more than that.
    expect(app.hero.locator(".ai-wait span")).to_have_text(
        "Asking the AI… 0 s. This can take up to a minute."
    )
    app.page.wait_for_timeout(300)
    assert len(held) == 1
    assert json.loads(held[0].request.post_data) == {"description": DESCRIPTION}
    held[0].fulfill(json=RAINY)
    expect(app.name).to_have_value("Rainy night")
    expect(app.mood_button()).to_have_accessible_name("Mood: Jazzy")
    assert app.chosen_key() == "B♭"
    assert len(held) == 1


def test_stop_waiting_keeps_the_sound_and_ignores_the_late_answer(app):
    held = []
    app.page.route(ASK, lambda route: held.append(route))
    ask(app)
    app.hero.get_by_role("button", name="Stop waiting").click()
    expect(app.notice).to_have_text(
        "Stopped waiting. The AI may still finish on the server, "
        "but your sound stays as it was."
    )
    expect(app.hero.get_by_role("button", name="Ask AI")).to_be_visible()
    expect(box(app)).to_be_focused()
    held[0].fulfill(json=RAINY)  # the answer comes after all
    app.page.wait_for_timeout(300)
    expect(app.origin).to_have_text("The classic")
    expect(app.name).to_have_value("The classic")
    expect(app.mood_button()).to_have_accessible_name("Mood: Dreamy")


def test_a_ring_with_more_decimals_than_a_step_is_rounded_and_saves(app):
    app.page.route(ASK, lambda route: route.fulfill(json={**RAINY, "ring_s": 2.37}))
    ask(app)
    # Ring moves in steps of 0.1: 2.37 is put on the nearest one.
    expect(app.slider("ring")).to_have_attribute("aria-valuenow", "2.4")
    app.save.get_by_role("button", name="Save", exact=True).click()
    expect(app.notice).to_have_text("Added Rainy night.")
    assert app.backend.presets()[-1]["ring_s"] == 2.4


def answer(status: int, body):
    return lambda route: route.fulfill(status=status, json=body)


def test_each_bad_answer_is_said_in_words_and_the_sound_is_kept(app):
    app.name.fill("Half typed")
    for status, body, said in [
        (503, {"detail": "AI service unavailable"}, UNAVAILABLE),
        (502, {"detail": "AI service returned invalid output"}, UNUSABLE),
        (500, "Internal Server Error", "The backend failed (error 500)."),
        (200, {"name": "only a name"}, "did not answer like the Psanter backend"),
    ]:
        app.page.route(ASK, answer(status, body))
        ask(app)
        expect(problem(app)).to_contain_text(said)
        app.page.unroute(ASK)
    # Nothing replaced the sound or what the user had typed.
    expect(app.name).to_have_value("Half typed")
    expect(box(app)).to_have_value(DESCRIPTION)
    expect(app.mood_button()).to_have_accessible_name("Mood: Dreamy")
    # And the next good answer clears the message.
    app.page.route(ASK, lambda route: route.fulfill(json=RAINY))
    ask(app)
    expect(app.name).to_have_value("Rainy night")
    expect(problem(app)).to_have_count(0)


def test_a_proxy_error_page_is_not_blamed_on_the_ai(app):
    # A 502 from the backend is JSON and means the AI's answer was unusable. An HTML
    # 502 comes from a server in front of the backend (nginx in Docker).
    app.page.route(
        ASK,
        lambda route: route.fulfill(
            status=502, body="<html>Bad Gateway</html>", content_type="text/html"
        ),
    )
    ask(app)
    expect(problem(app)).to_have_text(
        "The backend is not answering (error 502). Start it (uv run fastapi dev in "
        "backend/), then try again."
    )


def test_an_empty_description_is_not_sent(app):
    sent = []
    app.page.route(ASK, lambda route: sent.append(route))
    for description in ["   ", ""]:
        ask(app, description)
        expect(problem(app)).to_have_text(
            'Describe a feeling first, for example "rainy night, a bit sad".'
        )
        expect(box(app)).to_be_focused()
    app.page.wait_for_timeout(300)
    assert sent == []


def test_try_an_example_fills_the_box(app):
    app.hero.get_by_role("button", name="or describe a feeling").click()
    example = app.hero.get_by_role("button", name="Try an example")
    example.click()
    expect(box(app)).to_have_value("rainy night, a bit sad")
    example.click()
    expect(box(app)).to_have_value("happy morning, dancing in the kitchen")
    expect(box(app)).to_be_focused()


def test_typing_a_description_plays_no_notes(app):
    before = app.notes_started()
    app.hero.get_by_role("button", name="or describe a feeling").click()
    box(app).click()
    app.page.keyboard.type("asdf")  # the letter keys of the keyboard
    expect(box(app)).to_have_value("asdf")
    assert app.notes_started() == before
    app.focus_page()
    app.press("a")  # outside the box, the same key plays
    app.page.wait_for_timeout(200)
    assert app.notes_started() > before


def test_a_guest_is_asked_to_sign_in_first(new_page, backend):
    app = App(new_page(), backend).open()
    app.hero.get_by_role("button", name="or describe a feeling").click()
    expect(app.hero.get_by_text("Sign in to ask the AI for a preset")).to_be_visible()
    expect(box(app)).to_have_count(0)
    app.hero.get_by_role("button", name="Sign in").click()
    expect(app.page.get_by_role("region", name="Account")).to_be_visible()


# Counts every wait the page asks the browser for, and makes them 1000 times
# shorter once window.__fast is set, so a 100-second wait takes 0.1 seconds.
SHORTER_WAITS = """
window.__waits = [];
window.__fast = false;
const timeout = AbortSignal.timeout.bind(AbortSignal);
AbortSignal.timeout = (ms) => {
  window.__waits.push(ms);
  return timeout(window.__fast ? ms / 1000 : ms);
};
"""


def test_the_page_waits_longer_than_the_backend_then_says_so(new_page, backend):
    page = new_page()
    page.add_init_script(SHORTER_WAITS)
    app = App(signed_in(page, backend), backend).open()
    page.route(ASK, lambda route: None)  # never answered
    app.js("window.__fast = true")
    ask(app)
    expect(problem(app)).to_have_text(
        "The backend did not answer in time. Nothing was saved; try again."
    )
    # 100 s: more than the backend's 30 s limit on the AI service, so normally the
    # backend answers first, with a 503 the page can explain.
    assert app.js("window.__waits.at(-1)") == 100_000
    assert app.errors == []
