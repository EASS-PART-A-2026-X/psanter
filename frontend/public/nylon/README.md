# Nylon guitar recordings

The **Nylon guitar** sound plays these recordings of a classical guitar with
nylon strings. The page serves them itself, so playing never depends on another site.

- **What:** 22 notes from E2 to A#5, two semitones apart, each plucked once with a finger.
  A note between two recordings plays the nearest one, tuned by a semitone.
- **Licence:** CC0 1.0 Universal, a public-domain dedication, in `LICENSE-CC0-1.0.txt`.
  No credit is asked for; it is given here and in the project's README: Meta Nylon Guitar,
  from Meta Open Sound, <https://github.com/facebookincubator/Meta-open-sound>.
- **Original recordings:** the 24-bit WAV files of the release `meta-nylon-guitar-v1.0.0`.
  Most notes were recorded on several strings; each file here is from the string a player
  would use near the middle of the neck.
- **These files:** mixed to mono and converted with ffmpeg 9.0 to 96 kbps MP3. Each
  starts where its sound starts and ends where it has died away (at most 10 seconds),
  with a 0.2 s fade. Each is retuned to A = 440 Hz, the pitch the other sounds use: the
  originals were off by up to 32 cents (a cent is a hundredth of a semitone). File names
  write a sharp as `s`.
- **Fetched on:** 16 December 2026.

| File      | Note | Made from                                           | Starts at | Length  | Off pitch by |
| --------- | ---- | --------------------------------------------------- | --------- | ------- | ------------ |
| `E2.mp3`  | E2   | `INSGuitarNylon_StringLowE_Vel01Finger_E2_01.wav`   | 0.00 s    | 9.08 s  | -10 cents    |
| `Fs2.mp3` | F#2  | `INSGuitarNylon_StringLowE_Vel01Finger_Fs2_01.wav`  | 0.00 s    | 4.95 s  | -17 cents    |
| `Gs2.mp3` | G#2  | `INSGuitarNylon_StringLowE_Vel01Finger_Gs2_01.wav`  | 0.01 s    | 10.03 s | +6 cents     |
| `As2.mp3` | A#2  | `INSGuitarNylon_StringLowE_Vel01Finger_As2_01.wav`  | 0.00 s    | 8.15 s  | -5 cents     |
| `C3.mp3`  | C3   | `INSGuitarNylon_StringA_Vel01Finger_C3_01.wav`      | 0.00 s    | 9.44 s  | -2 cents     |
| `D3.mp3`  | D3   | `INSGuitarNylon_StringA_Vel01Finger_D3_01.wav`      | 0.02 s    | 9.88 s  | -4 cents     |
| `E3.mp3`  | E3   | `INSGuitarNylon_StringA_Vel01Finger_E3_01.wav`      | 0.02 s    | 9.36 s  | -7 cents     |
| `Fs3.mp3` | F#3  | `INSGuitarNylon_StringD_Vel01Finger_Fs3_01.wav`     | 0.02 s    | 5.54 s  | -3 cents     |
| `Gs3.mp3` | G#3  | `INSGuitarNylon_StringD_Vel01Finger_Gs3_01.wav`     | 0.00 s    | 4.53 s  | +1 cents     |
| `As3.mp3` | A#3  | `INSGuitarNylon_StringD_Vel01Finger_As3_01.wav`     | 0.00 s    | 6.37 s  | -5 cents     |
| `C4.mp3`  | C4   | `INSGuitarNylon_StringG_Vel01Finger_C4_01.wav`      | 0.00 s    | 5.93 s  | -4 cents     |
| `D4.mp3`  | D4   | `INSGuitarNylon_StringG_Vel01Finger_D4_01.wav`      | 0.00 s    | 6.21 s  | -6 cents     |
| `E4.mp3`  | E4   | `INSGuitarNylon_StringB_Vel01Finger_E4_01.wav`      | 0.00 s    | 4.95 s  | -18 cents    |
| `Fs4.mp3` | F#4  | `INSGuitarNylon_StringB_Vel01Finger_Fs4_01.wav`     | 0.00 s    | 5.03 s  | -25 cents    |
| `Gs4.mp3` | G#4  | `INSGuitarNylon_StringB_Vel01Finger_Gs4_01.wav`     | 0.00 s    | 4.13 s  | -28 cents    |
| `As4.mp3` | A#4  | `INSGuitarNylon_StringHighE_Vel01Finger_As4_01.wav` | 0.00 s    | 2.06 s  | -21 cents    |
| `C5.mp3`  | C5   | `INSGuitarNylon_StringHighE_Vel01Finger_C5_01.wav`  | 0.00 s    | 2.07 s  | -17 cents    |
| `D5.mp3`  | D5   | `INSGuitarNylon_StringHighE_Vel01Finger_D5_01.wav`  | 0.00 s    | 1.49 s  | -30 cents    |
| `E5.mp3`  | E5   | `INSGuitarNylon_StringHighE_Vel01Finger_E5_01.wav`  | 0.01 s    | 1.61 s  | -23 cents    |
| `Fs5.mp3` | F#5  | `INSGuitarNylon_StringHighE_Vel01Finger_Fs5_01.wav` | 0.00 s    | 1.83 s  | -32 cents    |
| `Gs5.mp3` | G#5  | `INSGuitarNylon_StringHighE_Vel01Finger_Gs5_01.wav` | 0.00 s    | 1.19 s  | -27 cents    |
| `As5.mp3` | A#5  | `INSGuitarNylon_StringHighE_Vel01Finger_As5_01.wav` | 0.00 s    | 1.69 s  | -24 cents    |

`src/instruments.ts` loads them; `src/sound.ts` plays them. The noises of the player's
fingers are in `public/fret-noise/`.
