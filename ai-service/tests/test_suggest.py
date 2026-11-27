import json
from typing import get_args

import pytest
from pydantic_ai import (
    ModelMessage,
    ModelResponse,
    ToolCallPart,
    UnexpectedModelBehavior,
)
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.models.test import TestModel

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


def test_a_model_that_never_learns_gives_up(client):
    with (
        suggest_agent.override(model=scripted_model([FALLS_APART] * 3)),
        pytest.raises(UnexpectedModelBehavior, match="output retries"),
    ):
        client.post("/suggest", json={"description": "slow harp, rolling"})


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
