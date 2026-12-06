"""POST /presets/suggest, with the AI service faked by httpx.MockTransport: no
server, no network, no model."""

import json
import logging

import httpx
import pytest
import tenacity

from app import ai_client
from app.ai_client import TIMEOUT, AIClient, CircuitBreaker, get_ai_client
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


class FakeClock:
    """Time that moves only when told to. tenacity reads it for its time limit and
    the circuit breaker for its pause; a wait, or a fake AI service, moves it on."""

    def __init__(self) -> None:
        self.now = 1000.0
        self.waits: list[float] = []

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.waits.append(seconds)
        self.now += seconds


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    """No test really waits: tenacity's clock and its sleep are a FakeClock."""
    fake = FakeClock()
    monkeypatch.setattr(tenacity, "time", fake)  # tenacity calls time.monotonic()
    monkeypatch.setattr(AIClient._post_suggest.retry, "sleep", fake.sleep)
    return fake


@pytest.fixture
def waits(clock):
    """Each wait between attempts, recorded instead of slept, so the tests stay
    fast and can check the backoff itself."""
    return clock.waits


@pytest.fixture
def fake_ai(client, clock):
    """fake_ai(handler) sends the backend's AI service calls to handler(request),
    and returns the list of requests it received. Each test gets its own circuit
    breaker on the fake clock, so one test's failures never open another's."""
    calls: list[httpx.Request] = []

    def install(handler, threshold=3):
        def recording(request: httpx.Request) -> httpx.Response:
            calls.append(request)
            return handler(request)

        breaker = CircuitBreaker(threshold=threshold, clock=clock.monotonic)
        transport = httpx.MockTransport(recording)
        ai = AIClient("http://ai-service", transport=transport, breaker=breaker)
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
    assert r.json() == GOOD  # no instrument: the player's own stays on the table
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
    # Backed off between them: 0.5 s, then 1 s, each plus up to 0.5 s at random.
    first, second = waits
    assert 0.5 <= first <= 1.0
    assert 1.0 <= second <= 1.5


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


# A time limit for the whole request: no new try starts after 27 s.


def test_a_frozen_ai_service_gets_one_try_not_three(client, fake_ai, clock):
    def frozen(request):
        clock.now += 30  # the whole read timeout passes with no answer
        raise httpx.ReadTimeout("no answer in 30 s", request=request)

    calls = fake_ai(frozen)
    start = clock.now
    r = ask(client)
    assert r.status_code == 503
    assert r.json() == UNAVAILABLE
    # Another try would end after a minute, and the model may still be running
    # the first one, so a second would be paid twice.
    assert len(calls) == 1
    assert clock.now - start == 30


def test_the_ai_services_own_504_gets_one_more_try(client, fake_ai, clock):
    def gave_up(request):
        clock.now += 25.2  # the AI service stops its model run at 25 s
        return httpx.Response(504, json={"detail": "x"})

    calls = fake_ai(gave_up)
    assert ask(client).status_code == 503
    assert len(calls) == 2  # a slow model may answer the second time; not a third


def test_ask_ai_never_takes_more_than_a_minute(client, fake_ai, clock):
    # The worst case: the first try fails as late as a second can still start
    # before 27 s (after a wait of up to 1 s), and the second never answers.
    tries = iter([(25.9, httpx.Response(504)), (32.0, None)])

    def worst(request):
        seconds, reply = next(tries, (30.0, None))
        clock.now += seconds
        if reply is None:
            raise httpx.ReadTimeout("no answer", request=request)
        return reply

    calls = fake_ai(worst)
    start = clock.now
    assert ask(client).status_code == 503
    assert len(calls) == 2
    assert clock.now - start <= 60


def test_the_waits_between_tries_have_a_random_part(client, fake_ai, waits):
    # Without it, every request that failed at the same moment would try again at
    # the same moment too.
    fake_ai(refused, threshold=100)  # keeps the circuit breaker out of the way
    for _ in range(5):
        ask(client)
    firsts, seconds = waits[0::2], waits[1::2]
    assert all(0.5 <= wait <= 1.0 for wait in firsts)
    assert all(1.0 <= wait <= 1.5 for wait in seconds)
    assert len(set(firsts)) > 1  # not the same wait every time


# The circuit breaker: after 3 failed requests in a row, stop calling for 30 s.


