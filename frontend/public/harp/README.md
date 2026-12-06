# Harp recordings

The **Harp** sound plays these recordings of a concert harp. The page serves them
itself, so playing never depends on another site.

- **What:** 23 notes from E1 to F7, two to four semitones apart (E, G, B, D, F, A, C…),
  plucked once each, mostly at medium strength (E1, D7 and F7 louder, G1 softer). A
  note between two recordings plays the nearest one, tuned by two semitones at most.
- **Licence:** CC0 1.0 Universal, a public-domain dedication, in
  `LICENSE-VSCO-2-CE.txt`. Versilian Studios asks for credit and a link, given here and
  in the project's README: VSCO 2: Community Edition by Versilian Studios (Sam Gossner),
  <https://versilian-studios.com/vsco-community/>.
- **Original recordings:** the folder `Strings/Harp` of
  <https://github.com/sgossner/VSCO-2-CE>, at commit `440300901dfe`.
- **These files:** converted with ffmpeg 9.0 to 96 kbps MP3. Each starts where its
  sound starts and ends where it has died away (at most 10 seconds), with a 0.2 s fade.
  The recordings are a little flat, by up to 29 cents (a cent is a hundredth of a
  semitone), so each is retuned to A = 440 Hz, the pitch the other sounds use. File
  names write a sharp as `s`.
- **Fetched on:** 6 December 2026.

| File     | Note | Made from          | Starts at | Length  | Off pitch by |
| -------- | ---- | ------------------ | --------- | ------- | ------------ |
| `E1.mp3` | E1   | `KSHarp_E1_f.wav`  | 0.00 s    | 10.00 s | -8 cents     |
| `G1.mp3` | G1   | `KSHarp_G1_mp.wav` | 0.00 s    | 6.85 s  | -21 cents    |
| `B1.mp3` | B1   | `KSHarp_B1_mf.wav` | 0.00 s    | 10.00 s | -13 cents    |
| `D2.mp3` | D2   | `KSHarp_D2_mf.wav` | 0.00 s    | 9.93 s  | -7 cents     |
| `F2.mp3` | F2   | `KSHarp_F2_mf.wav` | 0.00 s    | 10.00 s | -8 cents     |
| `A2.mp3` | A2   | `KSHarp_A2_mf.wav` | 0.00 s    | 10.00 s | +0 cents     |
| `C3.mp3` | C3   | `KSHarp_C3_mf.wav` | 0.00 s    | 9.06 s  | -2 cents     |
| `E3.mp3` | E3   | `KSHarp_E3_mf.wav` | 0.04 s    | 10.00 s | -2 cents     |
| `G3.mp3` | G3   | `KSHarp_G3_mf.wav` | 0.06 s    | 9.17 s  | -3 cents     |
| `B3.mp3` | B3   | `KSHarp_B3_mf.wav` | 0.03 s    | 10.00 s | -10 cents    |
| `D4.mp3` | D4   | `KSHarp_D4_mf.wav` | 0.01 s    | 7.56 s  | -11 cents    |
| `F4.mp3` | F4   | `KSHarp_F4_mf.wav` | 0.01 s    | 8.20 s  | -1 cents     |
| `A4.mp3` | A4   | `KSHarp_A4_mf.wav` | 0.02 s    | 7.01 s  | -10 cents    |
| `C5.mp3` | C5   | `KSHarp_C5_mf.wav` | 0.02 s    | 6.91 s  | -8 cents     |
| `E5.mp3` | E5   | `KSHarp_E5_mf.wav` | 0.02 s    | 5.27 s  | -11 cents    |
| `G5.mp3` | G5   | `KSHarp_G5_mf.wav` | 0.01 s    | 3.47 s  | -7 cents     |
| `B5.mp3` | B5   | `KSHarp_B5_mf.wav` | 0.02 s    | 2.41 s  | -6 cents     |
| `D6.mp3` | D6   | `KSHarp_D6_mf.wav` | 0.01 s    | 1.77 s  | -6 cents     |
| `F6.mp3` | F6   | `KSHarp_F6_mf.wav` | 0.00 s    | 2.13 s  | -4 cents     |
| `A6.mp3` | A6   | `KSHarp_A6_mf.wav` | 0.03 s    | 1.13 s  | -16 cents    |
| `B6.mp3` | B6   | `KSHarp_B6_mf.wav` | 0.01 s    | 1.00 s  | -7 cents     |
| `D7.mp3` | D7   | `KSHarp_D7_f.wav`  | 0.05 s    | 0.69 s  | -8 cents     |
| `F7.mp3` | F7   | `KSHarp_F7_f.wav`  | 0.03 s    | 0.49 s  | -29 cents    |

`src/instruments.ts` loads them; `src/sound.ts` plays them.
