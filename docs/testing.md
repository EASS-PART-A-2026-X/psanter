# Testing

[Back to the README](../README.md)

The short version is in the README: [Test](../README.md#test). This page has every command and what it covers, then what the checks observed.

Every push to `main` and every pull request runs these checks in GitHub Actions (`.github/workflows/ci.yml`), on a fresh machine with no key:

| Check run | What it does |
|---|---|
| `test (backend)`, `test (ai-service)` | `uv sync --locked` (it fails if `uv.lock` is stale), ruff, and the tests with `AI_MODEL=test` |
| `test (frontend)` | oxlint, Prettier and the production build, then ruff and the browser tests in a real Chromium |
| `compose (the whole stack)` | after all three: `docker compose up --build --wait`, the health checks, Ask AI through nginx, a check that the AI service's port is closed, and the end-to-end browser tests against the stack; then the stack again with `compose.ai-fails.yaml`, where the AI service exits at once: the page and the presets must answer, and Ask AI `503`; the logs if anything fails; always `down -v` |
| `deploy (behind Caddy, over HTTPS)` | after all three: the stack with `compose.deploy.yaml`, as on the server, for `localhost` (Caddy signs that certificate itself); `http://` must go on to `https://`, the page and the backend answer over HTTPS with the certificate checked, HSTS is sent and HTTP/3 isn't offered, the sign-in cookie is `Secure` and Ask AI works with it; from the machine's own network address only Caddy answers, not 8000, 8080 or 8001; the logs if anything fails; always `down -v` |
| `audit (known vulnerabilities)` | `uv audit` for each service and `npm audit`; advisory, because a new advisory can appear with no change to the code |

Every action is pinned by its full commit SHA, the workflow can only read the repository, and checkout keeps no token on the machine. To see the results for one commit: `gh run list --commit <sha>`.

## Test everything as a grader would

From the repository root, with everything committed:

```bash
scripts/clean-checkout.sh   # ends with: Clean checkout OK: <sha>
```

It clones that one commit into a new folder (no `.env`, no `.venv`, nothing from your copy), copies `.env.example` to `.env`, starts the stack with `docker compose up --build --wait`, checks the health of the page and the backend and that Ask AI answers through nginx, checks that nothing answers on port 8001, runs the end-to-end browser tests against the stack, then stops it and runs every service's tests. Finally it removes the containers, the volume, the images and the folder it made. It takes 7 to 16 minutes, most of it the browser tests. If ports 8000 or 8080 are taken, start it with `BACKEND_PORT=18000 FRONTEND_PORT=18080`; to clone GitHub instead of your folder, with `CLONE_FROM=origin`.

## Test the backend

From `backend/`:

```bash
uv run pytest                  # 193 passed
uv run ruff check .            # All checks passed!
uv run ruff format --check .   # 20 files already formatted
```

The tests need no running server and no network, and they never touch `backend/data/`. They cover the CRUD rules and their limits, `PATCH`, persistence across a restart, inputs such as `NaN` and broken Unicode, a busy server, CORS, and every chord the chord map can return. Most run signed in; `tests/test_accounts.py` covers the [accounts](accounts.md): signing up, in and out, the limit on sign-ins, what is stored, and that a guest changes nothing and an account touches only its own presets. `tests/test_restart.py` also upgrades a database made by `v1.0.0-rc.1`, and one made before presets saved their sound.

`tests/test_suggest.py` covers Ask AI with the AI service faked by `httpx.MockTransport`: a good answer (returned, not saved), descriptions that never reach the AI, and every row of the [failure table](ask-ai.md#when-ask-ai-fails), including which failures are tried 3 times (and the waits between them) and which exactly once, the time limit for the whole request, and the circuit breaker. Time is a fake clock: the waits are recorded instead of slept, and a fake AI service moves the clock on to say how long it took, so the tests take about a second. `tests/test_contract.py` compares the backend's copy of the contract with `tests/ai_openapi.json`, a snapshot of the schema the AI service publishes. The snapshot is only as fresh as its last update, so after any change to `ai-service/`, regenerate it from the repository root and run the backend tests again:

```bash
cd ai-service
uv run python -c "import json; from app.main import app; print(json.dumps(app.openapi(), indent=2))" > ../backend/tests/ai_openapi.json
head -2 ../backend/tests/ai_openapi.json   # { and then "openapi": "3.1.0",
```

An empty file means the command failed; its error is printed above.

## Test the AI service

From `ai-service/`:

```bash
uv run pytest                  # 64 passed
uv run ruff check .            # All checks passed!
uv run ruff format --check .   # 10 files already formatted
```

The tests need no key and no network. `tests/conftest.py` sets `ALLOW_MODEL_REQUESTS = False`, so a real model call fails the test instead of costing money, and each test swaps in a fake model: `TestModel`, or a `FunctionModel` that plays a script. They cover the 422s, both of the agent's tools, and the rule the model must follow that no single field can express: a strummed chord's last note must start before its first note has died away, so `strum_ms × (density − 1)` must be at most `ring_s × 1000`. One test has the model break that rule once and then correct itself; in another it never does, and the service answers 502 after its retries. Others drive every failure status of the [failure table](ask-ai.md#when-ask-ai-fails) with a fake model (a model that loops on a tool, answers in plain text, is too slow, or whose provider fails), and check that the usage is logged without the description. `tests/test_guard.py` checks the [guard against prompt injection](security.md): each of 17 instructions written into a description is removed and the feeling beside it kept, 13 feelings that share a word with an instruction reach the model whole, the description can't fake the end of its markers, and the route and the evaluation both go through it. `tests/test_evals.py` keeps the [evaluation](evaluation.md) running and checks that each of its graders tells a wrong answer from a right one.

## Test the frontend

From `frontend/`, after `npm ci`:

```bash
npm run lint                          # oxlint: prints no problems
npm run format:check                  # All matched files use Prettier code style!
npm run build                         # checks the types, then builds into dist/
uv run playwright install chromium    # downloads the test browser, once
uv run pytest                         # 329 passed, in 3 to 15 minutes
uv run ruff check .                   # All checks passed!
uv run ruff format --check .          # 31 files already formatted
```

If Google Chrome is installed, you can skip the download and add `--browser-channel chrome` to both `uv run pytest` commands. On Linux or WSL, if the browser reports missing system libraries, run `uv run playwright install-deps chromium` once (it asks for your password).

`uv run pytest` needs no running servers. A real Chromium opens the real page against the real backend, which the tests start themselves on ports 5183 and 8010 (plus 5184 and 8011), with a new database for every test. The Ask AI tests that need the AI service start it on port 8012, always with `TestModel`. Those ports must be free; your own servers on 5173, 8000 and 8001, and your presets, are left alone.

The test files cover the landing page, the guided tour, expressive mode and its note, the arrow keys that move the key and their tip, saving and loading presets, the four states, the one sound on the table (moods, undo, the reset, the key piano, the "?" notes, the lit panel), the radar, which chord each key plays, the arpeggio, the Sound and Layer menus and the instruments' recordings, the guitars' fret noise, press strength and MIDI, recording a take and the files it saves, the output level, attempts to break the keyboard, wrong backend addresses (including a page built for Docker, behind its own server), Ask AI with the AI service running, stopped or answering badly, accounts and the guest view, and the rule that only `api.ts` talks to the network. What each file checks, and what the checks observed, is [below](#the-test-files).

### End-to-end test

Start all three services first ([Run](../README.md#run)). Then, from `frontend/`:

```bash
uv run pytest e2e --base-url http://localhost:5173   # 2 passed, against the servers run by hand
uv run pytest e2e --base-url http://localhost:8080   # 2 passed, against docker compose
```

Each test first creates an account named `e2e-` and 8 random letters, through the page. The first saves the sound on the table as a preset, checks its ticket is listed, reloads and checks it is still there, then deletes it. The second asks the AI for a preset, checks that its sound is on the table, and checks that nothing was saved. Each ends by deleting its account through the page, so your real database is left as it was. If the app isn't ready, it stops with one sentence, using the page's own message when there is one.

## The test files

All in `frontend/tests/`.

| Test file | What it checks |
|---|---|
| `test_landing.py` | the landing page at `/`: its headline and its ways into the app; the keyboard plays the mood's home chord by itself, then one of the three next chords numbered on its keys, with no key to press and without starting the browser's audio; **Pause** stops it and **Resume** starts it again, and it waits while it is out of sight; a new mood starts again from its own home chord; each of the nine moods has its own effect, which draws on a canvas, and none of it with less motion asked for; a click on its keys, or one of the app's letter keys (not with Ctrl, and not while typing in the account window), draws three arrows from that key to just under **Start playing**, which answers when they arrive, and they go after about 2 s (with less motion they appear whole, without being drawn in); **Start playing** is taller than the other buttons, and on hover it lifts and its arrow shoots through (not with less motion); the Ask AI example changes 4.5 s after the mouse leaves it, and never asks the AI service; the Ask AI example types itself, shows its answer, and gives way to another, held by its **Pause** or the mouse on it; **Create an account** and **Sign in** open a window on the page, with the focus in Username, closed by Escape, its close button or a click around it, and lead into the app signed in (a wrong password is said in the window); a signed-in visitor gets **My presets**; **Start playing** opens the app as a guest; the app's name leads back to the landing page; **Try again** when the chords can't be reached; a link to either page has a banner for chats such as Discord; the keys and the main button without scrolling on a laptop, and one octave with no sideways scrolling on a phone. The keyboard's and the examples' timers run on Playwright's stopped clock, so these tests don't wait in real time |
| `test_theme.py` | the colour theme follows the system until the player picks **Light** or **Dark**, and the choice is kept after a reload; the arrow keys move it; both pages ask the Dark Reader extension to leave them alone |
| `test_expressive.py` | expressive mode starts off; its button turns it on and off, the browser remembers it, and the colour theme waits while it is on; each of the nine moods has its own scene on a dark ground, with text at 7:1 (ink) and 4.5:1 (secondary text and the mood's colour) or more on its panels; a new mood's scene fades in: half way, the colours and lights are between the two moods, the text is still readable and the lit panel keeps up, and with less motion asked for it changes at once; no panel has a blur behind it, which left a line across the panel in a real window; 20 seconds after the first click, and not before, a note points to the button without taking the focus (the letter keys still play), once only, even after a reload; **Turn it on** in the note turns it on; no note for a player who found the button |
| `test_key_steps.py` | the left and right arrow keys move the key one step from anywhere, round from B to C, and the keyboard plays the new key's chords; a held key steps once and its box sinks; the two boxes do the same; the radar, the mood menu, the colour theme, the Layer menu and the small piano keep the arrow keys to themselves, and Alt, Ctrl, Cmd or Shift leave them to the browser; the tip shows 8 seconds after the first click for 3 seconds, once only, and never on a phone, during the tour or to someone who found the keys |
| `test_arpeggio.py` | the **Arpeggio** switch and the B key turn it on and off; each chord goes up and back down, as far apart as Strum sets, from a letter key, a quick tap and a MIDI piano; at Strum 0 the switch is greyed out and the chord sounds together; a note played twice rings until it comes again; the browser remembers the choice and no preset saves it; B in a text field is a letter |
| `test_tour.py` | the guided tour: a first visit starts it, once only, and **Tour** in the header starts it again from the first step; each of the four steps finishes when the player does it (picks a mood, plays a chord, plays a numbered next chord, saves a take) and by nothing else, with the frame and the light on the part to use; **Next** passes a step and **Skip the tour** ends it, with the focus back on **Tour**; Escape closes an open menu first, then the tour; moods picked with the arrow keys count once the menu closes; a take with nothing in it, or discarded, goes back to Record; the rest of the page works meanwhile, and the account panel opens over the card; the page does not move when the tour starts; it waits for chords it can play, and the note about expressive mode waits for it; on a phone the card is a sheet, each part is scrolled into view above it and the open mood menu is over it; the pictures move for under five seconds (WCAG 2.2.2), and not at all with less motion; it works with the browser's storage blocked. Every other file opens the page as a browser that has seen the tour |
| `test_presets.py` | the tickets, save as new, update and delete, each confirmed in the backend; a preset deleted in another tab, then updated or deleted here; the keyboard focus on the loaded ticket; each ticket's × shown only when that ticket is pointed at or reached with the keyboard, and always on a touch screen; the exact JSON sent on save; 422s, double clicks, more than 100 presets |
| `test_states.py` | loading, empty, error and content, including replies that are slow, wrong or cut off; **Try again** in Play for the list and for the chords; the player's words on the live site (served as `psanter.test`), with no hints about starting servers |
| `test_editor.py` | the one sound on the table: a new mood on a shaped and an unshaped sound, Back to my sound, the reset to the mood's starting sound, the key piano, the "?" notes (by hover, by keyboard focus, and by a tap on a phone, which keeps one open until a tap elsewhere), the lit next panel, the punched ticket and the tag that says where the sound came from; Back to my sound beside the preset's name and on Ctrl+Z, and gone once the sound is shaped again; Undo after Update and after Delete; the question before leaving a signed-in sound that isn't saved; the Sound, the Layer and its level as part of the sound: a change to them is an edit, a preset brings its own, Back to my sound restores them, and a new mood keeps them and still brings its own shape |
| `test_radar.py` | dragging and keyboard control inside the limits, touch with one and two fingers, saving a dragged shape |
| `test_keyboard.py` | which chord each key plays and lights up, and what its notes are called in each key, by recording the page's Web Audio calls (with each preset on the Synth, as in most files); on a phone one octave and on a tablet two, with keys big enough to tap, moved by the Octave buttons; on a laptop (1366x768 and 1280x720), the keys, the next chords and the tools without scrolling |
| `test_piano.py` | the Sound menu and the Classical piano: a new visitor gets the piano; every note plays the nearest recording at the right pitch; strength, strum, attack, ring and tone shape it as they shape the synth; a preset saves the choice and Update saves a change to it, and after a reload the first demo preset's is on the table until the preset is loaded again; the synth plays while the recordings load or if they fail; the menu's label, with no "?" beside it, and the same letters, edge and height as the Octave buttons beside it; the credit for the recordings in their folder and in the README; the real 29 files load, keep 10 seconds and play about as loud as the synth |
| `test_guitars.py` | the **Fret noise** switch: shown only with a guitar as the sound or the layer, on at first, remembered by the browser; each string's noise when its key is released, softer the longer it rang, not while a pedal holds it or once the note has died away; a slide only to a chord 3 semitones away or more, in time, the four recordings in turn; none on other instruments, and none in a take's MIDI file; Tone darkens it; a guitar whose noises are missing doesn't load; the real files, their licences and credits |
| `test_instruments.py` | the Harp, the Strings, the guitars' notes and the Layer: every note plays the nearest recording, or an octave nearer past the ends of the instrument's range; a held strings note repeats the middle of its recording, with no click at the join; a layer plays each note again, at the same moments, sharing the level, with neither stopping the other; the level slider (10% to 100%, shown only with a layer); a preset saves the layer and its level; the sound can't be its own layer; the sound plays alone while the layer loads or if it fails; a take's MIDI file lists each note once; 48 notes in each part; the real files, their licence and credit, their loudness beside the synth, and a layered chord that never clips; the Layer menu looks like the Sound menu |
| `test_strength_and_midi.py` | press strength and a stand-in MIDI piano |
| `test_record.py` | Record, Stop, Save audio, Save MIDI and Discard; the question before leaving with a take not saved; the 10-minute stop; a guest's take never reaching the backend; what the saved MIDI and WAV files hold, and both writers byte for byte |
| `test_levels.py` | the output level never clips, and a repeated chord replaces the one still ringing |
| `test_stress.py` | attempts to break the keyboard |
| `test_backend_address.py` | wrong values of `VITE_BACKEND_URL`, and the page built for Docker (`/api`), with Playwright in the place of nginx |
| `test_accounts.py` | a guest plays the demos but can't save or ask; creating an account, signing out and in, a wrong password, too many sign-ins and how long to wait, a taken name, the page's own checks, a sign-in ended elsewhere, deleting an account |
| `test_ask_ai.py` | Ask AI with the real AI service (`TestModel`), with it stopped, and with slow, broken or refused answers; Stop waiting; nothing is saved until Save; a suggestion keeps the player's Sound and Layer |
| `test_boundary.py` | only `api.ts` talks to the network: to the backend, and to the page's own server for the instruments' recordings |

## What the page shows in each state

Every screen has four states: loading, empty, error and content. A failure is always a sentence with a next step, never raw JSON or a blank page. The page never sends a request again by itself: a write whose reply was lost might already be saved, and sending it again could save it twice.

| State | When | What the page shows |
|---|---|---|
| Loading | the list has not arrived | "Loading presets…" in Save and "Loading the chords…" in Play |
| Loading | a save or a delete is on its way | the button says "Saving…", or the ticket's × says "…", and the Save panel's buttons are greyed out |
| Loading | Ask AI is waiting for the AI | the button turns and says "Asking…", and "Asking the AI… 3 s. This can take up to a minute." counts the seconds beside **Stop waiting**; three clicks at once send one request |
| Empty | the backend has no presets | "No presets yet. Shape a sound, give it a name, and press Save." The table holds Dreamy's starting sound in C, tagged "Not saved" |
| Content | the list arrived | the presets as tickets, with the first one loaded on the table: its mood, its shape, its chords and its name; after a write, "Added …", "Saved changes to …" or "Deleted …" together with the fresh list. The last two have **Undo** for 10 seconds: it puts the old values back (the new sound stays on the keyboard), or saves the deleted preset again |
| Content | Ask AI answered | "Suggested Rainy night (Jazzy, B♭). It's on the keyboard; press Save to keep it." The suggestion is on the table, tagged "Rainy night · not saved", **Back to my sound** can undo it, and nothing is saved |
| Content | Stop waiting | "Stopped waiting. The AI may still finish on the server, but your sound stays as it was." A late answer is ignored |
| Error | the backend is stopped, at another address, or did not allow this page | "Can't reach the backend at http://localhost:8000. Start it (uv run fastapi dev in backend/), then try again." |
| Error | the backend is running but did not answer the list within 10 seconds | "The backend took too long to answer. Try again." |
| Error | no reply to a save or a delete within 10 seconds | "No reply from the backend, so the preset may or may not have been saved. Look for it in the list before you try again." For a delete it says "deleted". The page reloads the list by itself; the name and the sound stay as they were, and the buttons work again |
| Error | a server in front of the backend answers 502, 503 or 504 with its own error page (in Docker: nginx, when the backend is stopped) | "The backend is not answering (error 502). Start it (docker compose up), then try again." When the services run by hand, it names `uv run fastapi dev in backend/` instead. Never taken for the backend's own AI errors, which are JSON |
| Error | the backend answered 500 | "The backend failed (error 500). Check the backend's terminal for the cause, then try again." |
| Error | any of the above, on the live site (any address but `localhost`, `127.0.0.1` or `[::1]`) | the player's words, with no hints about starting the backend or `frontend/.env`: "Can't reach Psanter's server. Check your connection, then try again.", "Psanter's server isn't answering right now. Try again in a minute.", "Psanter's server took too long to answer. Try again.", "Psanter's server ran into a problem (error 500). Try again in a minute." or "Something other than Psanter's server answered. Try again later." |
| Error | the page was opened at `127.0.0.1` instead of `localhost` | "Can't read the backend's replies from this address. Open this page at http://localhost:5173 instead." Only when the services run by hand: in Docker the page and the backend share one address, so `127.0.0.1` works |
| Error | the address answers, but not like this backend (another program, a wrong path, or not JSON) | "The service at http://localhost:8000 did not answer like the Psanter backend. Check VITE_BACKEND_URL in frontend/.env." |
| Content | a guest | the four demo presets, with The classic on the table and its pedal up, to load, shape and play, and "These are the demo presets. Sign in to keep your own." with a **Sign in** button in place of the name, Save and Delete; under **or describe a feeling**, "Sign in to ask the AI for a preset that fits a feeling." |
| Content | after signing in, up or out | "Signed in as tester.", "Welcome, tester. Your account starts with its own copies of the demo presets." or "Signed out.", with the list that goes with it; the sound on the table stays, and becomes the new list's preset when one sounds the same |
| Error | a wrong username or password | "Wrong username or password." |
| Error | a taken username | "That username is taken. Choose another one." |
| Error | a username or password that breaks the rules | "A username has 3 to 30 letters, digits, _ or -, with no spaces." or "Choose a password of at least 8 characters.", before any request |
| Error | the sign-in ended (signed out in another tab, or expired) | "You're not signed in any more. Sign in again, then try once more." |
| Error | 422 or 404 | the field and the problem in words; for a preset deleted elsewhere (in another tab), "That preset was deleted, maybe in another tab. Save the sound as a new preset to keep it.", or on Delete "That preset was already deleted, maybe in another tab.", and the list reloads by itself, so the ticket and **Update** go |
| Error | Ask AI, and the AI service is stopped, too slow or failing (the backend's 503) | "The AI service is not available right now. Try again in a minute; everything else still works." At once when it is stopped; after 30 seconds when it never answers |
| Error | Ask AI, and the AI's answer breaks the contract (the backend's 502) | "The AI answered with something Psanter can't use. Try again, or describe the feeling in other words." |
| Error | Ask AI, and the backend itself gives no answer within 100 seconds | "The backend did not answer in time. Nothing was saved; try again." |
| Error | Ask AI with a description of only spaces | "Describe a feeling first, for example "rainy night, a bit sad"." Nothing is sent |
| Error | the page itself crashes (a bug) | "Something went wrong in the page. Reload it to start again. Your saved presets are safe in the backend." |

After an Ask AI error, the description, the name and the sound on the table stay as they were.

While the list has failed to load, the error is shown in Play with **Try again** and in Save with **Reload list**: the keyboard needs the backend for its chords too, and Play isn't lit as the next step until its keys can be played. If a write works but the list can't be fetched after it, both are said: "Added …" and the error, and the tag still names the saved preset, never "not saved". A slash at the end of `VITE_BACKEND_URL` is ignored. A failed chord map shows its sentence on the keyboard with **Try again**, and the presets keep working. While a signed-in sound isn't saved as it is (changed, suggested, or its preset deleted), closing or reloading the page asks first; a guest is never asked, as a guest can't save.

To see the recovery by hand: stop the backend, reload the page and read the message; start the backend again, click **Try again** in Play, and the list and the keyboard are back.

`grep -rn "fetch(" frontend/src` prints two lines, both in `api.ts`: one for every call to the backend, one for the instruments' recordings from the page's own server. No other file uses the network. `frontend/tests/test_boundary.py` checks this on every run.

## Keyboard, MIDI, sound level and stress

The keyboard, checked by `frontend/tests/test_keyboard.py`, which records every call to the browser's audio API (it cannot hear, so the last column is what was recorded):

| Check | What the page shows | Audio recorded |
|---|---|---|
| Load a sound (bright, C, Density 3, Spread 1) and press **A** | above the keys "home · I · C4 E4 G4", and for a screen reader "C4: home, chord I in C Major, notes C4 E4 G4"; C4 in the mood's ink, E4 and G4 a lighter tint; under F4, G3 and A3 "1 lifts away from home IV", "2 builds tension V" and "3 turns wistful vi" | notes at 261.6, 329.6 and 392.0 Hz: C4, E4, G4 |
| Press **1**, then **1** again | "F4: lift, chord IV in C Major, notes F4 A4 C5", then G4, F's own first next chord; the number pad's 3 plays the third | |
| Hold **A** down | nothing new | the chord starts once, not again and again |
| Type "salad days 123" in the name box | the tag says "Test sound 1, edited" | nothing: typing never plays, the number keys included |
| Move Density to 4 on the radar, press **A** | "…notes C4 E4 G4 C5" | 4 notes |
| Set Strum to 100, press **A** | | the 4 notes start 0.1 s apart |
| The same chord while the computer is busy (every read of the audio clock comes 4 ms late) | | with Strum 0 the 4 notes start at the same moment; with Strum 100 they are still exactly 0.1 s apart |
| Set Strum to 200 with six notes, tap **A** and let go at once | | all six notes still play, each for at least 0.05 s before it fades: a quick tap gives the whole chord |
| Click the D4 key | "D4: chord ii in C Major, notes D4 F4 A4" | 293.7, 349.2 and 440 Hz |
| Press **W** (C#4, not in C major) | "C#4 is not in C Major, so it plays the chord of C4: …", and "nearest chord" beside the notes | |
| Load a sound in Dreamy and D (Density 4, Spread 1) and press **D** | "E4: signature, chord II in D Lydian, notes E4 F#4 G#4 B4": G#, as D Lydian spells it, not Ab; the key's name for a screen reader is G#4 | |
| Then press **E** (not in D Lydian) | "D#4 is not in D Lydian, so it plays the chord of D4: …": a sharp, as the scale's own F#, G# and C# are | |
| Tense in C#, press **A**; then Dark in Ab, press **J** | "B#3: edge, chord vii° in C# Harmonic minor, notes B#3 D#4 F#4", with B#2 printed on the C3 key; then "Cb5: daylight, chord III in Ab Minor, notes Cb5 Eb5 Gb5" | |
| Press **D** after **A** | the line above the keys fades in, changing only its opacity, for at most 0.2 s: it doesn't grow or move; with less motion asked for, it has no entrance at all | |
| A chord map from the backend without `note_names` (in `test_states.py`) | "…did not answer like the Psanter backend…", and no error in the page | |
| Click **Octave down**, then press **A** | the letter a is printed on C3; "C3: home, chord I in C Major, notes C3 E3 G3". **Z** and **X** move nothing | |
| Turn the Sustain pedal on, press and release **A** | | the notes are not cut when the key is released |
| With Strum 200 and the pedal down, press **A** again while the first chord rings | | each note rings until the same note of the new chord starts, as a piano string rings until its hammer strikes again |
| **Save as new** with the name "salad days" | "Added salad days."; the tag and the punched ticket are salad days, and **A** plays the same chord | |
| **Delete** the preset that is on the table | "Deleted Storm warning."; the sound stays on the table, tagged "Storm warning · not saved" | |

The arpeggio, in `frontend/tests/test_arpeggio.py`, from the same record of the audio calls:

| Check | What the page shows | Audio recorded |
|---|---|---|
| Open the app, press **B**, **B** again, then click **Arpeggio** | the switch is off at first; pressed, then not, then pressed again; a screen reader hears "Arpeggio on" and "Arpeggio off", and the switch's description | |
| Bright in C (Density 3, Strum 100), the arpeggio on, press **A** | "C4: home, chord I in C Major, notes C4 E4 G4", as without it | C4, E4, G4, E4, C4, starting 0.1 s apart |
| The arpeggio on, then a sound with Strum 0, press **A**, then **B** | the switch greyed out and still on; "Strum is at 0, so there is no arpeggio." for a screen reader | C4, E4 and G4 once each, at the same moment; with Strum 100 again, the five notes |
| Strum 100 with the pedal down and a 10 s ring | | the first E4 stops just after the second one starts, not before |
| Strum 200, tap **A** and let go at once | | all five notes still start, each heard for at least 0.05 s; the last one, not played again, for its 0.05 s and its 0.45 s fade |
| A MIDI piano plays C4 | the key is let go when the piano releases it | the same five notes |
| Turn it on, then reload | the switch is still pressed, and the tag still names the preset: the sound hasn't changed | no preset in the backend has an arpeggio field |
| Type **b** in the name box | "b" in the box; the switch stays off | |

Press strength and the MIDI piano, in `frontend/tests/test_strength_and_midi.py`. The test stands in for a piano by sending the three numbers a real one sends for each key, so these check the page's handling, not a cable:

| Check | What the page shows | Audio recorded |
|---|---|---|
| Press a letter key | nothing: the page doesn't print the strength | strength 100: the sound's own loudness |
| Click low on a key, then higher up | | strength 124, then 101: the sound's velocity scaled by each, so the low click is louder |
| **Connect a MIDI piano** with none plugged in, then plug one in | "No MIDI piano found. Plug it in: it connects by itself.", then "Connected: Test Piano" | |
| The piano plays middle C at strengths 1, 20, 64, 100 and 127 | | each at the strength sent, louder at every step; 100 equals a letter key; never above velocity 127 |
| The piano releases a key, in both ways pianos do it | the key is no longer lit | the note fades |
| Pedal down, press and release a key, pedal up | | the note rings until the pedal is lifted |
| A half-damper pedal partly down (36, 64 or 92 of 127), press and release a key | | the note fades in 0.9 s, 1.9 s or 3.9 s with an 8 s ring: from a release's 0.45 s (8 or less counts as up) towards the whole ring (120 or more counts as down) |
| The pedal lifted further, pressed down again, then up | | each lift fades the note sooner; pressing down again brings nothing back; up, it fades as a released key does |
| The piano plays a key below C2 | "Keys below C2 or above C7 play nothing for now." | nothing |
| The same key from a letter key, the piano and the mouse | the key stays lit until the last one lets go | three notes |
| The piano is unplugged while a key and the pedal are down | the key is let go; the piano is listed again when plugged back | |
| The browser refuses MIDI, or has none | "The browser did not allow MIDI. Allow it for this page and try again." or "This browser can't use MIDI. Chrome and Edge can." | the letter keys still play |

Recording a take, in `frontend/tests/test_record.py`. The test reads each MIDI file back with a small MIDI reader of its own, and each WAV file with Python's own `wave` module, as a player would:

| Check | What the page shows | What the file holds |
|---|---|---|
| **Record**, press **A**, wait a second, **Stop** | "Recording" and the running time, then "Your take: 0:0…, 3 notes. Save it, or discard it." with **Save audio**, **Save MIDI** and **Discard**; no **Record** until the take is saved or discarded | |
| **Record**, then **Stop** with nothing played | "Nothing was played, so there is nothing to save." and **Record** again | |
| **Discard** | "Discarded the take." and **Record** again; after a save the button reads **Done**, since nothing would be lost | |
| Close or reload the tab while recording, or with a take not saved | the browser asks first; once the take is saved, it doesn't | |
| Leave a take recording for 10 minutes (on a fake clock) | "Stopped at 10:00, the longest a take can be. Save it, or discard it." | |
| A guest records and saves both files | no request reaches the backend, and no error in the page | |
| Two three-note chords (Bright in C, velocity 80), each key held 0.3 s, **Save MIDI** | a file named like `psanter-2026-12-06-1430.mid` | format 0, one track, 480 ticks a beat, named "Psanter take", 120 beats a minute, a grand piano; 6 notes at the pitches the synth played, at strength 80, each as long as its key was held (0.2 to 0.6 s), the second chord after the first |
| Strum 100 ms, Ring 1 s, the pedal down, a key held 0.1 s | | the notes start 96 ticks (100 ms) apart, and each lasts 1.006 s: 6 ms of attack, then the 1 s ring, which the pedal keeps going after the key is let go |
| The arpeggio on, Strum 100 ms, a three-note chord, the key held 0.1 s | | C4, E4, G4, E4, C4, starting 96 ticks (100 ms) apart |
| Four chords, **Save audio** | a file named like `psanter-2026-12-06-1430.wav` | a WAV file: stereo, 16-bit, 48,000 samples a second, as long as the take (to within 1.5 s), and not silent |
| **Save audio** when making the WAV file takes a second, as it does for a long take | "Making the WAV file…", and **Save audio** can't be clicked again until the file arrives | one file |
| **Discard** while the WAV file is being made | **Record** again: the take doesn't come back when the file arrives | the file asked for |
| **Save audio** when the browser can't decode its own recording | "This browser couldn't make the WAV file. Save MIDI still works."; leaving still asks first, and **Save MIDI** works | no file |
| The writers on their own | | MIDI: the numbers in the MIDI standard's examples written byte for byte; one middle C of 0.5 s makes exactly the 50 bytes the standard describes; a key struck again ends before it starts again. WAV: two moments of stereo make exactly the 52 bytes of the WAV layout, with a too-loud sample cut at the edge |

The harp, the strings, the guitars' notes and the layer, in `frontend/tests/test_instruments.py`. Most checks use stand-in recordings whose length says which instrument and note each is, so the test knows exactly which recording played; the last ones load the real files. Measured on 6 Dec 2026, the guitars on 16 Dec:

| Check | What the page shows | What the audio system was asked to do, or measured |
|---|---|---|
| Harp, Strings, then each guitar: the keys C2, C7, E4 and B5 in Dark with Spread 3 (notes from C1 to C8) | | each note from the nearest recording, tuned by 2 semitones at most; C1 and C8, past both ends of each range, an octave nearer |
| Strings, Ring 10 s, a chord held | | the recording repeats from 1 s to 4 s until the note ends 10.106 s after it starts; a recording too short for that plays once through |
| Every real strings recording, made ready as the page does it | | the sample before the jump back equals the sample before the repeated part starts, so the jump lands where the sound already is; no step in the 0.3 s blend before it is half again as big as the biggest in the 0.3 s before that |
| Synth with a Classical piano layer at 50%, a strummed chord held | the slider reads 50% | each note on both, starting together, none stopped by the other; the layer's level half the sound's, and the squares of both add up to the square of the sound's level alone. At 100% the two are equal |
| The Layer menu | None, Classical piano, Harp, Strings, Nylon guitar, Acoustic guitar and Synth; the sound's own name can't be chosen. If the sound becomes the layer's: "The layer is the same as the sound, so it adds nothing." | the sound once, at its full level |
| The level slider | not there with no layer; 50% at first; the arrow keys move it by 10% between 10% and 100%; **Update** saves the layer and the level, and loading the preset after a reload brings them back | a letter typed on it plays nothing |
| A layer still loading, then loaded; a layer that fails | "Loading the harp…", then nothing; "The harp didn't load, so there is no layer. Reload the page to try again." | the sound alone, at its full level, then both |
| **Record** a chord with a layer, **Save MIDI** | | each note once |
| 50 different notes with a layer, the longest ring | | the 2 oldest of the sound and the 2 oldest of the layer fade; each part keeps its own 48 |
| The real files, a C major chord held 0.6 s | | average level beside the synth's: harp 0.98, strings 0.87 (the piano: 0.91), nylon guitar 0.75, acoustic guitar 0.62. That is the first chord after the page opens, which is softer on every recorded sound; from the second chord on, both guitars measure 1.0 |
| Strings with a Classical piano layer at 100%, 2, 5 and 9 keys at the loudest settings | | the highest single sample: 0.50, 0.60 and 0.72, never above 1.0. Acoustic guitar with a Nylon guitar layer, the same keys: 0.48, 0.75 and 0.75 |

The guitars' fret noise, in `frontend/tests/test_guitars.py`, from the same record of the audio calls, on 16 Dec 2026:

| Check | What the page shows | What the audio system was asked to do |
|---|---|---|
| Choose the piano, each guitar, then the harp, with and without a guitar layer | the **Fret noise** switch only while a guitar is the sound or the layer, on at first | |
| Acoustic guitar, hold a C major chord, let go | | no noise while it is held; then one for each of C4, E4 and G4, 12 ms apart, each 7 dB quieter for every second its string rang |
| The same with a MIDI piano's pedal all the way down, then up | | no noise until the pedal comes up, then three. With the pedal half down, or after the notes have died away: none |
| Play C4, C4, D4, F4, C4, G4, C4, G4, each 0.4 s | | a slide from F4 on, where the hand moves 3 semitones or more: recordings 1, 2, 3, 4, then 1 again |
| Two keys at once; a chord after more than 4 s | | no slide |
| Switch it off, then reload | still off; no preset has a field for it | the notes, and no noise |
| **Record** a chord, **Save MIDI** | | the three notes only |

The sound level, measured by `frontend/tests/test_levels.py` from what the page sends to the speakers. 1.0 is the most a sound card can play; above it the wave is cut off flat, which sounds harsh. The single highest sample varies a little from run to run, so these are the ranges of three runs on 23 Nov 2026:

| Check | Measured |
|---|---|
| One key at velocity 90, pressed at strength 20, 50, 80, 100 and 127 | 0.02, 0.10-0.11, 0.19-0.21, 0.26-0.28, 0.34-0.40: louder at every step |
| One key at the loudest settings (velocity 127, strength 127, six notes, brightest tone) | 0.34-0.35, about a third of the range |
| 2, 3, 5 and 10 keys together at the loudest settings | 0.46-0.51, 0.63-0.68, 0.72-0.75, 0.74-0.79: never above 1.0 |
| 30 fast two-key chords with the sustain pedal on | 0.80-0.82 at most |
| The same chord 16 times in a row, on a ringing preset, a short one and a strummed one | the loudest repeat's average level is at most 9% above the usual one. Its single highest sample varies more, up to about 30%, by chance: it depends on how the new notes' waves line up with the echo and the old notes. It stays far below 1.0 |
| The same chord 10 times with the pedal down | always 18 oscillators sounding: one chord of 6 notes, the one before replaced each time |

How the level is kept even: each note of a chord takes a share of the level, so six notes are richer, not louder, than one; a note that is struck again replaces the one still ringing, as a piano hammer restarts its string; and a limiter turns the level down only when many keys together come near 1.0.

Trying to break the keyboard, in `frontend/tests/test_stress.py`:

| Attempt | Result |
|---|---|
| A Hebrew keyboard layout, Caps Lock, or Shift pressed while a key is down | the keys play and are released: they are read by their place on the keyboard, not by the letter |
| Ctrl+A, Alt+S, a right click or a middle click on a key | nothing plays and nothing stays held |
| Press a key and drag the mouse off the keyboard | released |
| Nine keys at once, then the window loses focus | all nine sound; all are let go |
| Velocity 5000, Strum 99999 or Ring 100000000 in a preset, changed on its way from the backend (which never sends them), so the radar's limits are skipped | no louder than velocity 127, 200 ms a note, and the limits of attack and ring |
| Every sound field empty (`null`) in such a preset | still plays, quietly |
| 150 six-note chords as fast as a script can press, with the sustain pedal on | half a second later 48 notes sound, the limit; the oldest fade out |
| A key held long after its note ended, then released | no error |
| 18 mode changes in a row | the keyboard ends on the last one |
| The backend stopped | the loaded keyboard keeps playing; after a change it shows "Can't reach the backend…", hides the keys and plays nothing, and the piano stays connected |
| The chords fail to load while a piano is connected | the piano stays connected and plays nothing until the chords come back |

Two more cases are only in `frontend/tests/test_presets.py`, because a hand is too slow for the first and the second needs many presets: three clicks on **Save** in the same instant store one preset, and with more than 100 presets the list still shows every one, including a new one.

## Checks by hand, with the sentences the page showed

These were done in a browser with both servers running before the automated tests existed, on the EX2 page, which had a form for each preset and typed number fields. The redesign replaced the forms with the Save panel and the fields with the radar, which can't go past a limit; the tests now repeat what still applies.

| Check | What the page shows | Backend log |
|---|---|---|
| Add "Sunday morning" (hopeful, G) | "Added Sunday morning." and the preset in the list; still there after a reload | `POST /presets` 201 |
| Open it, set Density to 6, **Save changes** | "Saved Sunday morning."; still 6 after a reload | `PATCH /presets/4` 200 |
| Open it, **Delete** | "Deleted Sunday morning."; gone from `curl -sS localhost:8000/presets` too | `DELETE /presets/4` 204 |
| Add with a name of only spaces | "Give the preset a name before saving." | no new line: nothing was sent |
| Add with an empty name | The browser marks the field and sends nothing | no new line |
| Type 12312 in Space | The field is outlined in red while typing. When the cursor leaves it, it becomes 100, with the note "12312 is too high: set to 100." | no new line |
| Type 0, 4.5 or nothing in Density | It becomes 1 ("0 is too low: set to 1."), 5 ("4.5 was rounded to 5.") or the value it had ("It can't be empty: put back.") | no new line |
| Type Density 9 and click **Add preset** at once | The preset is saved with Density 6, never 9 | `POST /presets` 201 |
| Type Space 12312 and press Enter in the field | The browser refuses and sends nothing | no new line |
| Send Density 9 anyway, past both frontend checks (with the browser's dev tools) | "Please fix: density: Input should be less than or equal to 6", and the form keeps what was typed | `POST /presets` 422 |
| Add a preset named `<b>b</b>[prize](http://e.co)` | The name exactly as typed: no bold text and no link | `POST /presets` 201 |
| Delete a preset with curl, then **Save changes** on it in the page | "That preset was deleted, maybe in another tab. Save the sound as a new preset to keep it." The list reloads by itself, so the ticket goes | `PATCH` 404 |
| Stop the backend, then **Save changes** | "No reply from the backend, so the preset may or may not have been saved. Look for it in the list before you try again." The page tries to reload the list, and says it can't reach the backend | none |

Where a rule is checked today: `SavePanel.tsx` checks for an empty name before any request, and the radar keeps every number inside its limits; the backend checks everything and is the only one that counts, because curl skips the page.
