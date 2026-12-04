"""Ask AI: a feeling in words fills the add form. A real browser, the real frontend
and the real backend; the real AI service (with its fake model) where a test asks
for `ai_service`. Odd replies are made with page.route(), as in test_states.py."""

import json

from conftest import App, signed_in
from playwright.sync_api import expect

ASK = "**/presets/suggest"
DESCRIPTION = "rainy night, a bit sad"
# What the backend's POST /presets/suggest returns when a real model answers.
RAINY = {
    "name": "Rainy night",
    "mode": "dreamy",
    "key": "D",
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


def ask(app: App, description: str = DESCRIPTION) -> None:
    app.add.get_by_label("Describe a feeling").fill(description)
    app.add.get_by_role("button", name="Ask AI").click()


def problem(app: App):
    return app.add.locator(".ask-ai [role=alert]")


def test_a_suggestion_fills_the_add_form_and_saves_nothing(app, ai_service):
    ask(app)
    # TestModel's answer: the smallest preset that passes every check.
    expect(app.notice).to_have_text(
        "Suggested a (dreamy, C). It is on the keyboard; click Add preset to keep it."
    )
    expect(app.field(app.add, "Name")).to_have_value("a")
    expect(app.field(app.add, "Density")).to_have_value("1")
    expect(app.field(app.add, "Ring (s)")).to_have_value("0.5")
    expect(app.field(app.add, "Sustain pedal")).not_to_be_checked()
    # The radar says its dashed outline is now the AI's suggestion.
    expect(app.add.get_by_role("group", name="Sound shape")).to_have_accessible_name(
        "Sound shape. Dashed outline: AI suggestion."
    )
    expect(app.kb.get_by_text("Playing: a (dreamy, C), not saved yet")).to_be_visible()
    assert len(app.backend.presets()) == 3  # nothing saved yet
    assert app.backend.requests('POST /presets/suggest HTTP/1.1" 200')

    app.add.get_by_role("button", name="Add preset").click()
    expect(app.notice).to_have_text("Added a.")
    expect(app.items).to_have_count(4)
    # The add form starts again from the backend's defaults.
    expect(app.field(app.add, "Name")).to_have_value("")
    expect(app.add.get_by_role("group", name="Sound shape")).to_have_accessible_name(
        "Sound shape. Dashed outline: Starting values."
    )


def test_with_the_ai_service_stopped_the_page_says_so_and_still_works(app):
    # Nothing answers on the AI service's port, so the backend's call is refused.
    ask(app)
    expect(problem(app)).to_have_text(UNAVAILABLE, timeout=5_000)  # at once
    assert app.backend.requests('POST /presets/suggest HTTP/1.1" 503')
    expect(app.add.get_by_label("Describe a feeling")).to_have_value(DESCRIPTION)
    expect(app.add.get_by_role("button", name="Ask AI")).to_be_enabled()
    # Everything else still works: the list, the keyboard, adding by hand.
    expect(app.items).to_have_count(3)
    app.fill(app.add, "Name", "By hand")
    app.add.get_by_role("button", name="Add preset").click()
    expect(app.notice).to_have_text("Added By hand.")


def test_asking_shows_a_spinner_and_sends_one_request(app):
    held = []
    app.page.route(ASK, lambda route: held.append(route))
    app.add.get_by_label("Describe a feeling").fill(DESCRIPTION)
    # Three clicks in the same instant, before the button can turn grey.
    app.add.get_by_role("button", name="Ask AI").evaluate(
        "b => { b.click(); b.click(); b.click(); }"
    )
    button = app.add.get_by_role("button", name="Asking the AI…")
    expect(button).to_be_disabled()
    expect(button.locator(".spinner")).to_be_visible()
    app.page.wait_for_timeout(300)
    assert len(held) == 1
    assert json.loads(held[0].request.post_data) == {"description": DESCRIPTION}
    held[0].fulfill(json=RAINY)
    expect(app.field(app.add, "Name")).to_have_value("Rainy night")
    expect(app.add.get_by_role("button", name="Ask AI")).to_be_enabled()
    assert len(held) == 1


def test_a_ring_with_more_decimals_than_the_form_is_rounded_and_saves(app):
    app.page.route(ASK, lambda route: route.fulfill(json={**RAINY, "ring_s": 2.37}))
    ask(app)
    # The field steps by 0.1: 2.37 would make the browser refuse to save.
    expect(app.field(app.add, "Ring (s)")).to_have_value("2.4")
    app.add.get_by_role("button", name="Add preset").click()
    expect(app.notice).to_have_text("Added Rainy night.")
    assert app.backend.presets()[-1]["ring_s"] == 2.4


def answer(status: int, body):
    return lambda route: route.fulfill(status=status, json=body)


def test_each_bad_answer_is_said_in_words_and_the_form_is_kept(app):
    app.fill(app.add, "Name", "Half typed")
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
    # Nothing replaced what the user had typed.
    expect(app.field(app.add, "Name")).to_have_value("Half typed")
    expect(app.add.get_by_label("Describe a feeling")).to_have_value(DESCRIPTION)
    # And the next good answer clears the message.
    app.page.route(ASK, lambda route: route.fulfill(json=RAINY))
    ask(app)
    expect(app.field(app.add, "Name")).to_have_value("Rainy night")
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
        "backend/) and reload this page."
    )


def test_only_spaces_are_not_sent(app):
    sent = []
    app.page.route(ASK, lambda route: sent.append(route))
    ask(app, "   ")
    expect(problem(app)).to_have_text(
        'Describe a feeling first, for example "rainy night, a bit sad".'
    )
    ask(app, "")  # the browser's own "required" stops this one
    app.page.wait_for_timeout(300)
    assert sent == []


def test_typing_a_description_plays_no_notes(app):
    before = app.osc_count()
    box = app.add.get_by_label("Describe a feeling")
    box.click()
    app.page.keyboard.type("asdf")  # the letter keys of the keyboard
    expect(box).to_have_value("asdf")
    assert app.osc_count() == before
    app.focus_page()
    app.press("a")  # outside the box, the same key plays
    app.page.wait_for_timeout(200)
    assert app.osc_count() > before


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
