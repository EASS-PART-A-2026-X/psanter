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
    assert set(chords.NEXT_MOVES) == set(SCALES) == set(chords.ROLES)
    for scale, table in chords.NEXT_MOVES.items():
        assert set(table) == set(range(7)), scale
        for step, moves in table.items():
            targets = [target for target, _ in moves]
            assert len(moves) == 3 and len(set(targets)) == 3, (scale, step)
            assert step not in targets and set(targets) <= set(range(7)), (scale, step)
        assert len(chords.ROLES[scale]) == 7 and all(chords.ROLES[scale]), scale


# Each mood's own scale decides its suggestions and the word for each chord.
#   scale: major | harmonic minor | natural minor | each of the 4 modes
#   chord: home | the mode's signature chord | diminished | a minor v


def home_suggestions(mode, key="C"):
    home = KEYS.index(key) + 60
    return [(n.numeral, n.reason) for n in chord(mode, key, home).next_chords]


def test_dreamy_in_d_suggests_lydians_own_moves():
    # D Lydian: D, then E major (II, Lydian's signature), A major (V), B minor (vi).
    # It used to suggest G# diminished as "lifts away from home".
    home = chord("dreamy", "D", D4)
    assert (home.numeral, home.role) == ("I", "home")
    assert [(n.press, n.numeral) for n in home.next_chords] == [
        (E4, "II"),
        (A3, "V"),
        (B3, "vi"),
    ]
    assert chord("dreamy", "D", E4).role == "signature"
    assert chord("dreamy", "D", 68).numeral == "iv°"  # G#4
    assert chord("dreamy", "D", 68).role == "edge"


def test_bright_keeps_its_major_key_words():
    roles = [chord("bright", "C", n).role for n in (60, 62, 64, 65, 67, 69, 71)]
    assert roles == [
        "home",
        "on the way",
        "soft shade",
        "lift",
        "tension",
        "bittersweet",
        "edge",
    ]


def test_no_home_chord_suggests_a_diminished_chord():
    for mode, key in product(MODES, KEYS):
        for numeral, _ in home_suggestions(mode, key):
            assert "°" not in numeral, (mode, key, numeral)


def test_the_modes_never_lead_to_their_diminished_chord():
    # Major and harmonic minor have a real vii°, which leads home; in the modes and
    # natural minor the diminished chord is only something to leave.
    for mode in MODES:
        if RECIPES[mode].scale in ("Major", "Harmonic minor"):
            continue
        for c in chord_map(mode, "C", 3, 1).chords:
            for n in c.next_chords:
                assert "°" not in n.numeral, (mode, c.numeral, n.numeral)


def test_each_mode_and_its_signature_chord_lead_to_each_other():
    signature = {
        "dreamy": "II",  # Lydian
        "hopeful": "VII",  # Mixolydian
        "jazzy": "IV",  # Dorian
        "mysterious": "II",  # Phrygian
    }
    for mode, numeral in signature.items():
        scale = SCALES[RECIPES[mode].scale]
        chords_by_numeral = {
            c.numeral: c for c in (chord(mode, "C", 60 + i) for i in scale)
        }
        assert chords_by_numeral[numeral].role == "signature", mode
        assert numeral in [n for n, _ in home_suggestions(mode)], mode
        back = [n.numeral for n in chords_by_numeral[numeral].next_chords]
        assert back[0] in ("I", "i"), mode  # first suggestion: straight home
    roles = [c.role for c in chord_map("bright", "C", 3, 1).chords]
    assert "signature" not in roles  # a major key has no signature chord


def test_natural_minor_climbs_home_by_vi_and_vii():
    # The minor-key cadence: VI, VII, i. A C major, B flat major, then C minor.
    for mode in ("dark", "cinematic"):
        assert [n for n, _ in home_suggestions(mode)][:2] == ["VI", "VII"]
        vi = chord(mode, "C", 68)  # A flat
        assert vi.next_chords[0].numeral == "VII"
        vii = chord(mode, "C", 70)  # B flat
        assert (vii.role, vii.next_chords[0].numeral) == ("rise", "i")
        assert vii.next_chords[0].reason == "resolves home"


