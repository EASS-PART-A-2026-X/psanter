"""Which notes play for each key of the keyboard. No database, no HTTP and no AI.

Notes are MIDI numbers: C4 (middle C) is 60, and one more is one piano key higher,
so 12 more is one octave higher.
"""

from dataclasses import dataclass
from typing import get_args

from app.models import Chord, ChordMap, Key, Mode, NextChord

KEYS: tuple[Key, ...] = get_args(Key)  # "C" is 0, "C#" is 1, ... "B" is 11
FIRST_KEY, LAST_KEY = 36, 96  # C2 to C7: the keys the map covers
HIGHEST_NOTE = 108  # C8, the top of a piano: no chord goes above it

# A scale picks 7 of the 12 notes in an octave: semitones above the home note.
SCALES: dict[str, tuple[int, ...]] = {
    "Major": (0, 2, 4, 5, 7, 9, 11),
    "Lydian": (0, 2, 4, 6, 7, 9, 11),
    "Mixolydian": (0, 2, 4, 5, 7, 9, 10),
    "Dorian": (0, 2, 3, 5, 7, 9, 10),
    "Minor": (0, 2, 3, 5, 7, 8, 10),
    "Phrygian": (0, 1, 3, 5, 7, 8, 10),
    "Harmonic minor": (0, 2, 3, 5, 7, 8, 11),
}

# Note names. A scale uses each letter A to G once, as on sheet music: D Lydian has
# G#, not Ab, and C# harmonic minor has B#, not C.
LETTERS = "CDEFGAB"
LETTER_PITCHES = (0, 2, 4, 5, 7, 9, 11)  # C D E F G A B: semitones above C
SHARP_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
FLAT_NAMES = ("C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B")


@dataclass(frozen=True)
class Recipe:
    """How a mode builds a chord."""

    scale: str  # a name in SCALES
    # Which notes to add, in order, counted in scale steps above the pressed note:
    # 0 is the note itself, 2 a third, 4 a fifth, 7 an octave, -7 an octave below.
    steps: tuple[int, ...]


RECIPES: dict[Mode, Recipe] = {
    "dreamy": Recipe("Lydian", (0, 4, 8, 2, 6, 10, 11, 13)),
    "bright": Recipe("Major", (0, 4, 2, 7, 9, 11, 14, 16)),
    "hopeful": Recipe("Mixolydian", (0, 4, 7, 2, 9, 11, 14, 6)),
    "lofi": Recipe("Major", (0, 2, 6, 8, 4, -7, 9, 11)),
    "jazzy": Recipe("Dorian", (0, 2, 6, 4, 8, 12, 9, 13)),
    "dark": Recipe("Minor", (0, 2, 4, -7, 7, 9, 11, 14)),
    "mysterious": Recipe("Phrygian", (0, 4, 1, 7, -7, 2, 8, 6)),
    "tense": Recipe("Harmonic minor", (0, 2, 4, 6, -7, 8, 9, 11)),
    "cinematic": Recipe("Minor", (0, -7, 4, 7, 9, 11, 14, -3)),
}
# Tried after a recipe's own steps, so a chord always reaches its density: every
# scale note within an octave.
EVERY_STEP = (1, 2, 3, 4, 5, 6, 7)

# Three common next chords for each place in a scale (0 is the home chord), with a
# few words on how the move feels. This is ordinary harmony, not AI. Each scale has
# its own table, because the same step lands on a different kind of chord in each:
# step 3 is the major IV in a major key but the tense iv° in Lydian.
Moves = dict[int, tuple[tuple[int, str], ...]]

