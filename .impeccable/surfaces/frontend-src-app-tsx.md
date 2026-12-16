---
version: 1
slug: "frontend-src-app-tsx"
primary_target: "frontend/src/App.tsx"
related_targets: []
---

# Surface: the Psanter app page

**Mode:** Operate. The player's job is to pick or describe a mood, press keys and hear chords that fit, shape the sound, and keep it as a preset.

**Scope:** the one app page, `frontend/src/App.tsx` and its components. The landing page is a separate surface (stage 7b).

**Build path:** code-led, since there's no image generation. The owner approves a clickable HTML preview of this page before the React code changes.

**States to design:**
- guest: demo presets, no saving, no Ask AI;
- signed in;
- loading;
- empty list;
- Ask AI waiting;
- every failure message: backend unreachable, no reply, preset gone, AI unavailable, AI answer unusable, AI too slow.

**Constraints:**
- Page tests find parts by role, label and visible text.
- The backend and its API don't change.
- Recording a take happens in the Play panel's tools row (Record, Stop with the running time, then Save audio, Save MIDI and Discard). Nothing about a take reaches the backend.
- The Play panel's tools row also holds the Sound menu (Classical piano, Harp, Strings, Nylon guitar, Acoustic guitar, Synth) and the Layer menu (None or a second sound, with a level slider from 10% to 100% beside it). Both menus have the buttons' block letters, 2px ink edge and 36px height; the slider is a 2px ink rule with a 12×22 block, and on a phone it sits under the Layer menu, lined up with it. Both are part of the sound on the table, so a preset saves them and loading it brings them back.
- With a guitar as the sound or the layer, a **Fret noise** switch sits after Arpeggio, with the same look and its own "?". It isn't there otherwise. At 1280 px wide it moves Record to a second line, still inside a 720 px window. No menu name is longer than "Classical piano", or the row would wrap with no guitar too.

**Memorable moment:** changing the mood re-letters its name in that mood's own typeface and entrance, and the page's accent ink changes with it.

**Decided by the owner on 4 Dec 2026, after the first critique (24/40):**
- **Scope:** fix the 4 P1s and the P2s that the demo, the video and WCAG AA need. Most P3 polish waits.
- **Words:** plain words first, with theory small beside them. For example "Dreamy · in D", and chords as home / lift / tension with the key to press.
- **Mood change:** picking a mood applies its starting sound when the player hasn't shaped the sound, and the message offers "Back to my sound".
- **Ask AI:** a visible "or describe a feeling" link in the Mood row opens the menu with the cursor in the field.

**Decided by the owner while reviewing PR 1 (4 Dec 2026).** These replace the preview where they differ.
- **The keyboard is the instrument:** it is the widest thing on the page (up to 1680px) and tall (170 to 280px, by the window's height). The other panels stay within 1200px.
- **Suggested next keys:** a faint wash of the mood's ink, lighter than the chord's own tint, with their number above the letter. Nothing is drawn over a key's letter.
- **What each suggestion does:** it is written under its own key, with a thin line to it, as the number, the computer key to press and the reason. It is not a list above the keyboard.
- **No walls of text:**
  - a description sits behind a small "?" that opens on hover, keyboard focus or a tap;
  - a field's limits show only while its value is outside them;
  - there are no legends: what a mark means goes in the element's accessible name.

**Style added by the owner's choice (4 Dec 2026), after the one-editor build:**
- From the approved preview:
  - ivory keys that age unevenly, one seeded tint per white key;
  - the mood name rising and growing a little under the mouse;
  - a now-playing line: the chord's role in plain words (home, on the way, soft shade, lift, tension, bittersweet, edge), big in the mood's ink, then the numeral, the notes and a "nearest chord" chip;
  - key caps in the idle hint, and a touch version on phones.
- New:
  - a pressed key sinks 2px and its lip thins;
  - the loaded preset's ticket is punched;
  - a faint paper grain, drawn by SVG noise;
  - the plate for the next step (Play, then Shape, then Save) takes the mood's ink.

**Resolved since:**
- Fonts: the page serves them itself, from `frontend/src/fonts/`, with their licences.
- Each mood's starting sound (the dashed outline on the radar) is the `start` of each mood in `frontend/src/moods.ts`; the backend has none.

**Added by the owner since:**
- **Expressive mode** (7 Dec 2026): a brush beside the theme switch gives each mood a scene of its own. It is off until the player turns it on. "Nothing glows", below, is the rule for the page without it.
- **The guided tour** (11 Dec 2026): four things to do on the real page, at the first visit or from **Tour** beside the name.
- **One mood turns into the next** (11 Dec 2026), in expressive mode: the lights travel, the patterns and colours fade.
- **The key with the arrow keys** (11 Dec 2026): two small boxes beside the Key label, without words, and a tip that shows once for 3 seconds.
- **The arpeggio** (14 Dec 2026): a pressed toggle in the Play panel's tools row, after Layer, and the B key. The strum goes up the chord and back down, as far apart as Strum sets; at Strum 0 the switch is greyed out. The browser keeps the choice; a preset doesn't.

## Direction contract

THESIS: One sound on the table at a time, set like a printed playbill. The mood's name is the headline, and four plates (Mood, Shape, Play, Save) light up in turn to show what to do next. It refuses the default page: a settings form beside a list of cards.

OWN-WORLD: Paper and ink:
- colour: warm grey paper ground, near-black ink, brass double rules, and one mood ink that changes with the mood;
- shapes: chamfered plates with an ink outline, skewed ink tags, and hard offset shadows in the mood ink;
- texture: halftone dots and a faint sunburst behind the title;
- type: Barlow for reading, Barlow Condensed capitals for labels, and a different display face for each of the nine moods;
- the keyboard: ivory and ebony keys in both themes.

Nothing glows.

STORY: The player:
1. sees the mood's name;
2. presses a key and hears a chord;
3. sees which keys to play next;
4. bends the radar's shape against the mood's dashed starting shape;
5. signs in and saves it, or updates the preset they loaded.

FIRST VIEWPORT:
- A header with the brand on the left, and the account control and the theme switch on the right.
- Below it, the Mood hero sits beside the Shape plate. The hero holds a tag, the mood menu with Ask AI as its last row, the mood's name lettered huge, and the key and scale line. The Shape plate holds the radar, the key picker and the sustain pedal.
- The Play plate's keyboard follows directly below. On a phone the plates stack in that order.

FORM: The owner's Lecture 1 mockup, pinned whole (https://claude.ai/artifact/BfDhb8zMyPdEm81UMVmM7w). seed: none (pinned). The owner's words:
- "Yes, the mockup's look", in answer to "Build exactly your Lecture 1 mockup's look (paper-and-ink colours, each mood's own lettering, the numbered Mood / Shape / Play / Save panels)?";
- "The mockup's way: one editor", for how presets are edited.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
