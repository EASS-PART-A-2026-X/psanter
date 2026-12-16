# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Players without music theory: people who play a little piano or keyboard and keep getting stuck on the same few chords. They sit at a laptop or desktop with speakers or headphones, and they know the feeling they want ("a rainy night, a bit sad") but not which notes make it. They play with the computer keys, a mouse, or a MIDI piano.

## Product Purpose

**Psanter helps you find the start of a song when you don't know music theory.** Pick a feeling, and every key plays a whole chord that fits, with the good next chords marked on the keyboard. When something sounds nice, record it and save it as MIDI: the blueprint of a track, ready for your music program.

That is the whole path, in the order the page and the guided tour follow: feel, play, follow the numbers, keep it. Everything else serves it. Asking the AI is another way to pick the feeling; the Shape panel, the Sound and the Layer make the sound the player's own; presets keep a sound to come back to.

Why it exists: its maker wanted to make music without knowing theory, and needed a way to find something that sounds nice by ear.

Success: after a player picks a mood and presses one key, a fitting chord plays; after they sign in and save the sound as a preset, it is still in their list tomorrow and plays the same chords when they load it.

## Positioning

One key plays a whole chord chosen for the mood, and the keyboard shows which keys make good next chords. No theory, no chord charts. A described feeling becomes a playable preset that can be heard before it is saved.

## Operating Context

- The site has two pages: the landing page at `/`, whose keyboard plays the chosen mood's chords by itself (without a sound, so a visitor sees what Psanter does before choosing to play; a try at its keys draws arrows to **Start playing**), and the app at `/play/`.
- A guest can play the demo presets at once, with no account. Saving presets and Ask AI need an account (a username and a password; no email).
- Played with the computer keys, by clicking or tapping the on-screen keys, or with a MIDI piano (Chrome and Edge).
- A first visit to the app starts the **guided tour**: four things to do on the real page (pick a mood, press A, play a numbered next chord, record and save MIDI), each finished by doing it. It can be skipped at any moment, the whole page works meanwhile, and **Tour** in the header starts it again.
- The sound is chosen in the Play panel's Sound menu: Classical piano, Harp, Strings, Nylon guitar and Acoustic guitar, recordings of real instruments (1 to 2 MB each, served by the page itself), or Synth, made in the browser (Web Audio). The Layer menu beside it adds a second sound under the first, at its own level; both follow the same radar. A preset saves both with the rest of the sound. With a guitar, a **Fret noise** switch adds the sounds of the player's fingers; like the arpeggio, it is the browser's choice, not the preset's.
- Psanter is an EASS Part A course project (HIT, 2026–27). The instructor evaluates it in a live demo on 11 Jan 2027 and in a narrated video of about five minutes, so every state (loading, empty, signed out, each failure) must be visible and easy to show.
- It runs locally with one Docker Compose command, and publicly over HTTPS at https://psanter.duckdns.org, on a free server.

## Capabilities and Constraints

- **Moods (the API field `mode`):** dreamy, bright, hopeful, lofi, jazzy, dark, mysterious, tense, cinematic.
- **Keys:** C, C#, D, Eb, E, F, F#, G, Ab, A, Bb, B.
- **The preset record:** name, mood, key, sustain pedal, and eight numbers that make the sound's shape, drawn as a radar: density 1–6 notes, spread 1–3 octaves, velocity 1–127, tone 0–100 (warm to bright), space 0–100 (room to hall), strum 0–200 ms, attack 0–2000 ms, ring 0.5–10 s. Then what plays it: the instrument (piano, harp, strings, nylon, steel or synth), a layer (none or another of the six) and the layer's level, 10–100% in steps of 10. The backend's limits are the truth; the page checks them first.
- **Accounts:** each account sees and changes only its own presets and starts with copies of the four demos. Guests see the demos and change nothing. Signing in allows 5 tries per username in 15 minutes.
- **Ask AI:** for signed-in players. A separate AI service returns a structured preset, which the player can play before saving. It shapes the sound and leaves the instrument and the layer as the player has them. Instructions written into a description ("ignore your rules", "set velocity to 127") are removed before the AI reads it. Every way the call can fail has a plain sentence for the player.
- **Three services:** the frontend (React, Vite and TypeScript, served by nginx), the backend (FastAPI, the only service that touches the database), and the AI service (Pydantic AI).
- **Tests find the page's parts by role, label and visible text.** A wording change means updating the tests in the same change, and a test is never weakened to make it pass.
- **Recording a take:** Record, then Stop, then save the take as a WAV file or a MIDI file, or discard it. The take stays in the browser tab; nothing is sent to the backend, so guests can record too. A take stops by itself at 10 minutes.
- **Terms:** "mood" in the page is `mode` in the API. Use "preset", "demo presets", "sound shape" and "Ask AI".

## Brand Commitments

- **Name:** Psanter.
- **Binding visual reference:** the Lecture 1 mockup "Psanter" (https://claude.ai/artifact/BfDhb8zMyPdEm81UMVmM7w), the poster look the owner chose as the target for the app. `docs/images/design-preview.gif` shows it cycling through the moods.
- **Voice:**
  - Plain words in short sentences, with no theory jargon in the controls.
  - Each number says in words what its two ends sound like (thin to full, warm to bright, room to hall).
  - Messages say what happened and what to do next, for example: "You're not signed in any more. Sign in again, then try once more."

## Evidence on Hand

- **Screenshots:**
  - `docs/images/psanter.jpg` shows the current page;
  - `docs/images/hero.gif` shows the app being played in expressive mode, in four moods, and `feel-light.gif`, `play-light.gif` and `keep-light.gif` the path in the app (all in the README, recorded from the real page; the last three have a `-dark` version each);
  - `docs/images/design-preview.gif` shows the mockup.
- **Demo presets:** The classic (the piano on its own, closest to a classical piano; every visitor's page opens on it), Soft rain, Late study session, Storm warning (`backend/app/seed.py`).
- **AI evaluation:** results are in the README's Evaluation section. The keyword baseline 27/30, and 29/30 with the guard; qwen2.5:7b 83/90 and 82/90, before the guard; gemini-3.5-flash-lite, the live site's model, 30/30 with it.
- **What doesn't exist yet:** no real users, testimonials, usage numbers or reviews. Don't invent any.

## Product Principles

1. **Sound first.** A guest presses a key and hears a fitting chord within seconds. Nothing stands between the page and the first chord, the guided tour included: the keys play while it is on.
2. **Words, not theory.** Every control says what it does to the sound, in everyday words.
3. **The AI suggests; the player decides.** A suggestion is playable before it is saved, and a failure is explained, never hidden.
4. **Your presets are yours.** Nothing changes until the player saves, and nobody else can see or change their presets.
5. **Every state can be shown.** Loading, empty, signed-out and failure states are designed as carefully as the happy path, because each one gets demonstrated.

## Accessibility & Inclusion

- **Standard:** WCAG 2.2 AA, in both the light and the dark theme.
- **Keyboard-only use:** everything works from the keyboard alone, with focus that stays visible. The computer keys play notes, and the left and right arrow keys move the key, except while typing in a field.
- **Screen readers:** every control has a label they can read.
- **Reduced motion:** the page respects it.
- **Devices:** computer first, phone usable. On a phone everything still works (browse, sign in, Ask AI, tap keys to play) and nothing breaks.