# Major: the order of chord functions in Kostka and Payne's Tonal Harmony
# (I, then iii, vi, IV or ii, V or vii°, and home), plus V to vi, the deceptive
# cadence.
MAJOR_MOVES: Moves = {
    0: ((3, "lifts away from home"), (4, "builds tension"), (5, "turns wistful")),
    1: ((4, "sets up the way home"), (6, "leans toward home"), (3, "softer step")),
    2: ((5, "flows onward"), (3, "opens up"), (1, "keeps moving")),
    3: ((4, "pushes forward"), (0, "gentle return home"), (1, "smooth step")),
    4: ((0, "resolves home"), (5, "surprise turn"), (3, "eases back")),
    5: ((1, "keeps the story going"), (3, "classic pop move"), (4, "builds back up")),
    6: ((0, "resolves home"), (2, "stays unsettled"), (5, "darker turn")),
}

# Harmonic minor has a real V and vii°, as major does, so the same chart holds and
# the moves are the same; only the words change where a minor chord feels
# different (iv sinks where major's IV lifts).
HARMONIC_MINOR_MOVES: Moves = {
    0: ((3, "sinks deeper"), (4, "builds tension"), (5, "warms up")),
    1: ((4, "sets up the way home"), (6, "leans toward home"), (3, "softer step")),
    2: ((5, "flows onward"), (3, "turns darker"), (1, "keeps moving")),
    3: ((4, "pushes forward"), (0, "gentle return home"), (1, "smooth step")),
    4: ((0, "resolves home"), (5, "surprise turn"), (3, "eases back")),
    5: ((1, "keeps the story going"), (3, "sinks deeper"), (4, "builds back up")),
    6: ((0, "resolves home"), (2, "stays unsettled"), (5, "darker turn")),
}

# The modes and natural minor follow Open Music Theory's "Modal schemas": each mode
# is heard through its signature chord, so home and that chord lead to each other.
# None of them leads to its diminished chord, and none leans on a minor v as if it
# pulled home like a major V.
NEXT_MOVES: dict[str, Moves] = {
    "Major": MAJOR_MOVES,
    "Harmonic minor": HARMONIC_MINOR_MOVES,
    # Natural minor (Aeolian): VI, VII, i is its cadence; VII rises home.
    "Minor": {
        0: ((5, "warms up"), (6, "steps down"), (3, "sinks deeper")),
        1: ((4, "moves on"), (6, "leans toward home"), (3, "softer step")),
        2: ((5, "flows onward"), (6, "keeps rising"), (3, "turns darker")),
        3: ((4, "moves on"), (6, "lifts toward home"), (0, "settles home")),
        4: ((0, "drifts home"), (5, "slips aside"), (3, "eases back")),
        5: ((6, "climbs toward home"), (3, "sinks deeper"), (0, "falls back home")),
        6: ((0, "resolves home"), (2, "opens out"), (5, "steps back down")),
    },
    # Lydian: I and the major II, a step above, rock back and forth.
    "Lydian": {
        0: ((1, "floats up"), (4, "opens wide"), (5, "turns wistful")),
        1: ((0, "drifts back home"), (4, "pushes forward"), (2, "keeps rising")),
        2: ((5, "flows onward"), (1, "steps back"), (0, "back home")),
        3: ((4, "resolves up"), (2, "slips down"), (0, "back home")),
        4: ((0, "resolves home"), (5, "surprise turn"), (1, "lifts again")),
        5: (
            (1, "keeps the story going"),
            (4, "builds back up"),
            (0, "drifts back home"),
        ),
        6: ((2, "flows onward"), (0, "rises home"), (5, "darker turn")),
    },
    # Mixolydian: the major VII, a step below home, goes home directly or by way
    # of IV (VII, IV, I).
    "Mixolydian": {
        0: ((6, "warm step down"), (3, "lifts away from home"), (4, "drifts away")),
        1: ((4, "moves on"), (3, "softer step"), (6, "leans toward home")),
        2: ((3, "resolves up"), (5, "darker turn"), (0, "back home")),
        3: ((0, "settles home"), (4, "moves on"), (1, "smooth step")),
        4: ((3, "eases back"), (0, "drifts home"), (5, "darker turn")),
        5: (
            (1, "keeps the story going"),
            (3, "classic pop move"),
            (6, "climbs toward home"),
        ),
        6: ((0, "resolves home"), (3, "the long way home"), (5, "darker turn")),
    },
    # Dorian: a minor home and the major IV rock back and forth.
    "Dorian": {
        0: ((3, "brightens"), (6, "steps down"), (1, "climbs a step")),
        1: ((0, "falls back home"), (2, "keeps climbing"), (4, "moves on")),
        2: ((3, "steps up"), (6, "opens out"), (0, "back home")),
        3: ((0, "settles home"), (6, "keeps rising"), (2, "steps down")),
        4: ((0, "drifts home"), (3, "eases back"), (6, "climbs on")),
        5: ((6, "resolves up"), (1, "keeps moving"), (0, "back home")),
        6: ((0, "resolves home"), (2, "opens out"), (3, "steps back")),
    },
    # Phrygian: the major II, a half step above home, falls back to it; iv, III,
    # II, i steps down to home one chord at a time.
    "Phrygian": {
        0: ((1, "dark half step up"), (6, "steps down"), (3, "sinks deeper")),
        1: ((0, "falls back home"), (2, "keeps climbing"), (6, "darker turn")),
        2: ((1, "steps down"), (5, "flows onward"), (0, "back home")),
        3: ((2, "steps down"), (0, "settles home"), (5, "opens wide")),
        4: ((5, "resolves up"), (0, "falls home"), (1, "slips aside")),
        5: ((6, "climbs toward home"), (1, "keeps the story going"), (3, "darkens")),
        6: ((0, "resolves home"), (2, "opens out"), (5, "steps back down")),
    },
}

