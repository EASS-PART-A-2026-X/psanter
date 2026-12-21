# Piano recordings

The **Classical piano** sound plays these recordings of a real grand piano. The page
serves them itself, so playing never depends on another site.

- **What:** 29 notes of the Salamander Grand Piano V3, a Yamaha C5 recorded by
  Alexander Holm: every third note (C, D#, F# and A) from C1 to C8, at one strength.
  A note between two recordings plays the nearest one, tuned by one semitone at most.
- **Licence:** Creative Commons Attribution 3.0 Unported (CC BY 3.0), in
  `LICENSE-Salamander-Grand-Piano.txt`. The landing page and the project's README
  credit Alexander Holm.
- **Original recordings:** <https://archive.org/details/SalamanderGrandPianoV3>; the
  licence text is from <https://github.com/sfzinstruments/SalamanderGrandPiano>.
- **These files:** the Tone.js project's MP3 copies of those recordings
  (<https://github.com/Tonejs/audio/tree/master/salamander>), unmodified. File names write a sharp
  as `s`: `Ds4.mp3` is D#4.
- **Fetched on:** 5 December 2026, with `curl`, one file per note.

`src/instruments.ts` loads them; `src/sound.ts` plays them.
