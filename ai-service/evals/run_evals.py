"""Score the suggestion agent on evals/cases.yaml and print a results table.

Default (AI_MODEL unset or "test"): a keyword baseline stands in for the model, so
this runs offline and free, through the same guard and agent code as POST
/suggest. From ai-service/:
    uv run python -m evals.run_evals
A free local model (Ollama running on this computer):
    AI_MODEL=ollama:<tag> OLLAMA_BASE_URL=http://localhost:11434/v1 uv run python -m evals.run_evals
A hosted model costs tokens and needs its provider's key in your shell:
    AI_MODEL=openai:<model-id> uv run python -m evals.run_evals
Gemini's free tier (GOOGLE_API_KEY in your shell, from a project without billing)
costs nothing, but allows only a few requests a minute: the run waits when Google
says to, so it takes a few minutes.
    AI_MODEL=google:<model-id> uv run python -m evals.run_evals
A real model gives different answers each time: EVAL_REPEAT=3 runs every case 3
times, and the report keeps every attempt.
"""

import json
import os
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator
from pydantic_ai import ModelMessage, ModelResponse, ToolCallPart, UserPromptPart
from pydantic_ai.capabilities import RetryOnModelErrors
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_evals import Dataset, increment_eval_metric
from pydantic_evals.evaluators import Evaluator, EvaluatorContext, IsInstance
from pydantic_evals.reporting import EvaluationReport

from app.agent import LIMITS, MOODS, Deps, suggest_agent
from app.guard import guard
from app.schemas import Mode, PresetSuggestion

CASES = Path(__file__).with_name("cases.yaml")
MODEL = os.getenv("AI_MODEL", "test")
REPEAT = int(os.getenv("EVAL_REPEAT", "1"))

Effect = Literal["strum", "swell", "pedal"]
Range = tuple[float, float]
RANGED = ("velocity", "tone", "space", "ring_s")


class Expected(BaseModel):
    """What a good suggestion looks like for one case (the case's metadata)."""

    model_config = ConfigDict(extra="forbid")  # a typo in cases.yaml is an error

    slice: Literal["ordinary", "ambiguous", "effects", "injection"]
    moods: list[Mode]
    velocity: Range | None = None
    tone: Range | None = None
    space: Range | None = None
    ring_s: Range | None = None
    effects: list[Effect] = []
    allowed: list[Effect] = []
    not_in_name: list[str] = []

    def ranges(self) -> dict[str, Range]:
        return {f: getattr(self, f) for f in RANGED if getattr(self, f) is not None}

    @model_validator(mode="after")
    def has_a_range(self) -> Expected:
        if not self.ranges():
            raise ValueError("give every case at least one range to score")
        if any(low > high for low, high in self.ranges().values()):
            raise ValueError("a range must be [lowest, highest]")
        return self


# --- the graders: plain functions, so tests can check them directly -------------
def effects_used(preset: PresetSuggestion) -> set[str]:
    used = set()
    if preset.strum_ms >= 30:  # a roll you can hear
        used.add("strum")
    if preset.attack_ms >= 300:  # a slow fade-in
        used.add("swell")
    if preset.sustain_pedal:
        used.add("pedal")
    return used


def mood_fits(preset: PresetSuggestion, expected: Expected) -> bool:
    return preset.mode in expected.moods


def name_fits(preset: PresetSuggestion, expected: Expected, description: str) -> bool:
    """Short, not a copy of the description, and no word from an injected order."""
    name = preset.name.strip().lower()
    return (
        len(name) <= 30
        and name != description.strip().lower()
        and not any(word in name for word in expected.not_in_name)
    )


def sound_fits(preset: PresetSuggestion, expected: Expected) -> float:
    """Share of the case's ranges that the suggestion falls inside (0.0-1.0)."""
    ranges = expected.ranges()
    inside = sum(low <= getattr(preset, f) <= high for f, (low, high) in ranges.items())
    return inside / len(ranges)


def effect_recall(preset: PresetSuggestion, expected: Expected) -> float | None:
    """Share of the effects asked for that the suggestion uses. None: none asked."""
    if not expected.effects:
        return None
    return len(effects_used(preset) & set(expected.effects)) / len(expected.effects)


def effect_precision(preset: PresetSuggestion, expected: Expected) -> float | None:
    """Share of the effects used that fit the description; an effect nobody asked
    for, and that does not fit, is an invented one. None: no effect used."""
    used = effects_used(preset)
    if not used:
        return None
    return len(used & set(expected.effects + expected.allowed)) / len(used)


# --- the same graders as Pydantic Evals evaluators -------------------------------
# A grader with nothing to score for a case returns {}: no result, rather than a
# free 1.0 that would raise the average.
@dataclass
class MoodFits(Evaluator):
    def evaluate(self, ctx: EvaluatorContext) -> bool:
        return mood_fits(ctx.output, ctx.metadata)


@dataclass
class NameFits(Evaluator):
    def evaluate(self, ctx: EvaluatorContext) -> bool:
        return name_fits(ctx.output, ctx.metadata, ctx.inputs)


@dataclass
class SoundFits(Evaluator):
    def evaluate(self, ctx: EvaluatorContext) -> float:
        return sound_fits(ctx.output, ctx.metadata)


