---
name: Psanter
description: A feeling becomes chords, set like a printed playbill you can play.
colors:
  paper: "#e6e2d8"
  panel: "#f1eee6"
  panel-quiet: "#e2ddd1"
  ink: "#17150f"
  muted-ink: "#5b5548"
  soft-rule: "#bdb5a4"
  brass: "#86672f"
  danger: "#a3261a"
  ok: "#2f6b3c"
  on-accent: "#f4f0e6"
  night-paper: "#12110e"
  night-panel: "#1b1915"
  night-panel-quiet: "#26231d"
  night-ink: "#ece5d4"
  night-muted-ink: "#a49c8a"
  night-soft-rule: "#3f3a31"
  night-brass: "#b8945a"
  night-danger: "#e07462"
  night-ok: "#7cc08a"
  night-on-accent: "#14120e"
  ebony-frame: "#17150f"
  ivory: "#f3eee2"
  ivory-lip: "#cfc7b5"
  ebony: "#1a1813"
  ebony-top: "#38342c"
  mood-dreamy: "#5e4b9c"
  mood-dreamy-night: "#a897d9"
  mood-bright: "#96520a"
  mood-bright-night: "#e2a04a"
  mood-hopeful: "#2b6690"
  mood-hopeful-night: "#7fb2d6"
  mood-lofi: "#8c4e3d"
  mood-lofi-night: "#cf9583"
  mood-jazzy: "#26437a"
  mood-jazzy-night: "#8da3d4"
  mood-dark: "#7d1e2c"
  mood-dark-night: "#c8606e"
  mood-mysterious: "#286f60"
  mood-mysterious-night: "#6fb5a2"
  mood-tense: "#b8321e"
  mood-tense-night: "#e0654d"
  mood-cinematic: "#74581a"
  mood-cinematic-night: "#cfa750"
typography:
  display:
    fontFamily: "Barlow Condensed, Arial Narrow, sans-serif"
    fontSize: "clamp(40px, 4.4vw, 64px)"
    fontWeight: 800
    lineHeight: 0.95
    letterSpacing: "0.01em"
  headline:
    fontFamily: "Barlow Condensed, Arial Narrow, sans-serif"
    fontSize: "clamp(32px, 3.6vw, 48px)"
    fontWeight: 800
    lineHeight: 1
  title:
    fontFamily: "Barlow Condensed, Arial Narrow, sans-serif"
    fontSize: "22px"
    fontWeight: 800
    lineHeight: 1.1
    letterSpacing: "0.08em"
  readout:
    fontFamily: "Barlow Condensed, Arial Narrow, sans-serif"
    fontSize: "30px"
    fontWeight: 800
    lineHeight: 1
    letterSpacing: "0.04em"
  tag:
    fontFamily: "Barlow Condensed, Arial Narrow, sans-serif"
    fontSize: "16px"
    fontWeight: 700
    lineHeight: 1.2
    letterSpacing: "0.12em"
  button:
    fontFamily: "Barlow Condensed, Arial Narrow, sans-serif"
    fontSize: "14px"
    fontWeight: 700
    letterSpacing: "0.1em"
  label:
    fontFamily: "Barlow Condensed, Arial Narrow, sans-serif"
    fontSize: "12px"
    fontWeight: 700
    letterSpacing: "0.12em"
  body:
    fontFamily: "Barlow, Segoe UI, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.45
  body-landing:
    fontFamily: "Barlow, Segoe UI, system-ui, sans-serif"
    fontSize: "17px"
    fontWeight: 400
    lineHeight: 1.45
rounded:
  none: "0px"
  key: "4px"
  black-key: "3px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "14px"
  lg: "20px"
  xl: "24px"
  section: "72px"
  cut: "16px"
