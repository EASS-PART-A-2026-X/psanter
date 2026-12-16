# Acoustic guitar recordings

The **Acoustic guitar** sound plays these recordings of a steel-string acoustic guitar. The page
serves them itself, so playing never depends on another site.

- **What:** 23 notes from E2 to C6, two semitones apart, each picked once at medium strength.
  A note between two recordings plays the nearest one, tuned by a semitone.
- **Licence:** CC0 1.0 Universal, a public-domain dedication, in `LICENSE-CC0-1.0.txt`.
  No credit is asked for; it is given here and in the project's README: Meta Steel Guitar,
  from Meta Open Sound, <https://github.com/facebookincubator/Meta-open-sound>.
- **Original recordings:** the 24-bit WAV files of the release `meta-steel-guitar-v1.0.0`.
  Most notes were recorded on several strings; each file here is from the string a player
  would use near the middle of the neck.
- **These files:** mixed to mono and converted with ffmpeg 9.0 to 96 kbps MP3. Each
  starts where its sound starts and ends where it has died away (at most 10 seconds),
  with a 0.2 s fade. Each is retuned to A = 440 Hz, the pitch the other sounds use: the
  originals were off by up to 7 cents (a cent is a hundredth of a semitone). File names
  write a sharp as `s`.
- **Fetched on:** 16 December 2026.

| File      | Note | Made from                                     | Starts at | Length  | Off pitch by |
| --------- | ---- | --------------------------------------------- | --------- | ------- | ------------ |
| `E2.mp3`  | E2   | `INSGuitarSteel_StringLowE_Vel02_E2_01.wav`   | 0.31 s    | 9.98 s  | -4 cents     |
| `Fs2.mp3` | F#2  | `INSGuitarSteel_StringLowE_Vel02_Fs2_01.wav`  | 0.04 s    | 7.15 s  | -1 cents     |
| `Gs2.mp3` | G#2  | `INSGuitarSteel_StringLowE_Vel02_Gs2_01.wav`  | 0.10 s    | 9.97 s  | +3 cents     |
| `As2.mp3` | A#2  | `INSGuitarSteel_StringLowE_Vel02_As2_01.wav`  | 0.07 s    | 9.24 s  | +7 cents     |
| `C3.mp3`  | C3   | `INSGuitarSteel_StringA_Vel02_C3_01.wav`      | 0.04 s    | 10.00 s | +0 cents     |
| `D3.mp3`  | D3   | `INSGuitarSteel_StringA_Vel02_D3_01.wav`      | 0.03 s    | 10.00 s | -1 cents     |
| `E3.mp3`  | E3   | `INSGuitarSteel_StringA_Vel02_E3_01.wav`      | 0.03 s    | 7.34 s  | -1 cents     |
| `Fs3.mp3` | F#3  | `INSGuitarSteel_StringD_Vel02_Fs3_01.wav`     | 0.04 s    | 6.45 s  | +0 cents     |
| `Gs3.mp3` | G#3  | `INSGuitarSteel_StringD_Vel02_Gs3_01.wav`     | 0.02 s    | 10.01 s | +2 cents     |
| `As3.mp3` | A#3  | `INSGuitarSteel_StringD_Vel02_As3_01.wav`     | 0.00 s    | 10.02 s | +3 cents     |
| `C4.mp3`  | C4   | `INSGuitarSteel_StringG_Vel02_C4_01.wav`      | 0.01 s    | 8.30 s  | +2 cents     |
| `D4.mp3`  | D4   | `INSGuitarSteel_StringG_Vel02_D4_01.wav`      | 0.01 s    | 8.35 s  | +4 cents     |
| `E4.mp3`  | E4   | `INSGuitarSteel_StringB_Vel02_E4_01.wav`      | 0.04 s    | 6.16 s  | +2 cents     |
| `Fs4.mp3` | F#4  | `INSGuitarSteel_StringB_Vel02_Fs4_01.wav`     | 0.02 s    | 8.84 s  | +6 cents     |
| `Gs4.mp3` | G#4  | `INSGuitarSteel_StringB_Vel02_Gs4_01.wav`     | 0.02 s    | 9.43 s  | +0 cents     |
| `As4.mp3` | A#4  | `INSGuitarSteel_StringHighE_Vel02_As4_01.wav` | 0.01 s    | 4.83 s  | -1 cents     |
| `C5.mp3`  | C5   | `INSGuitarSteel_StringHighE_Vel02_C5_01.wav`  | 0.05 s    | 4.29 s  | -2 cents     |
| `D5.mp3`  | D5   | `INSGuitarSteel_StringHighE_Vel02_D5_01.wav`  | 0.03 s    | 5.01 s  | -2 cents     |
| `E5.mp3`  | E5   | `INSGuitarSteel_StringHighE_Vel02_E5_01.wav`  | 0.03 s    | 4.29 s  | +4 cents     |
| `Fs5.mp3` | F#5  | `INSGuitarSteel_StringHighE_Vel02_Fs5_01.wav` | 0.01 s    | 4.13 s  | -4 cents     |
| `Gs5.mp3` | G#5  | `INSGuitarSteel_StringHighE_Vel02_Gs5_01.wav` | 0.01 s    | 4.55 s  | -2 cents     |
| `As5.mp3` | A#5  | `INSGuitarSteel_StringHighE_Vel02_As5_01.wav` | 0.01 s    | 3.73 s  | -3 cents     |
| `C6.mp3`  | C6   | `INSGuitarSteel_StringHighE_Vel02_C6_01.wav`  | 0.03 s    | 2.42 s  | -7 cents     |

`src/instruments.ts` loads them; `src/sound.ts` plays them. The noises of the player's
fingers are in `public/fret-noise/`.
