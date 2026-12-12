---
version: 1
slug: "frontend-src-landing-landing-tsx"
primary_target: "frontend/src/landing/Landing.tsx"
related_targets: ["frontend/index.html","frontend/src/landing/landing.css"]
---

# Surface: the Psanter landing page

**Mode:** Persuade. The visitor's success: they hear a chord on this page, understand what Psanter does, and go to the app.

**Scope:** the landing page at `/` (`frontend/index.html`, `frontend/src/landing/`). The app moves to `/play/` and keeps its own surface brief.

**Build path:** code-led (no image generation). The owner locked the "playable bill" sketch on 7 Dec 2026 (`.impeccable/mocks/decision/playable-bill.html`, not committed).

**Decided by the owner on 7 Dec 2026:**
- The landing lives at `/`, the app at `/play/`.
- Players first; lower down, a short section on how it's built, for the instructor.
- The main button is **Start playing** (the app as a guest). **Create an account** is the second button and opens the app with the account menu open.

**Audience and job:** a player without music theory, or the instructor at the demo, on a laptop with sound. They should believe "one key plays a whole chord that fits the mood" because they just did it.

**Proof on hand:** the page itself plays (the real chord map from the backend, the real piano). The 7 Dec 2026 evaluation row (Gemini, 30 of 30 checks), three services, tests in CI. No users, reviews or usage numbers exist: invent none. Any example of an Ask AI answer is labelled as an example.

**Constraints:**
- The backend and its API don't change. The landing asks only for `GET /chord-map`, through `api.ts`.
- Page tests find parts by role, label and visible text.
- WCAG 2.2 AA in light and dark; keyboard only; reduced motion; a phone gets one octave.

**Changed by the owner later on 7 Dec 2026 (pull requests 64 and 65).** These replace the parts below where they differ.
- **The keyboard plays by itself, without sound:** the mood's home chord, then one of its three next chords, with an effect of the mood's own. **Pause** stops it. The visitor sees what Psanter does here and hears it in the app.
- **Its keys don't play:** a click on one, or one of the app's letter keys, draws thin arrows from it to **Start playing**.
- **Create an account** and **Sign in** open a window on this page, and lead into the app signed in.

**Changed by the owner on 12 Dec 2026.** "How it's built" keeps only the three services: the four facts under them (Docker, the evaluation, CI, the course) read as a course report on a page for players. The evaluation and CI stay in the README; one line in the footer says it is a student project for EASS Part A at HIT.

## Direction contract

THESIS: The poster is the instrument. The first screen ends in a real keyboard that plays a whole chord per key in the mood shown, so the visitor hears Psanter before reading about it. It refuses the category's split hero with a screenshot over a row of feature cards.

OWN-WORLD: The app's printed playbill: grained paper (night paper in dark), ink, brass double rules, black slanted tag labels, chamfered plates, Barlow Condensed block capitals, one mood ink at a time. Each mood's name is lettered in its own face over sunburst rays and halftone dots. Ivory keys, each aged its own tint, on an ebony frame.

STORY: The visitor reads one line ("Play a feeling. One key, a whole chord."), presses a key and hears the mood's chord, with the three good next chords marked. They change the mood and hear the difference. They go to **Start playing**, or **Create an account** to keep sounds. Further down: the nine moods, Ask AI, keeping sounds, then how it's built.

FIRST VIEWPORT: Header: logo and PSANTER at left; Sign in and the theme switch at right. Left 60%: the mood's name lettered huge over rays and halftone, then the mood line ("Open and floating · in D") and the nine-mood picker. Right 35%: the condensed-capitals headline, a brass double rule, a two-line lead, **Start playing** (mood ink, the world's offset shadow) beside **Create an account**. Bottom third, edge to edge: the PLAY tag and hint, then a two-octave keyboard (C4 to C6, letters A to ;), with next-chord notes under it after a chord. At 1366x768 the keys are in the first screen.

FORM: the playable bill, position 1 of 7 on my ordered list. seed:293b4a37e04f2a3a

Signature interaction: a key press plays the mood's chord, lights its notes and marks the three next keys; a new mood re-letters the title in its own face and re-inks the page. Motion: only the title's entrance on a mood change, as in the app; no scroll-triggered entrances.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