components:
  button:
    backgroundColor: "transparent"
    textColor: "{colors.ink}"
    typography: "{typography.button}"
    rounded: "{rounded.none}"
    padding: "0 14px"
    height: "36px"
  button-hover:
    backgroundColor: "{colors.panel-quiet}"
  button-primary:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.paper}"
    typography: "{typography.button}"
    rounded: "{rounded.none}"
    padding: "0 14px"
    height: "36px"
  button-danger:
    backgroundColor: "{colors.danger}"
    textColor: "{colors.panel}"
    rounded: "{rounded.none}"
  landing-button:
    backgroundColor: "{colors.panel}"
    textColor: "{colors.ink}"
    rounded: "{rounded.none}"
    padding: "0 22px"
    height: "46px"
  landing-button-primary:
    backgroundColor: "{colors.mood-dreamy}"
    textColor: "{colors.on-accent}"
    rounded: "{rounded.none}"
    padding: "0 22px"
    height: "46px"
  field:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    typography: "{typography.body}"
    rounded: "{rounded.none}"
    padding: "6px 10px"
    height: "38px"
  tag:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.paper}"
    typography: "{typography.tag}"
    rounded: "{rounded.none}"
    padding: "5px 14px"
  plate:
    backgroundColor: "{colors.panel}"
    textColor: "{colors.ink}"
    rounded: "{rounded.none}"
    padding: "18px 20px 20px"
  key-white:
    backgroundColor: "{colors.ivory}"
    textColor: "{colors.muted-ink}"
    rounded: "{rounded.key}"
  key-black:
    backgroundColor: "{colors.ebony}"
    textColor: "{colors.on-accent}"
    rounded: "{rounded.black-key}"
  toast:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.paper}"
    rounded: "{rounded.none}"
    padding: "10px 16px 10px 14px"
---

# Design System: Psanter

## Overview

**Creative North Star: "The Playable Playbill"**

Psanter is set like a printed theatre bill. The page is grained paper with ink on it. Brass double rules divide it. Black slanted tags name each part. Panels are plates with two corners cut off. All UI words are Barlow Condensed block capitals. The keyboard is the instrument: ivory keys on an ebony frame, and it plays.

One mood is "on" at a time, and its ink colours the page: the accent, the lit plate, the pressed key, the mood's big name. Each mood's name is lettered in its own typeface, over sunburst rays and halftone dots in that ink. Changing the mood re-inks the whole page and re-letters the name.

The dark theme is the same bill at night: dark paper, light ink, brighter brass. The keyboard stays ivory and ebony in both themes. Nothing glows. Depth comes from ink lines, cut corners and hard printing-block shadows, never from soft blur.

The landing page (`/`) and the app (`/play/`) share this one world. The landing page lays it out as a single bill. The app lays it out as plates.

Two things step outside the bill on purpose, both chosen by the player or switched off by less motion. On the landing page, each chord the keyboard plays by itself lights its keys with the mood's own effect, drawn on a canvas over the keys. In the app, **expressive mode** (off until the player turns it on) gives each mood a scene of its own: a dark ground with the mood's pattern, dark panels tinted by their frames, and frames in the mood's colour.

**Key Characteristics:**
- Paper and ink, with a faint noise grain on the paper and on every plate.
- One mood ink at a time as the accent; every other colour is paper, ink or brass.
- Hard corners everywhere (0 radius); only piano keys and a few round dots are rounded.
- Barlow Condensed capitals for every label, button and heading; Barlow for reading text.
- Each mood name lettered in its own face; those nine faces are used for nothing else.
- Ivory and ebony keys in both themes.

## Colors

A warm paper-and-ink palette with a brass trim, plus one changing mood ink.

### Primary
- **The Mood Ink** (`--accent`): the colour of the mood that is playing. `moods.ts` sets `--acc-lt` and `--acc-dk` on the root, and the theme picks one. Dreamy's ink is the default before any mood is set. It is used for: the mood's big name, the lit plate and its tag, the pressed key, the radar's fill, the focus ring, the main button's shadow, emphasised words in headlines, and the text selection (30% mix).
- **The nine inks** (`mood-*` in light, `mood-*-night` in dark): Dreamy violet, Bright amber, Hopeful blue, Lo-fi brick, Jazzy navy, Dark wine, Mysterious green, Tense red, Cinematic gold. A mood's own ink also appears on its own name in the mood picker, its diamond in the mood menu, and its preset ticket.
- **Text on the ink** (`on-accent`): pale paper in light, near-black in dark.

