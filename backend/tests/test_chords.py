# The chord logic, with no server and no database. Notes are MIDI numbers: C4 is 60,
# and one more is one piano key (a semitone) higher.
# Testing strategy: a few chords checked by hand against music theory, then rules
# that must hold for every chord, checked for all 118,584 of them.
#   pressed key: in the scale | between two scale notes | lowest (C2) | highest (C7)
#   mode: each of the 9        key: each of the 12
#   density: 1 | 2-5 | 6       spread: 1 | 2 | 3
from itertools import product
from typing import get_args

import pytest

from app import chords
from app.chords import FIRST_KEY, HIGHEST_NOTE, LAST_KEY, RECIPES, SCALES, chord_map
from app.models import Key, Mode

MODES = get_args(Mode)
KEYS = get_args(Key)
C4, D4, E4, A3, B3 = 60, 62, 64, 57, 59


def chord(mode, key, pressed, density=3, spread=1):
    return chord_map(mode, key, density, spread).chords[pressed - FIRST_KEY]


def scale_pitch_classes(mode, key):
    """The 7 of the 12 note names that belong to this mode in this key."""
    home = KEYS.index(key)
    return {(home + interval) % 12 for interval in SCALES[RECIPES[mode].scale]}


def test_every_mode_has_a_recipe_with_a_known_scale():
    assert set(RECIPES) == set(MODES)
    for recipe in RECIPES.values():
        assert recipe.scale in SCALES
        assert recipe.steps[0] == 0  # the pressed note always comes first
    for scale in SCALES.values():
        assert len(scale) == 7 and scale[0] == 0 and list(scale) == sorted(scale)


def test_scales_by_note_name():
    # Each scale written out from C, as in any theory book.
    names = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
    expected = {
        "Major": "C D E F G A B",
        "Lydian": "C D E F# G A B",
        "Mixolydian": "C D E F G A Bb",
        "Dorian": "C D Eb F G A Bb",
        "Minor": "C D Eb F G Ab Bb",
        "Phrygian": "C C# Eb F G Ab Bb",
        "Harmonic minor": "C D Eb F G Ab B",
    }
    assert set(SCALES) == set(expected)
    for scale, notes in expected.items():
        assert [names[interval] for interval in SCALES[scale]] == notes.split(), scale


@pytest.mark.parametrize(
    ("mode", "key", "pressed", "notes", "numeral"),
    [
        ("bright", "C", C4, [60, 64, 67], "I"),  # C E G: C major
        ("bright", "C", D4, [62, 65, 69], "ii"),  # D F A: D minor
        ("bright", "C", B3, [59, 62, 65], "vii°"),  # B D F: B diminished
        ("dark", "A", A3, [57, 60, 64], "i"),  # A C E: A minor
        ("tense", "A", E4, [64, 68, 71], "V"),  # E G# B: the major V of harmonic minor
        ("tense", "A", C4, [60, 64, 68], "III+"),  # C E G#: augmented
        ("bright", "F#", 66, [66, 70, 73], "I"),  # F# A# C#: a key with a sharp
        ("bright", "Bb", 58, [58, 62, 65], "I"),  # Bb D F: a key with a flat
    ],
)
def test_triads_match_music_theory(mode, key, pressed, notes, numeral):
    result = chord(mode, key, pressed)
    assert result.notes == notes
    assert result.numeral == numeral
    assert result.root == pressed  # the pressed key is in the scale


def test_major_scale_numerals():
    numerals = [chord("bright", "C", n).numeral for n in (60, 62, 64, 65, 67, 69, 71)]
    assert numerals == ["I", "ii", "iii", "IV", "V", "vi", "vii°"]


def test_wider_chord_by_hand():
    # dreamy in D adds the fifth, the ninth and then the third: D4 F#4 A4 E5.
    assert chord("dreamy", "D", D4, density=4, spread=2).notes == [62, 66, 69, 76]


def test_a_key_outside_the_scale_plays_the_scale_note_below():
    c_sharp = chord("bright", "C", C4 + 1)
    assert c_sharp.pressed == 61
    assert c_sharp.root == C4
    assert c_sharp.notes == chord("bright", "C", C4).notes


