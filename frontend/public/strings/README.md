# Strings recordings

The **Strings** sound plays these recordings of string players holding long notes
with vibrato, as an orchestra's strings do: a double bass for the lowest notes, a
section of cellos for the low and middle ones, and a section of violins above. The
page serves them itself, so playing never depends on another site.

- **What:** 18 notes from F#1 to D6, two to four semitones apart, at the softer of the
  recorded strengths. A note between two recordings plays the nearest one, tuned by two
  semitones at most. The recordings' own file names call middle C "C3"; the
  table uses the usual name, C4.
- **Licence:** CC0 1.0 Universal, a public-domain dedication, in
  `LICENSE-VSCO-2-CE.txt`. Versilian Studios asks for credit and a link, given here and
  in the project's README: VSCO 2: Community Edition by Versilian Studios (Sam Gossner),
  <https://versilian-studios.com/vsco-community/>.
- **Original recordings:** the folders `Strings/Solo Contrabass/SusVib`,
  `Strings/Cello Section/susvib` and `Strings/Violin Section/susVib` of
  <https://github.com/sgossner/VSCO-2-CE>, at commit `440300901dfe`.
- **These files:** converted with ffmpeg 9.0 to 96 kbps MP3. A bowed note swells in
  for up to two seconds, so each file starts where its note has reached 60% of its
  steady level, keeps 4.5 seconds and ends with a 0.2 s fade. A note can ring for up to
  10 seconds, so the page repeats the part from 1.0 to 4.0 s, blended across the join.
  The recordings are within 8 cents of A = 440 Hz and were not retuned. File names
  write a sharp as `s`.
- **Fetched on:** 6 December 2026.

| File      | Note | Played by      | Made from                       | Starts at | Off pitch by |
| --------- | ---- | -------------- | ------------------------------- | --------- | ------------ |
| `Fs1.mp3` | F#1  | double bass    | `BKCtbss_SusVib_F#0_v1_rr1.wav` | 0.03 s    | -6 cents     |
| `As1.mp3` | A#1  | double bass    | `BKCtbss_SusVib_A#0_v1_rr1.wav` | 0.14 s    | -8 cents     |
| `C2.mp3`  | C2   | cello section  | `susvib_C1_v1_1.wav`            | 1.50 s    | +2 cents     |
| `E2.mp3`  | E2   | cello section  | `susvib_E1_v1_1.wav`            | 0.33 s    | +1 cents     |
| `G2.mp3`  | G2   | cello section  | `susvib_G1_v1_1.wav`            | 0.37 s    | +1 cents     |
| `B2.mp3`  | B2   | cello section  | `susvib_B1_v1_1.wav`            | 0.35 s    | +4 cents     |
| `D3.mp3`  | D3   | cello section  | `susvib_D2_v1_1.wav`            | 0.56 s    | +5 cents     |
| `F3.mp3`  | F3   | cello section  | `susvib_F2_v1_1.wav`            | 0.21 s    | +0 cents     |
| `A3.mp3`  | A3   | violin section | `VlnEns_susVib_A2_v1.wav`       | 1.33 s    | -4 cents     |
| `B3.mp3`  | B3   | violin section | `VlnEns_susVib_B2_v1.wav`       | 1.94 s    | -1 cents     |
| `D4.mp3`  | D4   | violin section | `VlnEns_susVib_D3_v1.wav`       | 1.38 s    | -0 cents     |
| `Fs4.mp3` | F#4  | violin section | `VlnEns_susVib_F#3_v1.wav`      | 1.14 s    | +8 cents     |
| `A4.mp3`  | A4   | violin section | `VlnEns_susVib_A3_v1.wav`       | 1.12 s    | +6 cents     |
| `C5.mp3`  | C5   | violin section | `VlnEns_susVib_C4_v1.wav`       | 0.71 s    | -1 cents     |
| `E5.mp3`  | E5   | violin section | `VlnEns_susVib_E4_v1.wav`       | 0.89 s    | +2 cents     |
| `G5.mp3`  | G5   | violin section | `VlnEns_susVib_G4_v1.wav`       | 1.26 s    | -6 cents     |
| `B5.mp3`  | B5   | violin section | `VlnEns_susVib_B4_v1.wav`       | 1.21 s    | +3 cents     |
| `D6.mp3`  | D6   | violin section | `VlnEns_susVib_D5_v1.wav`       | 0.75 s    | -2 cents     |

`src/instruments.ts` loads them; `src/sound.ts` plays them.