### Secondary
- **Brass** (`brass` / `night-brass`): the double rules, the keyboard's 1px outer ring, the saved shape on the radar (dashed), diamonds before list items and preset tags, the arrows between the three services, and the deco trims of some mood letterings.

### Neutral
- **Paper** (`paper` / `night-paper`): the page background, always with the grain over it. Fields and slips also use it.
- **Panel** (`panel` / `night-panel`): the inside of plates, menus and slips, also grained.
- **Quiet Panel** (`panel-quiet` / `night-panel-quiet`): hover fills and the background of inline code.
- **Ink** (`ink` / `night-ink`): text, button edges, plate outlines, tags.
- **Muted Ink** (`muted-ink` / `night-muted-ink`): secondary text, field labels, field borders (5.7:1 on the paper).
- **Soft Rule** (`soft-rule` / `night-soft-rule`): hairlines with no meaning: radar rings, programme row lines, ticket outlines at rest.
- **Danger** and **OK**: the error edge, Record, Delete; the small diamond on a success notice.
- **The keyboard's own colours** (`ebony-frame`, `ivory`, `ivory-lip`, `ebony`, `ebony-top`): fixed in both themes, except that the dark theme uses a slightly darker frame (`#0a0908`) and ivory (`#e9e3d3`, lip `#b8af9c`).

### Named Rules
**The One Ink Rule.** The page's accent is one mood's ink at a time. Another mood's ink may appear only on that mood's own name, diamond or ticket.

**The Two Sets Rule.** Every colour token is written twice in `index.css`: once for light and once for dark. A new colour that has no dark value is not finished.

## Typography

**Display Font:** Barlow Condensed (with Arial Narrow, sans-serif)
**Body Font:** Barlow (with Segoe UI, system-ui, sans-serif)
**Mood Lettering:** nine faces, one per mood (Instrument Serif italic, Unbounded, Fraunces, Space Mono, DM Serif Display italic, Bodoni Moda italic, Cinzel, Anton, Syncopate)

**Character:** Condensed block capitals like the wood type on a playbill, over a plain, friendly sans for reading. The mood faces are the show; the condensed capitals are the bill around it. All fonts are served by Psanter itself, not by Google.