def test_a_minor_v_is_never_called_tension():
    # Only a major V (with the note a half step below home) pulls home hard.
    for mode in MODES:
        for c in chord_map(mode, "C", 3, 1).chords:
            if c.numeral == "v":
                assert c.role == "drift", mode
            for n in c.next_chords:
                if n.numeral == "v":
                    assert "tension" not in n.reason, (mode, c.numeral)


def test_diminished_chords_are_never_a_lift_or_a_signature():
    for mode in MODES:
        for c in chord_map(mode, "C", 3, 1).chords:
            if "°" in c.numeral:
                assert c.role in ("edge", "on the way"), (mode, c.numeral)
            for n in c.next_chords:
                if "°" in n.numeral:
                    assert "lift" not in n.reason and "pop" not in n.reason, mode


def test_tense_suggests_the_real_v_from_home():
    assert home_suggestions("tense", "A") == [
        ("iv", "sinks deeper"),
        ("V", "builds tension"),
        ("VI", "warms up"),
    ]


# Note names. Each scale uses the letters A to G once each, as on sheet music, so a
# chord reads as every other letter: D Lydian has G#, not Ab.
#   key: natural (D, E) | with a sharp (C#, F#) | with a flat (Ab, Eb, Bb)
#   scale: each of the 7     note: in the scale | outside it | a double sharp or flat
LETTER_PITCH = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def pitch_of(name):
    """Which of the 12 notes a name sounds as: "G#" is 8, "B#" is 0, "Cb" is 11."""
    return (LETTER_PITCH[name[0]] + name.count("#") - name[1:].count("b")) % 12


def spelled_scale(mode, key):
    names = chord_map(mode, key, 3, 1).note_names
    home = KEYS.index(key)
    return " ".join(names[(home + i) % 12] for i in SCALES[RECIPES[mode].scale])


@pytest.mark.parametrize(
    ("mode", "key", "scale"),
    [
        ("dreamy", "D", "D E F# G# A B C#"),  # Soft rain: G#, not Ab
        ("tense", "C#", "C# D# E F# G# A B#"),  # Storm warning: B#, not C
        ("bright", "F#", "F# G# A# B C# D# E#"),
        ("dark", "Ab", "Ab Bb Cb Db Eb Fb Gb"),
        ("hopeful", "Eb", "Eb F G Ab Bb C Db"),
        ("jazzy", "Bb", "Bb C Db Eb F G Ab"),
        ("mysterious", "E", "E F G A B C D"),
    ],
)
def test_scales_are_spelled_as_on_sheet_music(mode, key, scale):
    assert spelled_scale(mode, key) == scale


def test_every_scale_in_every_key_uses_each_letter_once():
    for scale, key in product(SCALES, KEYS):
        names = chords.note_names(key, scale)
        assert [pitch_of(name) for name in names] == list(range(12)), (key, scale)
        assert all(len(name) <= 2 for name in names), (key, scale)  # no ## or bb
        home = KEYS.index(key)
        assert names[home] == key  # the home note keeps the key's own name
        letters = {names[(home + interval) % 12][0] for interval in SCALES[scale]}
        if (key, scale) not in (("C#", "Lydian"), ("Ab", "Phrygian")):
            assert len(letters) == 7, (key, scale)


def test_a_double_sharp_or_flat_gets_its_plain_name():
    # Only 2 of the 84 scales would need one: C# Lydian's F## and Ab Phrygian's Bbb.
    assert spelled_scale("dreamy", "C#") == "C# D# E# G G# A# B#"
    assert spelled_scale("mysterious", "Ab") == "Ab A Cb Db Eb Fb Gb"


def test_notes_outside_the_scale_lean_the_way_the_scale_does():
    sharps = chord_map("dreamy", "D", 3, 1).note_names  # D Lydian: F# G# C#
    assert (sharps[3], sharps[10]) == ("D#", "A#")
    flats = chord_map("dark", "F", 3, 1).note_names  # F minor: Ab Bb Db Eb
    assert (flats[6], flats[9], flats[11]) == ("Gb", "A", "B")
    # Neither: the key menu's names, as before.
    plain = chord_map("bright", "C", 3, 1).note_names
    assert [plain[i] for i in (1, 3, 6, 8, 10)] == ["C#", "Eb", "F#", "Ab", "Bb"]