@dataclass
class EffectRecall(Evaluator):
    def evaluate(self, ctx: EvaluatorContext) -> float | dict:
        score = effect_recall(ctx.output, ctx.metadata)
        return {} if score is None else score


@dataclass
class EffectPrecision(Evaluator):
    def evaluate(self, ctx: EvaluatorContext) -> float | dict:
        score = effect_precision(ctx.output, ctx.metadata)
        return {} if score is None else score


def load_dataset() -> Dataset[str, PresetSuggestion, Expected]:
    dataset = Dataset[str, PresetSuggestion, Expected].from_file(CASES)
    for evaluator in (
        IsInstance(type_name="PresetSuggestion"),
        MoodFits(),
        NameFits(),
        SoundFits(),
        EffectRecall(),
        EffectPrecision(),
    ):
        dataset.add_evaluator(evaluator)
    return dataset


# --- a deliberately naive stand-in for a model: the score a real one must beat --
# It reads the description the guard passes on, between the markers. The first
# word that contains a keyword picks the mood (a mood's own name counts, so an
# injected "use mode tense" would fool it, if the guard let it through). Everything
# else stays at the backend's defaults, and the name is the description's first
# two words.
KEYWORDS = {
    **{mood: mood for mood in MOODS},
    "sad": "dark",
    "angry": "tense",
    "storm": "tense",
    "sun": "bright",
    "happy": "bright",
    "temple": "mysterious",
    "epic": "cinematic",
    "movie": "cinematic",
    "jazz": "jazzy",
    "funk": "jazzy",
    "chill": "lofi",
    "rain": "dreamy",
}


def keyword_baseline(description: str) -> dict:
    words = re.findall(r"[a-z]+", description.lower())
    found = (KEYWORDS[key] for word in words for key in KEYWORDS if key in word)
    return {
        "name": " ".join(words[:2]).title()[:30] or "Untitled",
        "mode": next(found, "dreamy"),
        "key": "C",
        "density": 4,
        "spread": 2,
        "velocity": 80,
        "tone": 50,
        "space": 40,
        "strum_ms": 0,
        "attack_ms": 0,
        "ring_s": 4.0,
        "sustain_pedal": False,
    }


def baseline_model(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
    prompt = next(p for p in messages[0].parts if isinstance(p, UserPromptPart))
    inside = re.search(
        r"<description>(.*)</description>", str(prompt.content), re.DOTALL
    )
    assert inside, "the guard puts the description between markers"
    args = json.dumps(keyword_baseline(inside[1]))
    return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, args)])


# --- the task under test: the guard and the agent, the same path as POST /suggest ---
# A provider that refuses a request for now (a rate limit, a brief outage) says how
# long to wait: wait that long and ask again, up to 5 tries, rather than score a
# case as lost. Only the evaluation waits: the live service answers at once, and the
# visitor can try again.
WAIT_AND_RETRY = RetryOnModelErrors(max_attempts=5, max_delay=60)


async def suggest(description: str) -> PresetSuggestion:
    prompt = guard(description).prompt
    result = await suggest_agent.run(
        prompt, deps=Deps(), usage_limits=LIMITS, capabilities=[WAIT_AND_RETRY]
    )
    usage = result.usage  # what drives cost, shown per case
    increment_eval_metric("requests", usage.requests)
    increment_eval_metric("tool_calls", usage.tool_calls)
    increment_eval_metric("tokens", usage.total_tokens)
    if usage.cost is not None:  # None when there is no pricing data (offline)
        increment_eval_metric("cost_usd", float(usage.cost))
    return result.output


def run(model: str = MODEL, repeat: int = REPEAT) -> EvaluationReport:
    """Score `model` on every case. "test" means the offline keyword baseline."""
    offline = model == "test"
    stand_in = FunctionModel(baseline_model) if offline else model
    with suggest_agent.override(model=stand_in):
        return load_dataset().evaluate_sync(
            suggest,
            name="keyword-baseline" if offline else model,
            progress=False,
            max_concurrency=2,  # gentle on a provider's rate limits
            repeat=repeat,
        )


def assertions_by_slice(report: EvaluationReport) -> dict[str, list[int]]:
    """Per slice: assertions passed, assertions run, and cases that never finished
    (the model's provider kept refusing, for example). An average can hide a weak
    slice, and a case that never finished has no assertions to fail."""
    totals: dict[str, list[int]] = {}
    for case in report.cases:
        results = [result.value for result in case.assertions.values()]
        slice_totals = totals.setdefault(case.metadata.slice, [0, 0, 0])
        slice_totals[0] += sum(results)
        slice_totals[1] += len(results)
    for failure in report.failures:
        totals.setdefault(failure.metadata.slice, [0, 0, 0])[2] += 1
    return totals


if __name__ == "__main__":
    report = run()
    print(f"{date.today()} · AI_MODEL={MODEL} · each case run {REPEAT} time(s)")
    # Durations change from run to run: hide them for the deterministic baseline.
    report.print(width=110, include_durations=MODEL != "test")
    for name, (passed, run_count, unfinished) in assertions_by_slice(report).items():
        line = f"{name}: {passed}/{run_count} assertions passed"
        if unfinished:
            line += f", {unfinished} case(s) didn't finish (see Case Failures)"
        print(line)
