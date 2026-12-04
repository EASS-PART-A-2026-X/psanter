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

`fonts.css` holds the `@font-face` rules, and `main.tsx` imports it.