def test_the_map_covers_c2_to_c7_in_order():
    result = chord_map("dreamy", "D", 4, 2)
    assert [c.pressed for c in result.chords] == list(range(36, 97))  # 61 keys
    assert (result.mode, result.key, result.density, result.spread) == (
        "dreamy",
        "D",
        4,
        2,
    )
    assert result.scale == "D Lydian"


def test_the_same_settings_always_give_the_same_map():
    assert chord_map("jazzy", "Eb", 5, 3) == chord_map("jazzy", "Eb", 5, 3)


def test_rules_that_hold_for_every_chord():
    count = 0
    for mode, key in product(MODES, KEYS):
        allowed = scale_pitch_classes(mode, key)
        for density, spread in product(range(1, 7), range(1, 4)):
            for c in chord_map(mode, key, density, spread).chords:
                where = (mode, key, density, spread, c.pressed)
                assert len(c.notes) == density, where  # the density is a promise
                assert c.notes == sorted(set(c.notes)), where  # low to high, no copies
                assert c.root in c.notes, where
                assert {note % 12 for note in c.notes} <= allowed, where  # in the scale
                assert 0 <= c.pressed - c.root <= 2, where  # at most 2 keys below
                assert c.notes[-1] <= HIGHEST_NOTE, where  # no higher than a piano
                lowest = c.root if spread == 1 else c.root - 12
                assert c.notes[0] >= lowest, where
                assert c.notes[-1] <= c.root + 12 * spread, where
                count += 1
    assert count == 9 * 12 * 6 * 3 * 61


def test_more_density_only_adds_notes():
    for mode, key, spread in product(MODES, ("C", "F#"), range(1, 4)):
        for pressed in (FIRST_KEY, C4, LAST_KEY):
            previous: set[int] = set()
            for density in range(1, 7):
                notes = set(chord(mode, key, pressed, density, spread).notes)
                assert previous < notes, (mode, key, spread, pressed, density)
                previous = notes


def test_each_spread_sounds_different():
    # A slider position that changes nothing would be a broken control.
    for mode in MODES:
        one, two, three = (
            chord(mode, "C", C4, 6, spread).notes for spread in (1, 2, 3)
        )
        assert one != two != three != one, mode
        assert max(one) - min(one) <= 12  # spread 1 fits in one octave


def test_next_chords():
    for mode, key in product(MODES, KEYS):
        allowed = scale_pitch_classes(mode, key)
        home = KEYS.index(key)
        every_chord = chord_map(mode, key, 3, 1).chords
        for c in every_chord:
            where = (mode, key, c.pressed)
            presses = [n.press for n in c.next_chords]
            assert len(set(presses)) == 3, where  # three different suggestions
            for suggestion in c.next_chords:
                assert FIRST_KEY <= suggestion.press <= LAST_KEY, (
                    where
                )  # on the keyboard
                assert suggestion.press % 12 in allowed, where
                assert suggestion.press % 12 != c.root % 12, where  # a real move
                assert suggestion.reason, where
                # the numeral is the one that key's own chord reports
                target = every_chord[suggestion.press - FIRST_KEY]
                assert suggestion.numeral == target.numeral, where
                # "home" is promised exactly when the suggestion is the key's home note
                goes_home = suggestion.press % 12 == home
                assert ("home" in suggestion.reason) >= goes_home, where


def test_next_chords_stay_close_to_the_pressed_key():
    # From C4 in C major: F4 is 5 keys up; G and A are nearer below (G3, A3).
    suggestions = chord("bright", "C", C4).next_chords
    assert [(n.press, n.numeral) for n in suggestions] == [
        (65, "IV"),
        (55, "V"),
        (57, "vi"),
    ]
    assert suggestions[1].reason == "builds tension"
    resolve = chord("bright", "C", 67).next_chords[0]  # from V
    assert (resolve.press % 12, resolve.numeral, resolve.reason) == (
        0,
        "I",
        "resolves home",
    )


def test_every_move_table_entry_is_valid():
    assert set(chords.NEXT_MOVES) == set(range(7))
    for step, moves in chords.NEXT_MOVES.items():
        targets = [target for target, _ in moves]
        assert len(moves) == 3 and len(set(targets)) == 3
        assert step not in targets and set(targets) <= set(range(7))
