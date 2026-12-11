# Fonts

The interface fonts, so the page never asks Google's servers for them and still looks
right offline.

| Family           | Weights            | Licence                                             |
| ---------------- | ------------------ | --------------------------------------------------- |
| Barlow           | 400, 500, 600      | SIL Open Font License 1.1, in `OFL-Barlow.txt`      |
| Barlow Condensed | 500, 600, 700, 800 | the same licence (it is part of the Barlow project) |

- **Source:** Google Fonts' WOFF2 files, in the latin and latin-ext subsets.
- **Fetched on:** 4 December 2026, with `impeccable font-fetch "Barlow" --weights 400,500,600` and `impeccable font-fetch "Barlow Condensed" --weights 500,600,700,800`.
- **Licence text:** from github.com/google/fonts, `ofl/barlow/OFL.txt`. The copy for Barlow Condensed is identical.

`fonts.css` holds the `@font-face` rules. Both pages import it: `main.tsx` (the app) and
`landing/main.tsx`.

## The moods' lettering

Each mood's name is lettered in its own face, as in the design mockup. Only Google
Fonts' basic-Latin file of each is kept, unmodified, since the names are plain English.
`moods.css` holds their `@font-face` rules.

| Mood       | Family           | Style      | Licence                                           |
| ---------- | ---------------- | ---------- | ------------------------------------------------- |
| dreamy     | Instrument Serif | italic 400 | SIL OFL 1.1, `moods/LICENSE-Instrument-Serif.txt` |
| bright     | Unbounded        | 800        | SIL OFL 1.1, `moods/LICENSE-Unbounded.txt`        |
| hopeful    | Fraunces         | 600        | SIL OFL 1.1, `moods/LICENSE-Fraunces.txt`         |
| lofi       | Space Mono       | 700        | SIL OFL 1.1, `moods/LICENSE-Space-Mono.txt`       |
| jazzy      | DM Serif Display | italic 400 | SIL OFL 1.1, `moods/LICENSE-DM-Serif-Display.txt` |
| dark       | Bodoni Moda      | italic 500 | SIL OFL 1.1, `moods/LICENSE-Bodoni-Moda.txt`      |
| mysterious | Cinzel           | 500        | SIL OFL 1.1, `moods/LICENSE-Cinzel.txt`           |
| tense      | Anton            | 400        | SIL OFL 1.1, `moods/LICENSE-Anton.txt`            |
| cinematic  | Syncopate        | 700        | Apache License 2.0, `moods/LICENSE-Syncopate.txt` |

- **Fetched on:** 4 December 2026, with `impeccable font-fetch "<Family>" --weights <weight>`, adding `--italic` for the italic faces.
- **Licences:** from github.com/google/fonts (`ofl/<family>/OFL.txt`, or `apache/syncopate/LICENSE.txt`).
