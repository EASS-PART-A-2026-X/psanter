"""POST /presets/suggest, with the AI service faked by httpx.MockTransport: no
server, no network, no model."""

import json
import logging

import httpx
import pytest

from app.ai_client import TIMEOUT, AIClient, get_ai_client
from app.main import FRONTEND_ORIGIN, app

DESCRIPTION = "rainy night, a bit sad"
# What the AI service's POST /suggest returns: the same preset as its own tests.
GOOD = {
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
UNAVAILABLE = {"detail": "AI service unavailable"}
INVALID = {"detail": "AI service returned invalid output"}


@pytest.fixture(autouse=True)
def waits(monkeypatch):
    """tenacity waits between attempts. Record each wait instead of sleeping, so
    the tests stay fast and can check the backoff itself."""
    waited: list[float] = []
    monkeypatch.setattr(AIClient._post_suggest.retry, "sleep", waited.append)
    return waited


@pytest.fixture
def fake_ai(client):
    """fake_ai(handler) sends the backend's AI service calls to handler(request),
    and returns the list of requests it received."""
    calls: list[httpx.Request] = []

    def install(handler):
        def recording(request: httpx.Request) -> httpx.Response:
            calls.append(request)
            return handler(request)

        ai = AIClient("http://ai-service", transport=httpx.MockTransport(recording))
        app.dependency_overrides[get_ai_client] = lambda: ai
        return calls

    return install


def ask(client, description=DESCRIPTION, **headers):
    return client.post(
        "/presets/suggest", json={"description": description}, headers=headers
    )


def refused(request):
    raise httpx.ConnectError("connection refused", request=request)


def test_success_returns_the_suggestion_and_saves_nothing(client, fake_ai):
    calls = fake_ai(lambda request: httpx.Response(200, json=GOOD))
    r = ask(client)
    assert r.status_code == 200
    assert r.json() == GOOD
    assert client.get("/presets").json() == []  # saved only when the user says so
    [sent] = calls  # exactly one call to the AI service
    assert (sent.method, sent.url.path) == ("POST", "/suggest")
    assert json.loads(sent.content) == {"description": DESCRIPTION}


def test_the_description_is_trimmed_before_it_is_sent(client, fake_ai):
    calls = fake_ai(lambda request: httpx.Response(200, json=GOOD))
    assert ask(client, f"  {DESCRIPTION}\n").status_code == 200
    assert json.loads(calls[0].content) == {"description": DESCRIPTION}


def test_a_description_of_300_characters_is_sent(client, fake_ai):
    calls = fake_ai(lambda request: httpx.Response(200, json=GOOD))
    assert ask(client, "a" * 300).status_code == 200
    assert len(calls) == 1


@pytest.mark.parametrize(
    "body",
    [
        pytest.param({"description": ""}, id="empty"),
        pytest.param({"description": "  \n\t "}, id="only-spaces"),
        pytest.param({"description": "a" * 301}, id="301-characters"),
        pytest.param({"description": 42}, id="not-text"),
        pytest.param({}, id="missing"),
        pytest.param({"description": DESCRIPTION, "mode": "dark"}, id="extra-field"),
    ],
)
def test_a_bad_description_is_422_and_never_reaches_the_ai(client, fake_ai, body):
    calls = fake_ai(lambda request: httpx.Response(200, json=GOOD))
    assert client.post("/presets/suggest", json=body).status_code == 422
    assert calls == []  # refused at the door: no model call, no cost


def test_broken_unicode_is_422_and_never_reaches_the_ai(client, fake_ai):
    # Python's JSON parser accepts a lone surrogate, which can't be sent on as UTF-8.
    calls = fake_ai(lambda request: httpx.Response(200, json=GOOD))
    body = r'{"description": "rain \ud800"}'
    headers = {"Content-Type": "application/json"}
    r = client.post("/presets/suggest", content=body, headers=headers)
    assert r.status_code == 422
    assert calls == []


def test_ai_down_is_503_after_three_attempts(client, fake_ai, waits):
    calls = fake_ai(refused)
    r = ask(client)
    assert r.status_code == 503
    assert r.json() == UNAVAILABLE
    assert len(calls) == 3  # bounded: 1 try + 2 retries, free (nothing was sent)
    assert waits == [0.5, 1.0]  # backed off between them


def test_ai_too_slow_is_503_after_three_attempts(client, fake_ai):
    def silent(request):
        raise httpx.ReadTimeout("no answer in 30 s", request=request)

    calls = fake_ai(silent)
    r = ask(client)
    assert r.status_code == 503
    assert r.json() == UNAVAILABLE
    assert len(calls) == 3  # each retry is paid model work: bounded


@pytest.mark.parametrize("ai_status", [503, 504])
def test_busy_or_timed_out_is_retried_then_503(client, fake_ai, ai_status):
    calls = fake_ai(lambda request: httpx.Response(ai_status, json={"detail": "x"}))
    r = ask(client)
    assert r.status_code == 503
    assert r.json() == UNAVAILABLE
    assert len(calls) == 3


def test_503_and_504_are_retried_then_succeed(client, fake_ai):
    replies = iter([httpx.Response(503), httpx.Response(504)])
    calls = fake_ai(lambda request: next(replies, httpx.Response(200, json=GOOD)))
    r = ask(client)
    assert r.status_code == 200
    assert r.json() == GOOD
    assert len(calls) == 3


def test_a_timeout_is_retried_then_succeeds(client, fake_ai):
    def slow_once(request):
        if len(calls) == 1:  # only the first attempt times out
            raise httpx.ReadTimeout("no answer in 30 s", request=request)
        return httpx.Response(200, json=GOOD)

    calls = fake_ai(slow_once)
    assert ask(client).status_code == 200
    assert len(calls) == 2


@pytest.mark.parametrize(
    ("ai_status", "expected"),
    [
        pytest.param(429, 503, id="budget-429"),  # a retry would spend it again
        pytest.param(502, 502, id="invalid-output-502"),  # the agent already retried
        pytest.param(500, 503, id="crashed-500"),  # fail fast
        pytest.param(422, 502, id="refused-our-request-422"),  # the sides disagree
        pytest.param(404, 502, id="no-such-path-404"),  # AI_SERVICE_URL is wrong
    ],
)
def test_not_retried(client, fake_ai, waits, ai_status, expected):
    calls = fake_ai(lambda request: httpx.Response(ai_status, json={"detail": "x"}))
    r = ask(client)
    assert r.status_code == expected
    assert r.json() == (UNAVAILABLE if expected == 503 else INVALID)
    assert len(calls) == 1  # one try: retries live in one layer only
    assert waits == []


@pytest.mark.parametrize(
    "reply",
    [
        pytest.param({"name": "Rainy night"}, id="fields-missing"),
        pytest.param({**GOOD, "density": 7}, id="out-of-range"),
        pytest.param({**GOOD, "mode": "happy"}, id="unknown-mode"),
        pytest.param({**GOOD, "key": "D#"}, id="key-not-spelled-our-way"),
        pytest.param({**GOOD, "density": 4.5}, id="not-a-whole-number"),
        pytest.param([GOOD], id="a-list"),
        # Allowed by the contract, refused by our own check: PresetCreate trims it.
        pytest.param({**GOOD, "name": "   "}, id="name-of-only-spaces"),
    ],
)
def test_a_reply_that_breaks_the_contract_is_502(client, fake_ai, reply):
    calls = fake_ai(lambda request: httpx.Response(200, json=reply))
    r = ask(client)
    assert r.status_code == 502
    assert r.json() == INVALID
    assert len(calls) == 1  # the same answer would break the contract again


@pytest.mark.parametrize(
    "content",
    [
        pytest.param(b"<html>another server</html>", id="html"),
        pytest.param(b"", id="empty"),
    ],
)
def test_a_reply_that_is_not_json_is_502(client, fake_ai, content):
    fake_ai(lambda request: httpx.Response(200, content=content))
    assert ask(client).json() == INVALID


def test_a_new_field_from_the_ai_is_ignored(client, fake_ai):
    # Adding an optional field is a compatible change: we read only what we know.
    fake_ai(lambda request: httpx.Response(200, json={**GOOD, "confidence": 0.9}))
    r = ask(client)
    assert r.status_code == 200
    assert r.json() == GOOD


def test_the_name_from_the_ai_is_trimmed(client, fake_ai):
    fake_ai(lambda request: httpx.Response(200, json={**GOOD, "name": " Rain "}))
    assert ask(client).json()["name"] == "Rain"


def test_the_cause_goes_to_the_log_not_to_the_user(client, fake_ai, caplog):
    def refused_inside(request):
        raise httpx.ConnectError("ai-internal.example:8001 refused", request=request)

    fake_ai(refused_inside)
    with caplog.at_level(logging.WARNING, logger="app.main"):
        r = ask(client)
    assert "ai-internal" not in r.text
    assert "ai-internal.example:8001 refused" in caplog.text


def test_each_retry_is_logged_without_the_description(client, fake_ai, caplog):
    fake_ai(refused)
    with caplog.at_level(logging.WARNING, logger="app.ai_client"):
        ask(client, "my secret first-dance song")
    retries = [r for r in caplog.records if r.name == "app.ai_client"]
    assert len(retries) == 2  # before the 2nd and the 3rd attempt
    assert "ConnectError" in retries[0].getMessage()
    assert "secret" not in caplog.text


def test_the_page_can_read_an_ai_error(client, fake_ai):
    # Without the CORS header the browser hides the 503, and the page could only
    # say "Can't reach the backend", which would be wrong.
    fake_ai(refused)
    r = ask(client, Origin=FRONTEND_ORIGIN)
    assert r.status_code == 503
    assert r.headers["access-control-allow-origin"] == FRONTEND_ORIGIN


def test_timeouts_are_explicit():
    phases = (TIMEOUT.connect, TIMEOUT.read, TIMEOUT.write, TIMEOUT.pool)
    assert phases == (2.0, 30.0, 5.0, 2.0)
    ai = AIClient()
    assert ai._http.timeout == TIMEOUT
    ai.close()
