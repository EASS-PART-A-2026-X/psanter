# Fret noise recordings

The two guitars play these with their notes while **Fret noise** is on: the small sounds
a guitarist's fingers make. Other names for them are finger noise, string noise and, for
the slides, squeaks; General MIDI calls its own sound "Guitar Fret Noise".

| Files                                         | What                                | When it plays                          |
| --------------------------------------------- | ----------------------------------- | -------------------------------------- |
| `E2.mp3` `C3.mp3` `A3.mp3` `Ds4.mp3` `C5.mp3` | a string being let go, at that note | a key is released, once for each note  |
| `slide-1.mp3` to `slide-4.mp3`                | a finger sliding along the strings  | the hand moves to a chord further away |

- **Strings let go:** the files `e2`, `c3`, `a3`, `eb4` and `c5` `_release_rr1_1.wav` in
  `Samples/acoustic` of Shinyguitar by Karoryfer Lecolds (D. Smolken), an archtop guitar
  recorded through a microphone, <https://github.com/sfzinstruments/karoryfer.shinyguitar>,
  at commit `57243cca8527`.
- **Slides:** cut from "Fret Noise" by JohnLaVine333, <https://freesound.org/s/251763/>, an
  electric guitar from 1969: 2.03 to 2.28 s, 2.28 to 2.50 s, 2.86 to 3.06 s and 7.28 to
  7.46 s, without the part below 300 Hz. They are cut from the site's MP3 preview, which
  has little above 5 kHz.
- **Licence:** both are CC0 1.0 Universal, a public-domain dedication, in
  `LICENSE-CC0-1.0.txt`. No credit is asked for; it is given here and in the project's
  README.
- **These files:** mixed to mono, each scaled to the same loudest moment and converted
  with ffmpeg 9.0 to 96 kbps MP3.
- **Fetched on:** 16 December 2026.

`src/instruments.ts` loads them; `src/sound.ts` says when they play and how loud.
