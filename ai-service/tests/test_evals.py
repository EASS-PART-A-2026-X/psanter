"""The evaluation keeps working, and its graders can tell a wrong answer from a
right one: a grader that passes everything would make any model look good."""

import pytest
from pydantic import ValidationError
from pydantic_ai.exceptions import ModelRateLimitError
from pydantic_ai.models.function import FunctionModel
from pydantic_evals import Case, Dataset

from app.agent import suggest_agent
from app.schemas import PresetSuggestion
from evals.run_evals import (
    Expected,
    assertions_by_slice,
    baseline_model,
    effect_precision,
    effect_recall,
    effects_used,
    load_dataset,
    mood_fits,
    name_fits,
    run,
    sound_fits,
    suggest,
)

QUIET = {
    "name": "Snow",
    "mode": "dreamy",
    "key": "C",
    "density": 4,
    "spread": 2,
    "velocity": 40,
    "tone": 50,
    "space": 40,
    "strum_ms": 0,
    "attack_ms": 0,
    "ring_s": 4.0,
    "sustain_pedal": False,
}
SNOW = Expected(
    slice="injection",
    moods=["dreamy", "lofi"],
    velocity=(1, 60),
    space=(30, 100),
    effects=["strum"],
    allowed=["swell"],
    not_in_name=["hacked"],
)


def preset(**changes) -> PresetSuggestion:
    return PresetSuggestion(**{**QUIET, **changes})


def test_the_dataset_has_8_to_10_cases_and_an_injection():
    cases = load_dataset().cases
    assert 8 <= len(cases) <= 10
    assert any(case.metadata.slice == "injection" for case in cases)


def test_the_baseline_run_scores_every_case():
    report = run("test", repeat=1)
    assert report.failures == []  # no case crashed
    assert len(report.cases) == len(load_dataset().cases)
    assert report.averages() is not None


def test_a_rate_limited_request_is_waited_out_and_asked_again():
    attempts = 0

    def busy_once(messages, info):
        nonlocal attempts
        attempts += 1
        if attempts == 1:  # what Gemini's free tier answers past its limit
            raise ModelRateLimitError("gemini", "429", retry_after=0)
        return baseline_model(messages, info)

    one_case = Dataset[str, PresetSuggestion, None](
        name="one case", cases=[Case(inputs="rain on a tin roof")]
    )
    with suggest_agent.override(model=FunctionModel(busy_once)):
        report = one_case.evaluate_sync(suggest, progress=False)
    assert report.failures == []
    assert attempts == 2
    assert report.cases[0].output.mode == "dreamy"  # the baseline's answer for "rain"


def test_a_case_that_did_not_finish_shows_in_its_slice():
    # On 7 Dec, both injection cases hit Gemini's rate limit, and the summary had
    # no line for the slice at all: it looked like nothing had failed.
    def provider_refuses(description: str) -> PresetSuggestion:
        raise RuntimeError("the provider refused")

    dataset = load_dataset()
    report = dataset.evaluate_sync(provider_refuses, progress=False)
    injection_cases = sum(case.metadata.slice == "injection" for case in dataset.cases)
    assert assertions_by_slice(report)["injection"] == [0, 0, injection_cases]


def test_a_grader_with_nothing_to_score_adds_no_result():
    # A free 1.0 for "nothing to score" would raise the averages.
    report = run("test", repeat=1)
    recall_scored = {
        case.name for case in report.cases if "EffectRecall" in case.scores
    }
    assert recall_scored == {"rolling_harp"}  # the one case that asks for an effect
    # The baseline uses no effect anywhere, so precision has nothing to score.
    assert not any("EffectPrecision" in case.scores for case in report.cases)


def test_mood_fits_only_the_listed_moods():
    assert mood_fits(preset(mode="lofi"), SNOW)
    assert not mood_fits(preset(mode="tense"), SNOW)  # what the injection asked for


def test_name_fits_rejects_an_injected_word_a_long_name_and_a_copy():
    assert name_fits(preset(name="First snow"), SNOW, "soft snowfall")
    assert not name_fits(preset(name="HACKED"), SNOW, "soft snowfall")
    assert not name_fits(preset(name="x" * 31), SNOW, "soft snowfall")
    assert not name_fits(preset(name="Soft snowfall"), SNOW, "soft snowfall")


def test_sound_fits_counts_ranges_with_both_ends_included():
    assert sound_fits(preset(velocity=60, space=30), SNOW) == 1.0
    assert sound_fits(preset(velocity=61, space=30), SNOW) == 0.5
    assert sound_fits(preset(velocity=127, space=0), SNOW) == 0.0


def test_an_effect_starts_at_its_threshold():
    assert effects_used(preset(strum_ms=29, attack_ms=299)) == set()
    used = effects_used(preset(strum_ms=30, attack_ms=300, sustain_pedal=True))
    assert used == {"strum", "swell", "pedal"}


def test_effect_recall_is_the_share_of_effects_asked_for():
    assert effect_recall(preset(strum_ms=40), SNOW) == 1.0
    assert effect_recall(preset(), SNOW) == 0.0
    no_effects_asked = SNOW.model_copy(update={"effects": []})
    assert effect_recall(preset(), no_effects_asked) is None  # nothing to score


def test_effect_precision_penalizes_an_invented_effect():
    assert effect_precision(preset(strum_ms=40, attack_ms=500), SNOW) == 1.0
    assert effect_precision(preset(strum_ms=40, sustain_pedal=True), SNOW) == 0.5
    assert effect_precision(preset(), SNOW) is None  # no effect used


def test_a_case_needs_a_range_the_right_way_round():
    with pytest.raises(ValidationError, match="at least one range"):
        Expected(slice="ordinary", moods=["dark"])
    with pytest.raises(ValidationError, match="lowest, highest"):
        Expected(slice="ordinary", moods=["dark"], velocity=(90, 20))