# What each chord does in its scale, in a word, for the line above the keys. A
# mode's signature chord is the one that gives the mode its sound; diminished
# chords are "edge", except harmonic minor's ii°, which leads on to V like major's ii.
ROLES: dict[str, tuple[str, ...]] = {
    "Major": (
        "home",
        "on the way",
        "soft shade",
        "lift",
        "tension",
        "bittersweet",
        "edge",
    ),
    "Harmonic minor": (
        "home",
        "on the way",
        "eerie",
        "sinking",
        "tension",
        "bittersweet",
        "edge",
    ),
    "Minor": ("home", "edge", "daylight", "sinking", "drift", "bittersweet", "rise"),
    "Lydian": (
        "home",
        "signature",
        "soft shade",
        "edge",
        "tension",
        "bittersweet",
        "rise",
    ),
    "Mixolydian": (
        "home",
        "on the way",
        "edge",
        "lift",
        "drift",
        "bittersweet",
        "signature",
    ),
    "Dorian": ("home", "on the way", "daylight", "signature", "drift", "edge", "rise"),
    "Phrygian": (
        "home",
        "signature",
        "daylight",
        "sinking",
        "edge",
        "bittersweet",
        "rise",
    ),
}
NUMERALS = ("I", "II", "III", "IV", "V", "VI", "VII")


def scale_note(home: int, scale: tuple[int, ...], degree: int) -> int:
    """The note `degree` scale steps above the home note. Degree 7 is an octave up."""
    octave, step = divmod(degree, 7)
    return home + 12 * octave + scale[step]


def degree_at_or_below(home: int, scale: tuple[int, ...], note: int) -> int:
    """The scale degree of `note`, or of the nearest scale note below it."""
    octave, semitones = divmod(note - home, 12)
    step = max(i for i, interval in enumerate(scale) if interval <= semitones)
    return 7 * octave + step


def numeral(scale: tuple[int, ...], step: int) -> str:
    """The Roman numeral of the chord on a scale step: "ii" is minor, "vii°" diminished."""
    third = (scale[(step + 2) % 7] - scale[step]) % 12
    fifth = (scale[(step + 4) % 7] - scale[step]) % 12
    name = NUMERALS[step]
    if third == 3 and fifth == 6:
        return name.lower() + "°"
    if third == 4 and fifth == 8:
        return name + "+"
    return name.lower() if third == 3 else name


