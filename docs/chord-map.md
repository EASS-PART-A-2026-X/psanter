# The chord map

Backend logic in `backend/app/chords.py`, with no AI and no database. `GET /chord-map` takes the four preset fields that decide the notes (`mode`, `key`, `density`, `spread`) and returns one chord for each of the 61 keys from C2 to C7. It works from those four values alone, so it also answers for a preset that isn't saved yet, and it saves nothing.

Notes are MIDI numbers: C4 (middle C) is 60, and one more is one piano key higher. With the server running, in any folder:

```bash
curl -sS "localhost:8000/chord-map?mode=bright&key=C&density=3&spread=1"
```

The reply has `"scale":"C Major"`, the scale's `note_names` and a `chords` list. The entry for middle C is:

```json
{"pressed": 60, "root": 60, "numeral": "I", "role": "home", "notes": [60, 64, 67],
 "next_chords": [{"press": 65, "numeral": "IV", "reason": "lifts away from home"},
                 {"press": 55, "numeral": "V", "reason": "builds tension"},
                 {"press": 57, "numeral": "vi", "reason": "turns wistful"}]}
```

So pressing C plays C, E and G (C major), and F, G and A are good keys to press next.

The rules, which the tests check (the first three for all 118,584 chords: every mode, key, density, spread and keyboard key):

- A chord has exactly `density` notes, low to high, all from the mode's scale. Each mode has a scale and an order for adding notes: `bright` uses the major scale and adds the fifth before the third; `dark` uses the minor scale and adds a bass note an octave below.
- A key that isn't in the scale plays the chord of the scale note just below it. In C major, C# plays the same chord as C, and `root` says which note that is.
- `spread` 1 keeps the chord in the octave above the root. Wider spreads may add a note below it and reach `spread` octaves above it, and at 3 every second note moves up an octave. No note goes above C8, the top of a piano.
- Each chord comes with three next chords: common moves in the mood's own scale, given as the nearest key to press, with a Roman numeral and a few words. A move that goes home says "home".
- Each chord has a `role`: one word for what it does in its scale, shown big above the keys.
- `note_names` names each of the 12 notes in the scale, from C. A scale uses each letter A to G once, as on sheet music, so a chord reads as every other letter: D Lydian has G#, not Ab, and C# harmonic minor has B#, not C (its V is G# B# D#). The notes outside the scale lean its way: sharps if it has more sharps than flats, flats if more flats, and otherwise C#, Eb, F#, Ab and Bb, as in the key menu. Only 2 of the 84 scales (7 scales in 12 keys) would need a double sharp or flat: C# Lydian's F## and Ab Phrygian's Bbb are written G and A. The page writes the octave number with the letter, as sheet music does: B#3 is the key also called C4, and Cb5 the key also called B4.
- The same four values always give the same map.

## Each scale moves its own way

The same place in a scale can hold a different kind of chord in each scale. The fourth note of C major carries F major, a gentle lift; the fourth note of C Lydian carries F# diminished, a tense chord. So each scale has its own table of moves and its own role words (`NEXT_MOVES` and `ROLES` in `chords.py`):

| Scale (moods) | From home it suggests | Why |
|---|---|---|
| Major (`bright`, `lofi`) | IV, V, vi | The textbook order: away from home, then V, then home. V to vi is the "surprise turn" (the deceptive cadence). |
| Harmonic minor (`tense`) | iv, V, VI | Like major, it has a real V, whose third is a half step below home, so V pulls home. |
| Minor (`dark`, `cinematic`) | VI, VII, iv | No real V: its v is minor and only drifts home. VI, VII, i is how minor climbs home. |
| Lydian (`dreamy`) | II, V, vi | Home and the major II, a step above it, rock back and forth. |
| Mixolydian (`hopeful`) | VII, IV, v | The major VII, a step below home, leads home directly or by way of IV. |
| Dorian (`jazzy`) | IV, VII, ii | A minor home and a major IV rock back and forth. |
| Phrygian (`mysterious`) | II, vii, iv | The major II, a half step above home, falls back to it. |

The chord that gives a mode its sound (Lydian's II, Mixolydian's VII, Dorian's IV, Phrygian's II) has the role "signature". A diminished chord is "edge" and is never suggested from home; in the modes and natural minor, no move leads to one. A minor v is "drift", never "tension".

Sources: the chord progression chart in Kostka, Payne and Almén, *Tonal Harmony* (major and minor); Open Music Theory's [Harmonic Functions](https://human.libretexts.org/Bookshelves/Music/Open_Music_Theory_1e/03:_Harmony/3.02:_Harmonic_Functions) and [Introduction to Harmony](https://viva.pressbooks.pub/openmusictheory/chapter/intro-to-harmony/) (why minor needs a major V to pull home); Open Music Theory's [Modal Schemas](https://viva.pressbooks.pub/openmusictheory/chapter/modal-schemas/) (the Lydian, Mixolydian, Dorian and Aeolian moves); [Phrygian mode](https://en.wikipedia.org/wiki/Phrygian_mode) (the major II).

In a URL, write `#` as `%23`: `key=F%23`. A bare `#` cuts the URL short, so `key=F#` is read as `key=F`.

The frontend's keyboard asks for the map once when one of the four values changes and then only looks notes up, so the sound starts with no delay.