def frozen_for(clock):
    def frozen(request):
        clock.now += 30
        raise httpx.ReadTimeout("no answer in 30 s", request=request)

    return frozen


@pytest.mark.parametrize(
    "failing",
    [
        pytest.param(lambda clock: refused, id="refused"),
        pytest.param(frozen_for, id="frozen"),
        pytest.param(lambda clock: lambda request: httpx.Response(503), id="busy-503"),
        pytest.param(lambda clock: lambda request: httpx.Response(500), id="crash-500"),
    ],
)
def test_three_failed_requests_in_a_row_open_the_circuit(
    client, fake_ai, clock, caplog, failing
):
    calls = fake_ai(failing(clock))
    for _ in range(3):
        assert ask(client).status_code == 503
    before = len(calls)
    start = clock.now
    with caplog.at_level(logging.WARNING):
        r = ask(client)
    assert r.status_code == 503
    assert r.json() == UNAVAILABLE  # the same answer as before, so the same sentence
    assert len(calls) == before  # but no call: the AI service is left to recover
    assert clock.now == start  # and at once, with no tries and no waits
    assert "circuit open" in caplog.text


def test_after_30_seconds_one_request_tries_again(client, fake_ai, clock):
    service = {"up": False}

    def handler(request):
        if service["up"]:
            return httpx.Response(200, json=GOOD)
        raise httpx.ConnectError("connection refused", request=request)

    calls = fake_ai(handler)
    for _ in range(3):
        ask(client)
    opened, opened_at = len(calls), clock.now
    # Set, not added: (t + 29.9) + 0.1 can round to a hair under t + 30.
    clock.now = opened_at + 29.9
    assert ask(client).status_code == 503
    assert len(calls) == opened  # still resting
    clock.now = opened_at + 30
    service["up"] = True
    assert ask(client).status_code == 200  # one request tries, and it works
    assert len(calls) == opened + 1
    assert ask(client).status_code == 200  # closed again: every request calls
    assert len(calls) == opened + 2


def test_a_failed_trial_opens_the_circuit_again(client, fake_ai, clock):
    calls = fake_ai(refused)
    for _ in range(3):
        ask(client)
    clock.now += 30
    assert ask(client).status_code == 503
    after_trial = len(calls)
    assert after_trial == 12  # the trial request made its own 3 tries
    assert ask(client).status_code == 503
    assert len(calls) == after_trial  # resting again, for another 30 s


def test_while_one_request_tests_the_service_the_others_fail_at_once(clock):
    breaker = CircuitBreaker(clock=clock.monotonic)
    for _ in range(3):
        breaker.record(ok=False)
    clock.now += 30
    assert breaker.allow()  # this request tries the AI service
    assert not breaker.allow()  # the others don't, while it is still out
    assert not breaker.allow()


def test_a_success_starts_the_count_again(client, fake_ai):
    service = {"up": False}

    def handler(request):
        if service["up"]:
            return httpx.Response(200, json=GOOD)
        raise httpx.ConnectError("connection refused", request=request)

    calls = fake_ai(handler)
    ask(client)
    ask(client)
    service["up"] = True
    assert ask(client).status_code == 200
    service["up"] = False
    ask(client)
    ask(client)  # 4 failures, but never 3 in a row
    before = len(calls)
    ask(client)
    assert len(calls) > before  # still calling


@pytest.mark.parametrize(
    "reply",
    [
        pytest.param(httpx.Response(429), id="budget-429"),
        pytest.param(httpx.Response(502), id="invalid-output-502"),
        pytest.param(httpx.Response(422), id="refused-our-request-422"),
        pytest.param(httpx.Response(200, json={**GOOD, "density": 9}), id="bad-200"),
    ],
)
def test_answers_from_a_working_ai_service_never_open_it(client, fake_ai, reply):
    # The AI service answered, so it is up: resting it would help nobody.
    calls = fake_ai(lambda request: reply)
    for _ in range(4):
        ask(client)
    assert len(calls) == 4


def test_every_request_shares_one_circuit_breaker():
    # The backend makes a new AIClient for each request, so the breaker that
    # remembers the failures must outlive each one.
    first, second = AIClient(), AIClient()
    assert first._breaker is second._breaker is ai_client.BREAKER
    first.close()
    second.close()
