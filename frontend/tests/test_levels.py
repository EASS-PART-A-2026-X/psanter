"""How loud the output really is, measured from what the page sends to the speakers.

1.0 is the most a sound card can play. Above it the wave is cut off flat, which is
heard as a harsh, sharp chord.
"""

import itertools
import statistics

import pytest

HARSHEST = {
    "mode": "tense",
    "key": "C",
    "density": 6,
    "spread": 3,
    "velocity": 127,
    "tone": 100,
    "space": 100,
    "strum": 0,
    "attack": 0,
    "ring": 10,
}


def test_a_harder_press_is_clearly_louder_at_every_step(app):
    app.play_draft(**{**HARSHEST, "velocity": 90})
    app.connect_piano()
    levels = [
        app.strike([60], strength, wait_ms=1200) for strength in (20, 50, 80, 100, 127)
    ]
    assert all(b > a * 1.1 for a, b in itertools.pairwise(levels)), levels


def test_one_key_at_the_loudest_settings_uses_about_half_the_range(app):
    app.play_draft(**HARSHEST)
    app.connect_piano()
    assert 0.3 < app.strike([60], 127, wait_ms=1200) < 0.75


def test_many_keys_together_never_pass_the_limit(app):
    app.play_draft(**HARSHEST)
    app.connect_piano()
    chords = (
        [60, 64],
        [60, 64, 67],
        [48, 55, 60, 64, 67],
        [36, 43, 48, 52, 55, 60, 64, 67, 72, 76],
    )
    levels = [app.strike(keys, 127, wait_ms=1500) for keys in chords]
    assert max(levels) < 1.0, levels


def test_fast_playing_with_the_pedal_down_never_passes_the_limit(app):
    app.play_draft(**HARSHEST, pedal=True)
    app.connect_piano()
    levels = [
        app.strike([48 + (i * 5) % 36, 55 + (i * 7) % 30], 127, hold_ms=40, wait_ms=40)
        for i in range(30)
    ]
    assert max(levels) < 1.0, max(levels)


@pytest.mark.parametrize(
    ("label", "settings", "hold_ms"),
    [
        ("ringing", {"ring": 6, "attack": 120, "strum": 40, "pedal": True}, 120),
        ("short", {"ring": 2.5, "attack": 0, "strum": 0, "pedal": False}, 120),
        (
            "strummed and tapped",
            {"ring": 3, "attack": 0, "strum": 40, "pedal": False},
            60,
        ),
    ],
)
def test_the_same_chord_repeated_sounds_about_the_same(app, label, settings, hold_ms):
    app.play_draft(**{**HARSHEST, "velocity": 90, "space": 40, "tone": 50, **settings})
    app.connect_piano()
    levels = [app.strike([60], 100, hold_ms=hold_ms, wait_ms=250) for _ in range(16)]
    usual = statistics.median(levels)
    # The echo of the chord before adds a little, by chance. Before the fix the
    # loudest repeat was 30% above the usual one, and the top was cut off.
    assert max(levels) < usual * 1.25, (label, levels)
    assert max(levels) < 1.0