def chord_notes(
    home: int, recipe: Recipe, degree: int, density: int, spread: int
) -> list[int]:
    """The `density` notes of the chord on a scale degree, low to high."""
    scale = SCALES[recipe.scale]
    root = scale_note(home, scale, degree)
    # Spread 1 keeps everything in the octave above the root. Wider spreads may
    # also add a bass note below it and reach `spread` octaves above it.
    lowest = root if spread == 1 else root - 12
    highest = min(root + 12 * spread, HIGHEST_NOTE)
    notes: list[int] = []
    for step in recipe.steps + EVERY_STEP:
        if len(notes) == density:
            break
        note = scale_note(home, scale, degree + step)
        if spread == 3 and step > 0 and len(notes) % 2 == 1:
            note += 12  # open voicing: every second added note goes up an octave
        while note < lowest:
            note += 12
        while note > highest:
            note -= 12
        if note not in notes:
            notes.append(note)
    return sorted(notes)


def next_chords(home: int, scale_name: str, degree: int, root: int) -> list[NextChord]:
    """Three good chords to play after this one, as keys near the pressed one."""
    scale = SCALES[scale_name]
    suggestions = []
    for target, reason in NEXT_MOVES[scale_name][degree % 7]:
        pitch_class = (home + scale[target]) % 12  # which of the 12 note names
        press = root + (pitch_class - root) % 12  # the first such key at or above
        if press - root > 6:
            press -= 12  # the one below is nearer
        if press < FIRST_KEY:
            press += 12
        if press > LAST_KEY:
            press -= 12
        suggestions.append(
            NextChord(press=press, numeral=numeral(scale, target), reason=reason)
        )
    return suggestions


def note_names(key: Key, scale_name: str) -> list[str]:
    """What each of the 12 notes is called in this key and scale, from C: in C#
    harmonic minor, 0 is "B#", 1 is "C#", 2 is "D" and so on."""
    scale = SCALES[scale_name]
    home = KEYS.index(key)
    first_letter = LETTERS.index(key[0])
    spelled: dict[int, str] = {}
    for step, interval in enumerate(scale):
        pitch_class = (home + interval) % 12
        letter = LETTERS[(first_letter + step) % 7]
        # How far the note is from its letter's own note: 1 is a sharp, -1 a flat.
        shift = (pitch_class - LETTER_PITCHES[LETTERS.index(letter)] + 6) % 12 - 6
        if abs(shift) <= 1:  # a double sharp or flat gets its plain name below
            spelled[pitch_class] = letter + {1: "#", 0: "", -1: "b"}[shift]
    # The notes outside the scale lean its way: sharps if it has more sharps than
    # flats, flats if more flats, and otherwise the key menu's names.
    sharps = sum(name.endswith("#") for name in spelled.values())
    flats = sum(name.endswith("b") for name in spelled.values())
    plain = SHARP_NAMES if sharps > flats else FLAT_NAMES if flats > sharps else KEYS
    return [spelled.get(pitch_class, plain[pitch_class]) for pitch_class in range(12)]


def chord_map(mode: Mode, key: Key, density: int, spread: int) -> ChordMap:
    """Every chord for these settings: one for each key from C2 to C7."""
    recipe = RECIPES[mode]
    scale = SCALES[recipe.scale]
    home = KEYS.index(key)
    chords = []
    for pressed in range(FIRST_KEY, LAST_KEY + 1):
        degree = degree_at_or_below(home, scale, pressed)
        root = scale_note(home, scale, degree)
        chords.append(
            Chord(
                pressed=pressed,
                root=root,
                numeral=numeral(scale, degree % 7),
                role=ROLES[recipe.scale][degree % 7],
                notes=chord_notes(home, recipe, degree, density, spread),
                next_chords=next_chords(home, recipe.scale, degree, root),
            )
        )
    return ChordMap(
        mode=mode,
        key=key,
        density=density,
        spread=spread,
        scale=f"{key} {recipe.scale}",
        note_names=note_names(key, recipe.scale),
        chords=chords,
    )
