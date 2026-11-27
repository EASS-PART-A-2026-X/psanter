import asyncio
import json
import logging
from typing import get_args

from pydantic_ai import (
    ModelAPIError,
    ModelHTTPError,
    ModelMessage,
    ModelResponse,
    TextPart,
    ToolCallPart,
)
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.models.test import TestModel

from app import main
from app.agent import KEYS, MOODS, Deps, standard_key, suggest_agent
from app.schemas import Mode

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
# Strum 200 ms on 6 notes: the last note starts 1000 ms after the first, but each
# note rings for only 500 ms.
FALLS_APART = {**GOOD, "density": 6, "strum_ms": 200, "ring_s": 0.5}


def scripted_model(outputs: list[dict]) -> FunctionModel:
    """A fake model: first calls list_moods, then returns each output in turn."""
    replies = iter(outputs)

    def respond(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        if len(messages) == 1:  # first request: look up the moods
            return ModelResponse(parts=[ToolCallPart("list_moods", {})])
        output_tool = info.output_tools[0].name  # the structured-output "tool"
        return ModelResponse(
            parts=[ToolCallPart(output_tool, json.dumps(next(replies)))]
        )

    return FunctionModel(respond)


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_suggest_happy_path(client):
    # TestModel calls every tool once, then returns exactly these output args.
    with suggest_agent.override(model=TestModel(custom_output_args=GOOD)):
        r = client.post("/suggest", json={"description": "rainy night, a bit sad"})
    assert r.status_code == 200
    assert r.json() == GOOD


def test_request_validation_is_422(client):
    bodies = (
        {"description": ""},
        {"description": "   "},  # trimmed first, so it is empty
        {"description": "x" * 301},
        {"text": "rainy night"},  # the wrong field name
        {"description": "rainy night", "mode": "dark"},  # an unknown field
    )
    for body in bodies:
        assert client.post("/suggest", json=body).status_code == 422, body


def test_default_testmodel_output_is_schema_valid():
    # Without custom args TestModel invents the smallest data that fits the schema.
    with suggest_agent.override(model=TestModel()):
        result = suggest_agent.run_sync("anything", deps=Deps())
    assert result.output.mode in get_args(Mode)
    assert 0.5 <= result.output.ring_s <= 10
    # One request calls both tools, the second returns the preset.
    assert result.usage.requests == 2


def test_a_strum_that_outlasts_the_ring_makes_the_model_retry(client):
    with suggest_agent.override(model=scripted_model([FALLS_APART, GOOD])):
        r = client.post("/suggest", json={"description": "slow harp, rolling"})
    assert r.status_code == 200
    assert r.json() == GOOD


def test_a_model_that_never_learns_gives_up_with_502(client):
    # Three wrong answers: the first and the agent's two retries. The backend must
    # not retry this again: the agent already did. With list_moods that is 4
    # requests, inside the limit of 5, so it ends as 502 and not as a 429.
    with suggest_agent.override(model=scripted_model([FALLS_APART] * 3)):
        r = client.post("/suggest", json={"description": "slow harp, rolling"})
    assert r.status_code == 502
    assert r.json() == {"detail": "AI returned invalid output"}


def test_a_strum_that_just_fits_is_accepted(client):
    # 5 notes, 125 ms apart: the last starts at 500 ms, exactly when a 0.5 s
    # ring ends. The rule allows it, so no retry is needed.
    just_fits = {**GOOD, "density": 5, "strum_ms": 125, "ring_s": 0.5}
    with suggest_agent.override(model=scripted_model([just_fits])):
        r = client.post("/suggest", json={"description": "quick little harp"})
    assert r.status_code == 200
    assert r.json() == just_fits


def test_every_mood_is_described_and_no_other():
    # The list_moods tool must offer exactly the moods the schema accepts.
    assert set(MOODS) == set(get_args(Mode))
    assert all(description for description in MOODS.values())


def test_standard_key_spells_notes_as_psanter_does():
    for psanter in KEYS:  # Psanter's own spellings stay as they are
        assert standard_key(psanter) == psanter
    assert standard_key("D#") == "Eb"
    assert standard_key("gb") == "F#"
    assert standard_key("C♯") == "C#"
    assert standard_key("A♭ minor") == "Ab"
    assert "not a note name" in standard_key("H")


# --- each way a run can fail gets its own status (Lecture 9) ----------------------
DESCRIPTION = {"description": "rainy night, a bit sad"}


def test_a_model_that_loops_on_a_tool_hits_the_budget_with_429(client):
    requests = []

    def loops_forever(messages, info):  # never answers, keeps asking for the moods
        requests.append(messages)
        return ModelResponse(parts=[ToolCallPart("list_moods", {})])

    with suggest_agent.override(model=FunctionModel(loops_forever)):
        r = client.post("/suggest", json=DESCRIPTION)
    # Not 503: the backend retries a 503, and each retry would loop and bill again.
    assert r.status_code == 429
    assert r.json() == {"detail": "AI budget exceeded"}
    assert len(requests) == 5  # our limit stopped it, not the library's default (50)


def test_plain_text_instead_of_a_preset_is_502(client):
    def chatty(messages, info):
        return ModelResponse(parts=[TextPart("What a lovely feeling! Try D minor.")])

    with suggest_agent.override(model=FunctionModel(chatty)):
        r = client.post("/suggest", json=DESCRIPTION)
    assert r.status_code == 502
    assert r.json() == {"detail": "AI returned invalid output"}


def test_a_slow_model_is_504(client, monkeypatch):
    async def slow(messages, info):
        await asyncio.sleep(1)
        return ModelResponse(parts=[TextPart("too late")])

    monkeypatch.setattr(main, "MODEL_TIMEOUT_SECONDS", 0.05)
    with suggest_agent.override(model=FunctionModel(slow)):
        r = client.post("/suggest", json=DESCRIPTION)
    assert r.status_code == 504
    assert r.json() == {"detail": "AI model timed out"}


def test_the_time_cap_is_below_the_backends_wait():
    assert main.MODEL_TIMEOUT_SECONDS == 25.0  # the backend waits 30 s per attempt


def test_a_provider_failure_is_500(client):
    def rate_limited(messages, info):  # what a provider's own 429 looks like here
        raise ModelHTTPError(status_code=429, model_name="test")

    with suggest_agent.override(model=FunctionModel(rate_limited)):
        r = client.post("/suggest", json=DESCRIPTION)
    # 500, which the backend does not retry: the provider's SDK already did.
    assert r.status_code == 500
    assert r.json() == {"detail": "AI provider failed"}


def test_a_wrong_key_is_500_misconfigured(client):
    def refused(messages, info):
        raise ModelHTTPError(status_code=401, model_name="test")

    with suggest_agent.override(model=FunctionModel(refused)):
        r = client.post("/suggest", json=DESCRIPTION)
    assert r.status_code == 500
    assert r.json() == {"detail": "AI model misconfigured"}


def test_an_unreachable_provider_is_500(client):
    def no_server(messages, info):  # for example, Ollama is not running
        raise ModelAPIError(model_name="ollama:x", message="Connection error.")

    with suggest_agent.override(model=FunctionModel(no_server)):
        r = client.post("/suggest", json=DESCRIPTION)
    assert r.status_code == 500
    assert r.json() == {"detail": "AI provider failed"}


def test_usage_is_logged_without_the_description(client, caplog):
    caplog.set_level(logging.INFO, logger="ai-service")
    with suggest_agent.override(model=TestModel(custom_output_args=GOOD)):
        client.post("/suggest", json={"description": "my secret first-dance song"})
    assert "suggest ok: requests=2 tool_calls=2" in caplog.text
    assert "secret" not in caplog.text