### Hierarchy
- **Display** (800, clamp(40px, 4.4vw, 64px), 0.95, uppercase): the landing page's offer headline. The closing line "Press a key." is the same style larger (clamp(48px, 7vw, 96px), 0.9).
- **Headline** (800, clamp(32px, 3.6vw, 48px), 1, uppercase): section statements on the landing page. Programme names use 800 at 28px.
- **Title** (800, 22px, 1.1, 0.06 to 0.08em, uppercase): the radar's axis name, the service names.
- **Readout** (800, 30px, 26px on a phone, accent colour, uppercase): what the playing chord does. Its notes follow at 600, 20px with tabular numbers.
- **Tag** (700, 16px, 0.12em, uppercase): the slanted tag on each plate and section. 18px on the landing page's sections.
- **Button** (700, 14px, 0.1em, uppercase): every button and menu. Landing buttons are 15px at 0.12em.
- **Label** (700, 12 to 13px, 0.1 to 0.14em, uppercase, muted): field labels, small headings, definition terms.
- **Body** (Barlow 400, 15px, 1.45): the app's text. The landing page reads at 17px with lines up to 44 to 64ch.
- **Key letters** (Barlow Condensed 600, 12px in the app, 16px on the landing page, uppercase).
- **Mood name** (the mood's own face, weight, style and case from `moods.ts`): the big title, sized by its box (clamp(110px, 17vw, 210px) tall in the app, clamp(120px, min(19vw, 30vh), 280px) on the landing page); 21px in the menus and picker, 18px in the phone picker.

### Named Rules
**The Own Face Rule.** A mood's name is always set in its own face, weight, style and case. Those nine faces are never used for any other text.

**The Capitals Rule.** Labels, buttons, tags and headings are Barlow Condensed uppercase with open letter spacing. Sentences people read are Barlow in normal case.

## Layout

The page is a single centred column. Content sits within 1200px. The keyboard is the exception: it may spread to 1680px (`.wrap`), and on the landing page it runs the full width of that frame. Side gutters are at least 16px (more on a notched phone). The app's main gap between plates is 20px.

The app: a header, then Mood and Shape side by side (1fr and 1.1fr, 20px by 24px gap), then the Play plate full width, then Save. Below 980px Mood and Shape stack.

The landing page: a four-column bill grid. The mood (up to 680px) and the offer (up to 520px) share the top, with 1fr spacers outside them. The Play row and keyboard span all four columns. Sections below sit 72px apart (56px on a phone), and the close sits 80px below between two brass double rules.

Spacing steps that recur: 4, 8, 12 to 14, 20, 24px. Plates are padded 18px 20px 20px.

Breakpoints, by width: 980px (one column), 640px (phone: the moods scroll in one row, the PLAY tag is hidden visually, the readout gets two lines), 480px (the layer level drops under its menu). By height, on screens wider than 980px: up to 820px and up to 920px tighten the title, radar and plates so the whole keyboard stays in the first screen.

The keys' height follows the window's height. In the app it is clamp(170px, 26vh, 280px), and on a laptop the space left under the plates (clamp(140px, 100dvh - 584px, 240px)). On the landing page `--keys-h` is clamp(150px, 26vh, 270px) on a wide screen, clamp(140px, 25vh, 220px) on a short laptop, clamp(150px, 24vh, 240px) below 980px and clamp(150px, 24vh, 200px) on a phone.

### Named Rules
**The Nothing Moves Rule.** Space for changing text is kept from the start (the chord readout's 38px, or 62px on a phone, and the keyboard-sized frame before the chords arrive), so the keys never jump.

## Elevation & Depth

The system is flat paper. Depth is shown by ink outlines, the cut corners and hard offset shadows, like a printing block pressed onto paper. Shadows have no blur. A pressed button sinks into its own shadow while held.

### Shadow Vocabulary
- **Block** (`box-shadow: 3px 3px 0 var(--accent)`): the app's main button, the mood menu button, a pressed pedal. Grows to 4px on hover.
- **Landing Block** (`box-shadow: 4px 4px 0 var(--ink)`): the landing page's main button, which is filled with the mood ink, so its shadow is ink. On hover it lifts 3px up and left off a 7px shadow.
- **Panel Drop** (`box-shadow: 6px 6px 0 var(--accent)`): menus that open over the page (the mood menu, the account panel).
- **Toast** (`box-shadow: 5px 5px 0 var(--accent)`): the message bar.
- **Brass Ring** (`box-shadow: 0 0 0 1px var(--brass)`): the keyboard's frame.
- **Black Key** (`box-shadow: inset 0 -5px 0 var(--key-b), 0 3px 5px rgb(0 0 0 / 0.35)`): the one soft shadow in the system, under the black keys only.

### Named Rules
**The Printing Block Rule.** Offset shadows are solid, unblurred and offset down-right. They belong only to the main action, a pressed toggle, or something floating over the page. A button with one sinks fully into it on press (`translate: 3px 3px`, or 4px on the landing).

**The No Glow Rule.** No blurred or coloured glow on any surface. The black keys' small soft shadow is the only blur. Two exceptions, both outside the bill on purpose: the landing keyboard's effects, and expressive mode's soft lights behind the page.

## Shapes

Corners are square (0 radius). Plates have two corners cut at 45 degrees, top-left and bottom-right, 16px (`--cut`), drawn with `clip-path`. The plate's outline is a 1.5px ink box clipped to the same shape. Tags are slanted 12 degrees (`skewX(-12deg)`) with straight text inside. Brass double rules are two 1px lines, 5px apart (or a 5px `double` border). Small diamonds (a square rotated 45 degrees) mark list items, preset tags and mood choices.

Preset tickets each get one of eight cut outlines (hex, slant, arrow, octagon, trapezoid, tab, stub, bow), always the same for a preset. The loaded ticket is punched with a round hole.

Round shapes are kept for real objects: the bottom of a piano key (4px white, 3px black), the record dot, the recording light, the spinner, the "edited" dot.

## Components

### Buttons
Printed blocks: an ink edge, condensed capitals, no rounding.
- **Shape:** square (0), 2px ink border, at least 36px tall, 0 14px padding.
- **Default:** transparent, ink text. Hover fills with the quiet panel.
- **Main action (app):** ink fill, paper text, Block shadow in the mood ink. Sinks 3px while pressed and loses its shadow.
- **Main action (landing):** Start playing: mood-ink fill, on-accent text, ink Landing Block shadow, 54px tall, 17px letters, 0 24px 0 28px padding, and a small drawn arrow (20 by 12, 2.2px stroke) after the words. On hover or keyboard focus, and when the arrows from the keyboard reach it, the block lifts off its shadow (260ms, expo ease-out) and the arrow shoots out to the right and back in from the left (640ms). Pressed, it sinks into the shadow. Its partner is a panel-filled button with the same ink edge, 46px tall.
- **Pressed toggle:** ink fill, paper text.
- **Danger:** danger fill and edge, panel text. Record is a danger-edged button with a round dot that turns square while recording.
- **Disabled:** 55% opacity, progress cursor.
- **Focus:** 2px outline in the mood ink, 3px offset (all focusable parts).

### Inputs / Fields
- **Style:** square, 1.5px muted-ink border, paper background, 38px tall, Barlow 15px.
- **Focus:** the border turns ink and thickens by a 1px ink ring.
- **Label:** condensed capitals, 13px, muted, above the field.
- **Menus:** drawn like buttons (2px ink edge, condensed capitals) with a small ink arrow.
- **Error:** a box with a 1.5px danger edge on the paper, with the problem and what to do in words.

### Tags
- **Style:** an ink block, paper text, slanted -12 degrees, 5px 14px padding.
- **Lit:** on the plate for the player's next step, and on the landing's PLAY row, the tag takes the mood ink.
- **Use:** names a plate or a section, followed by a brass double rule that fills the rest of the row.

### Plates
- **Corner Style:** two 16px cut corners.
- **Background:** the grained panel inside a 1.5px ink outline.
- **Shadow Strategy:** none.
- **Lit:** the outline takes the mood ink, fading over 400ms.
- **Internal Padding:** 18px 20px 20px, 14px gap.

### Navigation
The header: the logo and PSANTER (Barlow Condensed 800, 24px, 0.06em) at left, with **Tour** beside it in the app; the account button, the app's expressive mode button and the theme switch at right. The theme switch is three 36px icon buttons in one 1.5px ink frame; the chosen one is filled ink. On a phone the header keeps one row and shrinks.

### The Keyboard (signature)
Ivory and ebony keys in a 10px ebony frame (14px at the bottom), with a 1px brass ring. Each white key has its own slightly aged ivory tint. Keys show three strengths of the mood ink: a faint wash for a good next chord (12% white, 28% black), a stronger tint for the chord's other notes (30% and 60%), and full ink for the pressed key. A pressed key sinks 2px and its front lip gets thinner. Next chords carry a small numbered ink square on the key and a pencil-note box under the keyboard, joined by a thin ink line.

### The Mood Title (signature)
The mood's name in its own lettering and ink, over sunburst rays and halftone dots in the ink. On a mood change, a slanted band of ink wipes across (560ms), and the letters enter in the mood's own way (drift, pop, rise, type, swing, sink, fade, slam). Some moods add a device: Lo-fi sits on masking tape, Jazzy between brass double rules, Dark on a black slab, Cinematic between letterbox bars, Tense as cut-out ransom letters.

### The Landing Keyboard's Effects
A canvas over the landing keyboard, reaching 160px above it (its top 120px fade out). Each chord draws specks in the mood's ink from the middle of each of its keys, and moves the keys or the keyboard a little (Web Animations): Dreamy blooms soft lights and bubbles; Bright flashes and throws sparks that fall back; Hopeful sends beams up through the keys; Lo-fi sheds dust, rolls scan lines across and wobbles like tape; Jazzy pops rings one key after another and bounces the keys; Dark rolls up smoke and dims the keyboard; Mysterious drifts fog and small lights; Tense cracks with bolts and shakes; Cinematic sweeps a flare across and swells. Chords come every 0.6 to 3.4 s, by mood. A mood change lets the last mood's specks finish in their own colour. Nothing is drawn with reduced motion; **Pause** stops the chords, which also wait out of sight.

### Key Steps (app)
At the right end of the Key label's row, two boxes drawn like the arrow keys of a computer keyboard: 28 by 24px (44 by 34px for a finger), a 1.5px muted edge, 3px at the bottom, and a small drawn arrow. No words: the names are for screen readers and the mouse's tooltip. While its arrow key is held, a box sinks 1.5px and fills with the mood's ink.

Their tip shows once, for 3 seconds, 8 s after the first click or key press: the sentence "Change the key with" and the two keys, on paper with a 2px ink edge, its point on the boxes. It rises 6px as it comes (260ms) and its two keys press themselves in turn, twice. With reduced motion it only appears and goes. It takes neither the focus nor the mouse.

### Arpeggio Switch (app)
In the Play panel's tools row, after Layer: ARPEGGIO, a plain button in the buttons' block letters that fills with ink while it is on, like any pressed toggle. Just the word and its "?", so the whole row still fits on one line at 1280 by 720. At Strum 0 it is greyed out like any disabled button, with the not-allowed pointer instead of the waiting one, since nothing is loading. The "?" says what it does and that the B key does the same; it opens above the button, from its left edge, because the panel's cut corners would clip one opening below the panel's last row.

### Fret Noise Switch (app)
After the Arpeggio switch, with the same look and its own "?", and only while a guitar is the sound or the layer. At 1280 px wide it moves Record to a second line, still inside a 720 px tall window. On a phone its "?" note is 150px wide, so it ends inside the panel.

### Guided Tour (app)
**Tour**, a 35px button with a small looped pen arrow, sits beside the name in the header. The tour itself is three things:
- **The card**, a plate framed in the mood ink. Above 980px it lies exactly over the Shape plate, the one the tour doesn't use, so nothing on the page moves. Below that it is a sheet at the bottom of the window, up to 600px wide. Left, a picture; right, a title (Barlow Condensed 800, 32 to 42px, 25px on the sheet) and one sentence. Under them four small diamonds (the step you are on is outlined larger, a finished one filled), **Skip the tour** as an underlined link and **Next** as a main action.
- **The light.** The rest of the page fades 72% into its own paper, as if not printed yet, and the parts in use stay in full ink. It slides to the next part in 380ms. It is only paint: every control under it works. The one to press has a 3px frame in the mood ink, with a thin dark line inside so it shows on ivory.
- **The arrow**: one hand-drawn arrow, 2.4px, with the landing page's pen loop, from the card to the part to press. It is drawn in (620ms) and fades after 3.2s; the frame stays. No arrow when the part is closer than 60px.

The pictures are small line drawings in the page's own colours: a pointer going down the mood menu, a computer key that lights a chord on a small piano, three numbered keys in turn, notes appearing as on a music program's piano roll, then the same notes on a sheet named my-track.mid. Each plays twice, for under five seconds, then rests. A finished step gets a check stamped over its picture for 1.1s, so its chord can be heard.

With reduced motion every picture is its last frame and the arrow is there at once. The focus never moves by itself; a status line reads each step out. The sheet goes under the open mood menu, and messages move to the top of the window while it is up.

### Arrows to Start Playing (landing)
The landing keyboard's keys don't play. A click on them, or one of the app's letter keys (A is C4, as in the app), draws three thin arrows in the mood's ink from that key to just under Start playing: hand-drawn curves of 1.1, 1.8 and 1.1px, round caps, open chevron heads. The outer two bow away from each other, so they open like a bundle of strokes and never cross; the middle one has a small pen loop a third of the way. A dot and a ring that opens mark where the pen touched. Each is drawn in like a pen stroke (620ms, 70ms apart, then its head), Start playing answers as they arrive (700ms), and they fade after 1.75s. With reduced motion they appear whole, without being drawn in, and go. Screen readers hear "To play the keys yourself, use Start playing."

### Expressive Mode (app)
An icon button (a brush with a drop) beside the theme switch, 36px, in the same 1.5px frame; on, it fills with the mood's colour. Each mood has its own scene (`expressive.css`): Dreamy a violet and rose haze, Bright a sun and rays from the top, Hopeful night turning to a gold dawn below, Lo-fi tape lines over a warm room, Jazzy two spotlights over a dotted wall, Dark curtains and a red floor glow, Mysterious low fog and a few stars, Tense warning stripes and a red centre, Cinematic black bars and a gold flare. Panels are the mood's dark colour, 76 to 86% opaque over their frame's colour, which tints them (no backdrop blur: it showed nothing, and left a line across a panel when the browser redrew part of the page); the lit plate's frame takes the full mood colour and the others a half-mix with the ground. On the lit plate, the lightest panel, ink is 8.9:1 or more, secondary text 5.4:1 and the mood's colour 4.8:1; on the others 12:1, 7.3:1 and 6:1.

A scene is up to three soft lights and one pattern (`Scene.tsx`). On a new mood the same three lights travel to their new places, sizes and colours (1400ms), one pattern fades into the other and the page's colours glide with them (900ms); the old name melts away under the new one (420ms, blurring to 10px). Another change on the way starts from where the colours are, so nothing jumps. The colours can glide because `expressive.css` registers them with `@property`: so nothing that uses them may have a colour transition of its own, or it trails behind (a lit plate fades a number, `--lit`, instead). With reduced motion the scene changes at once.

While it is on, the theme switch is dimmed and disabled. A note hangs under the button once, 20 s after the first click or key press: a panel with a 2px ink edge, a point at the button and a soft drop shadow, **Turn it on** and **No thanks**; it doesn't take the focus.

### Account Window (landing)
A native modal dialog, up to 420px wide: the grained panel in a 2px ink edge with a 6px ink block shadow, over the page dimmed to 55%. The heading is Barlow Condensed 800, 30px, capitals, beside a close button. It holds the same form as the app's account menu, with the button the visitor chose first.

### Mood Picker (landing)
The nine names in a row, each in its own face and ink, 21px (18px on a phone, where the row scrolls sideways and fades at the end). The mood that is on sits on a slip of panel paper edged 2px in its own ink. Hover underlines the name.

### Toast
An ink bar with paper text, a 6px mood-ink left edge and the Toast shadow. It rises from the bottom on a phone, and drops from the top on a wide screen.

### Motion
Motion answers something the player did: a new chord fades in from 40% (160ms), the mood title enters, in expressive mode one mood's scene turns into the next, an arrow key's box sinks, a saved preset's shape is stamped, a released radar point ripples, a try at the landing keyboard draws arrows to Start playing, Start playing lifts under the mouse, and the guided tour's light, arrow and pictures answer each step the player finishes (on a first visit they start by themselves and stop within five seconds). There are no scroll-triggered entrances. The only loops are two mood letterings (Dreamy floats, Mysterious fogs), the recording light and the spinner, and on the landing page the keyboard playing by itself and the Ask AI example typing itself; those two each have a **Pause** (WCAG 2.2.2). With reduced motion, all of these stop and the information stays: the landing keyboard still changes chords, without effects, and the example appears whole.

## Do's and Don'ts

### Do:
- **Do** put the grain over every paper and panel fill (`background: var(--grain), var(--bg)`).
- **Do** take every colour from a token that has a light and a dark value.
- **Do** open each plate or section with a slanted ink tag and a brass double rule.
- **Do** cut plates at two corners with `--cut` (16px) and keep all other corners square.
- **Do** use the mood ink for the one thing to do next: the main action, the lit plate, the pressed key.
- **Do** keep the keyboard ivory and ebony in both themes.
- **Do** keep room for text that changes, so the keys never move.

### Don't:
- **Don't** round the corners of buttons, fields, plates or menus.
- **Don't** use blurred or glowing shadows; offset shadows are solid and go down-right.
- **Don't** colour the page's accent with more than one mood ink at a time.
- **Don't** use a mood's lettering face for anything except that mood's name.
- **Don't** animate things on scroll. Motion answers a key, a click, the mouse on the main button or a mood change. The only loops are part of a mood's lettering (Dreamy floats, Mysterious fogs), the recording light, the spinner, and the landing page's self-playing keyboard and example, which have a **Pause**.
- **Don't** tint the keyboard frame or the keys with the theme; only the mood ink marks keys.
