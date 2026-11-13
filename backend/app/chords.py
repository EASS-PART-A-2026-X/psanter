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

# Three common next chords for each place in the scale (0 is the home chord), with
# a few words on how the move feels. This is ordinary harmony, not AI.
NEXT_MOVES: dict[int, tuple[tuple[int, str], ...]] = {
    0: ((3, "lifts away from home"), (4, "builds tension"), (5, "turns wistful")),
    1: ((4, "sets up the way home"), (6, "leans toward home"), (3, "softer step")),
    2: ((5, "flows onward"), (3, "opens up"), (1, "keeps moving")),
    3: ((4, "pushes forward"), (0, "gentle return home"), (1, "smooth step")),
    4: ((0, "resolves home"), (5, "surprise turn"), (3, "eases back")),
    5: ((1, "keeps the story going"), (3, "classic pop move"), (4, "builds back up")),
    6: ((0, "resolves home"), (2, "stays unsettled"), (5, "darker turn")),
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


def next_chords(
    home: int, scale: tuple[int, ...], degree: int, root: int
) -> list[NextChord]:
    """Three good chords to play after this one, as keys near the pressed one."""
    suggestions = []
    for target, reason in NEXT_MOVES[degree % 7]:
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
                notes=chord_notes(home, recipe, degree, density, spread),
                next_chords=next_chords(home, scale, degree, root),
            )
        )
    return ChordMap(
        mode=mode,
        key=key,
        density=density,
        spread=spread,
        scale=f"{key} {recipe.scale}",
        chords=chords,
    )
