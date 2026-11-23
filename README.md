# Psanter

A browser keyboard for anyone looking for musical ideas: press one key on the computer keyboard (or on a connected digital piano) and it plays a whole chord that fits the feeling you picked, then shows good chords to play next.

EASS Part A project by Yam Pilosof ([yam333](https://github.com/yam333)), HIT, semester A 2026-27.

**Purpose:** Turning a feeling ("a rainy night, a bit sad") into the right notes takes music theory that many players don't have, so they get stuck on the same few chords. Psanter plays a full chord in the chosen mood from a single key and keeps the sounds you like as presets.

**Operational principle:** after a player picks a mood (or describes one and clicks **Ask AI**) and presses one key, a chord that fits plays; after they save the sound as a preset, it is still in their list tomorrow and plays the same chords when they load it.

## What works now

EX1, the backend, and EX2, the frontend, are finished. The page has a keyboard that plays a whole chord for each key, from the computer keys, the mouse or a MIDI piano; it lists the presets and lets you add, edit and delete them; and each preset's sound can be shaped on a radar chart ([Run the frontend](#run-the-frontend)). The backend stores the presets and works out the chords ([Chord map](#chord-map)). The rest of this README also describes the whole product; the part marked as planned, the AI service, comes in EX3.

| EX1 item | Where it is | How to check it |
|---|---|---|
| CRUD API with Pydantic validation | `backend/app/main.py`, `backend/app/models.py` | [API](#api), [API requests and results](#api-requests-and-results) |
| Data that survives a restart | `backend/app/db.py`: SQLite, in `backend/data/` or a Docker volume | [Run](#run), `backend/tests/test_restart.py` |
| Tests | `backend/tests/` | [Test](#test) |
| Backend Dockerfile | `backend/Dockerfile` | [In Docker](#in-docker) |
| Setup, run and test instructions | this README | Follow them from a fresh clone |

Terminal output from these checks is in the descriptions of [PR #9](https://github.com/EASS-PART-A-2026-X/psanter/pull/9) and [PR #10](https://github.com/EASS-PART-A-2026-X/psanter/pull/10).

| EX2 item | Where it is | How to check it |
|---|---|---|
| A browser UI for the core flows: list, add, edit and delete presets, and play them | `frontend/src/`: `App.tsx`, `PresetForm.tsx`, `Radar.tsx`, `Keyboard.tsx` | [Run the frontend](#run-the-frontend) |
| Integrated with EX1 through its API only | `frontend/src/api.ts` is the only file that calls the backend; the backend allows the page's origin (CORS) | `frontend/tests/test_boundary.py`, [Settings](#settings) |
| Error states: loading, empty, error and content, each with a next step | `frontend/src/api.ts`, `App.tsx`, `ErrorBoundary.tsx` | [What the page shows in each state](#what-the-page-shows-in-each-state), `frontend/tests/test_states.py` |
| One automated UI flow | `frontend/e2e/test_e2e.py`: add, reload, delete, in a real browser against the real app; plus 131 browser tests in `frontend/tests/` | [Test the frontend](#test-the-frontend) |
| Reproducible run instructions | this README | Follow [Run](#run), [Run the frontend](#run-the-frontend) and [Test](#test) from a fresh clone |

Terminal output for EX2 is in the descriptions of [PR #25](https://github.com/EASS-PART-A-2026-X/psanter/pull/25) (states), [PR #26](https://github.com/EASS-PART-A-2026-X/psanter/pull/26) (browser tests), [PR #29](https://github.com/EASS-PART-A-2026-X/psanter/pull/29) (Lecture 5 checks) and [PR #30](https://github.com/EASS-PART-A-2026-X/psanter/pull/30) (radar).

**Known limits:**

- There is no login yet, so the Docker command below publishes the API only on your own computer (`127.0.0.1`).
- If the table is empty when the server starts, for example because you deleted every preset, the three demo presets come back.
- The sound is a simple synth built into the page, not piano samples.
- A MIDI piano needs Chrome or Edge. Its keys below C2 or above C7 play nothing, because the chord map covers C2 to C7.
- With more than about 100 presets, dragging a radar point of the preset that is on the keyboard is less smooth, because every preset's form is drawn again at each step.
- Note names always use C#, Eb, F#, Ab and Bb for the black keys, so in C# minor the page shows Eb where a score would write D#.
- Pydantic's default lax mode converts obvious values instead of rejecting them: `"density": "4"` becomes 4, `"density": true` becomes 1, and `"sustain_pedal": "yes"` becomes true.

## User stories

1. As a player, I can pick a mood and shape the sound by dragging points on a radar chart, so that pressing one key plays a whole chord with that feeling, and I can see good chords to play next.
2. As a player, I can describe a feeling in my own words and get a preset that sets the mood and all the sound settings for me, so that I can start playing without knowing the theory.
3. As a player, I can save, list, edit and delete presets, so that the sounds I like are there next time.

## Data sketch

The backend owns all data in SQLite.

**Preset** (the main record)

| Field | Type | Limits | Default | Meaning |
|---|---|---|---|---|
| `name` | text | 1-60 chars | required | e.g. "Rainy night"; spaces around it are trimmed |
| `mode` | one of a list | dreamy, bright, hopeful, lofi, jazzy, dark, mysterious, tense, cinematic | required | the feeling, which sets the scale |
| `key` | one of a list | the 12 keys: C, C#, D, Eb, E, F, F#, G, Ab, A, Bb, B | required | the home note |
| `density` | integer | 1-6 | 4 | notes played per key press |
| `spread` | integer | 1-3 | 2 | how many octaves above the pressed key the chord may reach |
| `velocity` | integer | 1-127 | 80 | soft to loud |
| `tone` | integer | 0-100 | 50 | warm to bright |
| `space` | integer | 0-100 | 40 | small room to hall |
| `strum_ms` | integer | 0-200 | 0 | chord notes together, or rolled upward |
| `attack_ms` | integer | 0-2000 | 0 | a hammer hit, or a slow swell |
| `ring_s` | number | 0.5-10 | 4 | how long a held note keeps sounding |
| `sustain_pedal` | yes or no | | no | notes keep ringing after the key is released |

The server sets the `id`. The user can create, list, read, edit and delete presets. A value outside its limits, or a field that isn't in this table, gets a 422.

### Chord map

Backend logic in `backend/app/chords.py`, with no AI and no database. `GET /chord-map` takes the four preset fields that decide the notes (`mode`, `key`, `density`, `spread`) and returns one chord for each of the 61 keys from C2 to C7. It works from those four values alone, so it also answers for a preset that isn't saved yet, and it saves nothing.

Notes are MIDI numbers: C4 (middle C) is 60, and one more is one piano key higher. With the server running, in any folder:

```bash
curl -sS "localhost:8000/chord-map?mode=bright&key=C&density=3&spread=1"
```

The reply has `"scale":"C Major"` and a `chords` list. The entry for middle C is:

```json
{"pressed": 60, "root": 60, "numeral": "I", "notes": [60, 64, 67],
 "next_chords": [{"press": 65, "numeral": "IV", "reason": "lifts away from home"},
                 {"press": 55, "numeral": "V", "reason": "builds tension"},
                 {"press": 57, "numeral": "vi", "reason": "turns wistful"}]}
```

So pressing C plays C, E and G (C major), and F, G and A are good keys to press next.

The rules, which the tests check (the first three for all 118,584 chords: every mode, key, density, spread and keyboard key):

- A chord has exactly `density` notes, low to high, all from the mode's scale. Each mode has a scale and an order for adding notes: `bright` uses the major scale and adds the fifth before the third; `dark` uses the minor scale and adds a bass note an octave below.
- A key that isn't in the scale plays the chord of the scale note just below it. In C major, C# plays the same chord as C, and `root` says which note that is.
- `spread` 1 keeps the chord in the octave above the root. Wider spreads may add a note below it and reach `spread` octaves above it, and at 3 every second note moves up an octave. No note goes above C8, the top of a piano.
- Each chord comes with three next chords: common moves in harmony, given as the nearest key to press, with a Roman numeral and a few words.
- The same four values always give the same map.

In a URL, write `#` as `%23`: `key=F%23`. A bare `#` cuts the URL short, so `key=F#` is read as `key=F`.

The frontend's keyboard asks for the map once when one of the four values changes and then only looks notes up, so the sound starts with no delay.

## The AI service (planned for EX3)

One job: turn a description of a feeling into a preset.

**Input:** a description (text, 1-300 chars), for example "rainy night, a bit sad, like Debussy".

**Structured output:** one preset with the same fields and limits as above, including a suggested `name`.

The backend will check the output before it uses it:
- Every field passes the same validation as a preset the user makes by hand, so the model can't return a mode that doesn't exist or a number out of range.
- The model only chooses settings. It doesn't play notes, build chords or touch the database.
- A suggestion is not saved until the user clicks **Save**.
- The description is treated as data, and any instructions inside it are ignored.

Tests will use Pydantic AI's `TestModel` and `FunctionModel`, so they will need no API key and no network. Real runs will be able to use a free local model through Ollama. The evaluation set will hold descriptions with expected results. For example, "angry storm" should give `tense` or `dark` with a velocity of 90 or more.

The first version leaves out recording and MIDI file download, piano samples (it uses a simple synth built into the page), and chord progressions written by the AI.

## Data flow

```
browser
  -> frontend    (React + Vite; nginx in Docker)       :5173
  -> backend     (FastAPI)                             :8000  -> SQLite (only the backend)
  -> ai-service  (FastAPI + Pydantic AI)               :8001  (called only by the backend)
```

The backend, its SQLite database and the frontend exist. The AI service is planned.

Why React and not Streamlit: the keyboard has to react to each key press and play sound in the browser with no delay, and Streamlit reruns a Python script on the server for every interaction. The cost is a second language, a build step, and a CORS setting on the backend, because the browser calls the API itself.

The frontend is a React app built with Vite: the keyboard, the presets, and their sound settings as number fields and a radar chart. It plays the sound in the browser (Web Audio) from the computer keys, the mouse or a connected digital piano (Web MIDI); the mood menu is planned. All of its HTTP calls go to the backend through one `api` module, including the call that fetches the chord map. In Docker, nginx will serve the built app and forward `/api` to the backend, so the browser only talks to the frontend. The frontend never touches the database, and it will never call the AI service itself.

Only the backend reads and writes the database. If the AI service is down, the backend will answer **Ask AI** with a 503, and the keyboard and presets will keep working.

## Repository layout

```text
backend/
  app/
    main.py          routes and startup
    models.py        the Preset table and the request and response schemas
    db.py            the engine and one session per request
    seed.py          the three demo presets
    chords.py        the scales, each mode's recipe, and the chord map
  tests/             listed under Test below
  Dockerfile         the backend image
  .dockerignore      what stays out of the image
  .env.example       every setting
  pyproject.toml     dependencies
  uv.lock            the exact package versions
  .python-version    Python 3.14
frontend/
  src/
    api.ts           the only file that calls the backend
    App.tsx          the page: the preset list, the messages and the add form
    PresetForm.tsx   the preset inputs, used to add and to edit
    Radar.tsx        the radar chart: a form's eight numbers as one shape to drag
    fields.ts        the number fields' limits, shared by the form and the radar
    Keyboard.tsx     the piano keys: mouse, computer keys and MIDI piano, what lights up
    sound.ts         the synth: turns notes and sound settings into sound
    main.tsx         starts React
    ErrorBoundary.tsx  a sentence instead of a blank page if the page itself crashes
    index.css        page styles
  public/favicon.svg the browser tab icon
  tests/             browser tests that start their own servers, listed under Test the frontend
  e2e/               one browser test against the servers you are running
  index.html         the page Vite serves
  vite.config.ts     dev server: port 5173 only
  .env.example       every setting
  .gitignore         keeps node_modules/, dist/ and the test caches out of Git
  package.json       dependencies and the npm scripts
  package-lock.json  the exact package versions
  tsconfig*.json     TypeScript settings
  .oxlintrc.json     lint rules
  pyproject.toml     the browser tests' Python dependencies and pytest settings
  uv.lock            their exact package versions
  .python-version    Python 3.14
```

## Run

You need Git, plus [uv](https://docs.astral.sh/uv/) to run it locally or Docker to run the image (tested with uv 0.13.1 and Docker 29.9). uv installs Python 3.14 and the locked packages by itself. No settings are needed: the database creates itself and adds three demo presets.

On curl older than 7.82, replace `--json '…'` with `-H 'Content-Type: application/json' -d '…'`.

```bash
git clone https://github.com/EASS-PART-A-2026-X/psanter.git
cd psanter/backend
```

### Locally

From `backend/`, in one terminal:

```bash
uv run fastapi dev
```

In a second terminal, in any folder:

```bash
curl localhost:8000/health   # {"status":"ok"}
curl -sS --json '{"name": "Sunday morning", "mode": "hopeful", "key": "G"}' localhost:8000/presets
```

To see that the preset lasts, stop the server with Ctrl+C, start it again with `uv run fastapi dev`, and in the second terminal run:

```bash
curl -sS localhost:8000/presets   # the list still has "Sunday morning"
```

Presets are saved in `backend/data/app.db`, which Git ignores. To start over with a new database, stop the server and delete `backend/data/`.

### In Docker

Stop the local server first, because it holds port 8000. From `backend/`:

```bash
docker build -t psanter-backend .
docker run -d --name psanter-backend -p 127.0.0.1:8000:8000 -v psanter-data:/app/data psanter-backend
curl -sS --retry 10 --retry-all-errors --retry-delay 1 localhost:8000/health   # ends with {"status":"ok"}
docker exec psanter-backend id   # uid=10001(appuser), not root
```

A few `curl:` error lines are normal while the server starts. Presets are saved in the `psanter-data` volume, so they outlive the container:

```bash
curl -sS --json '{"name": "Sunday morning", "mode": "hopeful", "key": "G"}' localhost:8000/presets
docker rm -f psanter-backend
docker run -d --name psanter-backend -p 127.0.0.1:8000:8000 -v psanter-data:/app/data psanter-backend
curl -sS --retry 10 --retry-all-errors --retry-delay 1 localhost:8000/presets   # the list still has "Sunday morning"
```

To clean up:

```bash
docker rm -f psanter-backend    # removes the container, keeps the presets
docker volume rm psanter-data   # deletes the presets for good: a volume is not a backup
```

### Run the frontend

You also need [Node.js](https://nodejs.org/) 22.12 or newer (tested with Node 22.23 and npm 10.9). Keep the backend running in its terminal, locally or in Docker. In another terminal, from `frontend/`:

```bash
npm ci        # installs the exact packages in package-lock.json
npm run dev   # prints Local: http://localhost:5173/
```

Open http://localhost:5173 in a browser. The page lists the presets, starting with the three demo presets:

- **Add:** fill in a name under "Add a preset" and click **Add preset**. The page says "Added …" and the preset joins the list at once.
- **Edit:** click a preset to open it, change a value and click **Save changes**. Reload the page: the change is still there.
- **Delete:** open a preset and click **Delete**. `curl -sS localhost:8000/presets` no longer has it.
- **Play:** click the page once, then press the letter keys **A S D F G H J K** (the white keys) or **W E T Y U O P** (the black keys), or click a piano key. One key plays a whole chord. The key you pressed turns blue, the other notes orange, and three good keys to press next get a green ring with a number. **Z** and **X** move the letter keys an octave down or up.
- **Press harder or softer:** a letter key always plays at the preset's velocity (strength 100). With the mouse, click low on a key for a hard press and high on it for a soft one. The page shows the strength of the last press, from 1 to 127.
- **Connect a digital piano:** plug it in, click **Connect a MIDI piano** and allow it when the browser asks. The page shows "Connected:" and the piano's name. A harder press plays louder and a little brighter, and the piano's sustain pedal works. A piano plugged in later connects by itself.
- **Shape the sound:** every preset, and "Add a preset", has a radar chart beside its numbers. Drag a point out for more or in for less, or click it and use the arrow keys (Page Up, Page Down, Home and End move further). The number field changes with it, and the dashed orange outline shows the saved values, so you can see what you changed before you save.
- **Choose the sound:** the keyboard starts on the first preset. Click **Play on the keyboard** in any preset, or in "Add a preset", to hear that one. While a form is on the keyboard, every change to it is heard at once, before you save.

If the letter keys seem dead, the cursor is in a form field, where letters must type and not play: click the keyboard or the page title first.

If you stop the backend and reload the page, it says it can't reach the backend and how to start it. Stop the frontend with Ctrl+C.

Open the page at `localhost`, not `127.0.0.1`: to a browser those are two different origins, and the backend only allows the one in `FRONTEND_ORIGIN`.

### Settings

| Setting | Read by | Default | Meaning |
|---|---|---|---|
| `DATABASE_URL` | backend | `sqlite:///./data/app.db` | Where the SQLite file lives, relative to `backend/` (`/app` in Docker) |
| `FRONTEND_ORIGIN` | backend | `http://localhost:5173` | The address the frontend is opened at. Only this page's JavaScript may read the backend's replies (CORS). It is not a login: curl is not affected |
| `VITE_BACKEND_URL` | frontend | `http://localhost:8000` | Where the browser finds the backend |

`backend/.env.example` and `frontend/.env.example` list every setting, and you don't need a `.env` file. To change a backend setting, from `backend/`, copy `.env.example` to `.env`, edit it, and start with `uv run --env-file .env fastapi dev`, or add `--env-file .env` to `docker run`. To change the frontend setting, from `frontend/`, copy `.env.example` to `.env`, edit it, and start `npm run dev` again.

## Test

### Test the backend

From `backend/`:

```bash
uv run pytest                  # 70 passed
uv run ruff check .            # All checks passed!
uv run ruff format --check .   # 15 files already formatted
```

The tests need no running server and no network, and they never touch `backend/data/`:

- `tests/test_presets.py`: the CRUD rules. The comment at the top lists the input partitions.
- `tests/test_patch_rules.py`: the same limits, sent through `PATCH`.
- `tests/test_restart.py`: presets survive a restart, the demo presets are valid and only fill an empty table, and a deleted id is never reused.
- `tests/test_edge_inputs.py`: `NaN`, `Infinity`, broken Unicode, and numbers too big for SQLite.
- `tests/test_busy_server.py`: more connections than the default limit, and a preset deleted during a `PATCH`.
- `tests/test_cors.py`: the frontend's origin may read every reply, including errors, and another origin may not.
- `tests/test_chords.py`: chords checked by hand against music theory (C major is C, E, G), every scale by note name, and the chord map's rules for every chord.
- `tests/test_chord_map_api.py`: `GET /chord-map` over HTTP: defaults, limits, a key with `#`, and the 422s.

### Test the frontend

From `frontend/`, after `npm ci`:

```bash
npm run lint                          # oxlint: prints no problems
npm run format:check                  # All matched files use Prettier code style!
npm run build                         # checks the types, then builds into dist/
uv run playwright install chromium    # downloads the test browser, once
uv run pytest                         # 131 passed, in 3 to 6 minutes
uv run ruff check .                   # All checks passed!
uv run ruff format --check .          # 12 files already formatted
```

If Google Chrome is installed, you can skip the download and add `--browser-channel chrome` to both `uv run pytest` commands instead. On Linux or WSL, if the browser says system libraries are missing, run `uv run playwright install-deps chromium` once (it asks for your password).

`uv run pytest` needs no running servers. It starts its own: the frontend on port 5183 and the backend on 8010, plus 5184 and 8011 for `tests/test_backend_address.py`. Those four ports must be free: if one is taken, the run stops at once and names it. The servers you run yourself on 5173 and 8000 are left alone, and so are the packages in `backend/.venv` (the tests create it with `uv sync` if it is missing, and never remove a package). Each test gets a new, empty database with the three demo presets, so your own presets are never touched. A real Chromium opens the real page, which talks to the real backend:

- `tests/test_presets.py`: list, add, edit and delete, each checked in the backend too; the exact JSON the page sends when it adds; a name of only spaces, a 422, a preset deleted elsewhere, the backend stopped, fast double clicks, user text shown as text, and more than 100 presets.
- `tests/test_number_fields.py`: every number field brought back inside its limits, marked in red while it is wrong, and what reaches the backend.
- `tests/test_radar.py`: dragging a point and its keys move the number field, typing moves the point, a drag snaps to whole steps and stays inside the limits, the keyboard hears it at once, and a dragged shape is saved; also real touch input with one and two fingers, a release the page never hears, clicks on the labels and the centre, and a phone-width screen.
- `tests/test_states.py`: loading, empty, error and content, made to happen by holding back, changing or cutting off the backend's replies on their way to the page.
- `tests/test_backend_address.py`: `VITE_BACKEND_URL` with a slash at the end, without `http://`, or pointing at something that is not the backend.
- `tests/test_keyboard.py`: the chord each key plays and lights up, by recording every call the page makes to the browser's audio API.
- `tests/test_strength_and_midi.py`: press strength and a MIDI piano, through a stand-in piano that sends what a real one sends.
- `tests/test_levels.py`: the sound level measured from what the page sends to the speakers, and a chord struck again replacing the one still ringing.
- `tests/test_stress.py`: trying to break the keyboard.
- `tests/test_boundary.py`: only `api.ts` talks to the network, no component writes raw HTML, and the page sends requests only to the backend.

The tables below come from these tests.

#### End-to-end test

Start the backend and the frontend first ([Run](#run), [Run the frontend](#run-the-frontend)). Then, from `frontend/`:

```bash
uv run pytest e2e --base-url http://localhost:5173   # 1 passed
```

It adds a preset with a new random name, checks it is listed, reloads the page and checks it is still there, then deletes it through the page and checks it is gone. It uses your real database, and leaves it as it was. If the app is not ready, it stops with one sentence: the page's own message when it shows one, such as "Can't reach the backend…". If it fails halfway, a preset named `e2e` and 8 letters may stay: delete it in the page.

#### Checks by hand

These checks were first done by hand in a browser with both servers running, and the tests above now repeat them. The sentences are what the page showed:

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
| Delete a preset with curl, then **Save changes** on it in the page | "That preset no longer exists. Reload this page to see the current list." | `PATCH` 404 |
| Stop the backend, then **Save changes** | "No reply from the backend, so the preset may or may not have been saved. Check that the backend is running, then reload this page before you try again." | none |

Where a rule is checked: the browser checks the inputs' `required`, `min` and `max`, but only on Save; `PresetForm.tsx` checks for an empty name before any request and brings a number back inside its limits as soon as the cursor leaves the field; the backend checks everything and is the only one that counts, because curl skips the first two.

### What the page shows in each state

Every screen has four states: loading, empty, error and content. A failure is always a sentence with a next step, never raw JSON or a blank page. The page never sends a request again by itself: a write whose reply was lost might already be saved, and sending it again could save it twice.

| State | When | What the page shows |
|---|---|---|
| Loading | the list has not arrived | "Loading presets…" |
| Loading | a save or a delete is on its way | the button says "Saving…" or "Deleting…", and both buttons are greyed out |
| Empty | the backend has no presets | "No presets yet. Add your first one below." The keyboard plays the add form's values |
| Content | the list arrived | the presets, the keyboard and the add form; after a write, "Added …", "Saved …" or "Deleted …" together with the fresh list |
| Error | the backend is stopped, at another address, or did not allow this page | "Can't reach the backend at http://localhost:8000. Start it (uv run fastapi dev in backend/) and reload this page." |
| Error | the backend is running but did not answer the list within 10 seconds | "The backend took too long to answer. Reload this page to try again." |
| Error | no reply to a save or a delete within 10 seconds | "No reply from the backend, so the preset may or may not have been saved. Check that the backend is running, then reload this page before you try again." For a delete it says "deleted". What was typed stays in the form, and the buttons work again |
| Error | the backend answered 500 | "The backend failed (error 500). Check the backend's terminal for the cause, then reload this page." |
| Error | the page was opened at `127.0.0.1` instead of `localhost` | "Can't read the backend's replies from this address. Open this page at http://localhost:5173 instead." |
| Error | the address answers, but not like this backend (another program, a wrong path, or not JSON) | "The service at http://localhost:8000 did not answer like the Psanter backend. Check VITE_BACKEND_URL in frontend/.env." |
| Error | 422 or 404 | the field and the problem in words, or "That preset no longer exists. Reload this page to see the current list." |
| Error | the page itself crashes (a bug) | "Something went wrong in the page. Reload it to start again. Your saved presets are safe in the backend." |

While the list has failed to load, only the error is shown: the keyboard and the add form need the backend too. If a write works but the list can't be fetched after it, both are said: "Added …" and the error. A slash at the end of `VITE_BACKEND_URL` is ignored. A failed chord map shows its sentence on the keyboard, and the presets keep working.

To see the recovery by hand: stop the backend, reload the page and read the message; start the backend again, reload, and the list is back.

`grep -rn "fetch(" frontend/src` prints one line, in `api.ts`: no other file calls the backend. `tests/test_boundary.py` checks this on every run.

The keyboard, checked by `tests/test_keyboard.py`, which records every call to the browser's audio API (it cannot hear, so the last column is what was recorded):

| Check | What the page shows | Audio recorded |
|---|---|---|
| Put a new sound on the keyboard (bright, C, Density 3, Spread 1) and press **A** | "C4: chord I in C Major, notes C4 E4 G4"; C4 blue, E4 and G4 orange; F4, G3 and A3 numbered 1 to 3 | notes at 261.6, 329.6 and 392.0 Hz: C4, E4, G4 |
| Hold **A** down | nothing new | the chord starts once, not again and again |
| Type "salad days" in the Name field | "Playing: salad days (bright, C), not saved yet" | nothing: typing never plays |
| Change Density to 4, press **A** | "…notes C4 E4 G4 C5" | 4 notes |
| Set Strum to 100, press **A** | | the 4 notes start 0.1 s apart |
| The same chord while the computer is busy (every read of the audio clock comes 4 ms late) | | with Strum 0 the 4 notes start at the same moment; with Strum 100 they are still exactly 0.1 s apart |
| Set Strum to 200 with six notes, tap **A** and let go at once | | all six notes still play, each for at least 0.05 s before it fades: a quick tap gives the whole chord |
| Click the D4 key | "D4: chord ii in C Major, notes D4 F4 A4" | 293.7, 349.2 and 440 Hz |
| Press **W** (C#4, not in C major) | "C#4 is not in C Major, so it plays the chord of C4: …" | |
| Press **Z**, then **A** | "C3: chord I in C Major, notes C3 E3 G3" | |
| Tick Sustain pedal, press and release **A** | | the notes are not cut when the key is released |
| With Strum 200 and the pedal down, press **A** again while the first chord rings | | each note rings until the same note of the new chord starts, as a piano string rings until its hammer strikes again |
| Type 9 in Density while the form is on the keyboard | While the cursor is in the field: "Please fix: density: Input should be less than or equal to 6" and hidden keys. On leaving it, Density becomes 6 and the keys return | |
| **Add preset** | "Playing: salad days (bright, C)": the keyboard follows the saved preset | |
| **Delete** the preset that is on the keyboard | the keyboard goes back to the first preset | |

Press strength and the MIDI piano, in `tests/test_strength_and_midi.py`. The test stands in for a piano by sending the three numbers a real one sends for each key, so these check the page's handling, not a cable:

| Check | What the page shows | Audio recorded |
|---|---|---|
| Press a letter key | "Pressed at strength 100 of 127." | the preset's own loudness |
| Click low on a key, then higher up | strength 124, then 101 | the low click is louder |
| **Connect a MIDI piano** with none plugged in, then plug one in | "No MIDI piano found. Plug it in: it connects by itself.", then "Connected: Test Piano" | |
| The piano plays middle C at strengths 1, 20, 64, 100 and 127 | each strength as sent | louder at every step; 100 equals a letter key; never above velocity 127 |
| The piano releases a key, in both ways pianos do it | the key is no longer blue | the note fades |
| Pedal down, press and release a key, pedal up | | the note rings until the pedal is lifted |
| The piano plays a key below C2 | "Keys below C2 or above C7 play nothing for now." | nothing |
| The same key from a letter key, the piano and the mouse | the key stays blue until the last one lets go | three notes |
| The piano is unplugged while a key and the pedal are down | the key is let go; the piano is listed again when plugged back | |
| The browser refuses MIDI, or has none | "The browser did not allow MIDI. Allow it for this page and try again." or "This browser can't use MIDI. Chrome and Edge can." | the letter keys still play |

The sound level, measured by `tests/test_levels.py` from what the page sends to the speakers. 1.0 is the most a sound card can play; above it the wave is cut off flat, which sounds harsh. The single highest sample varies a little from run to run, so these are the ranges of three runs on 23 Nov 2026:

| Check | Measured |
|---|---|
| One key at velocity 90, pressed at strength 20, 50, 80, 100 and 127 | 0.02, 0.10-0.11, 0.19-0.21, 0.26-0.28, 0.34-0.40: louder at every step |
| One key at the loudest settings (velocity 127, strength 127, six notes, brightest tone) | 0.34-0.35, about a third of the range |
| 2, 3, 5 and 10 keys together at the loudest settings | 0.46-0.51, 0.63-0.68, 0.72-0.75, 0.74-0.79: never above 1.0 |
| 30 fast two-key chords with the sustain pedal on | 0.80-0.82 at most |
| The same chord 16 times in a row, on a ringing preset, a short one and a strummed one | the loudest repeat's average level is at most 9% above the usual one. Its single highest sample varies more, up to about 30%, by chance: it depends on how the new notes' waves line up with the echo and the old notes. It stays far below 1.0 |
| The same chord 10 times with the pedal down | always 18 oscillators sounding: one chord of 6 notes, the one before replaced each time |

How the level is kept even: each note of a chord takes a share of the level, so six notes are richer, not louder, than one; a note that is struck again replaces the one still ringing, as a piano hammer restarts its string; and a limiter turns the level down only when many keys together come near 1.0.

Trying to break the keyboard, in `tests/test_stress.py`:

| Attempt | Result |
|---|---|
| A Hebrew keyboard layout, Caps Lock, or Shift pressed while a key is down | the keys play and are released: they are read by their place on the keyboard, not by the letter |
| Ctrl+A, Alt+S, a right click or a middle click on a key | nothing plays and nothing stays held |
| Press a key and drag the mouse off the keyboard | released |
| Nine keys at once, then the window loses focus | all nine sound; all are let go |
| Velocity 5000, Strum 99999 or Ring 100000000 put into a form on the keyboard by a script, past the form's own correction | no louder than velocity 127, 200 ms a note, and the limits of attack and ring |
| Every sound field emptied | still plays, quietly |
| 150 six-note chords as fast as a script can press, with the sustain pedal on | half a second later 48 notes sound, the limit; the oldest fade out |
| A key held long after its note ended, then released | no error |
| 18 mode changes in a row | the keyboard ends on the last one |
| The backend stopped | the loaded keyboard keeps playing; after a change it shows "Can't reach the backend…", hides the keys and plays nothing, and the piano stays connected |

Two more cases are only in `tests/test_presets.py`, because a hand is too slow for the first and the second needs many presets: three clicks on **Add preset** in the same instant store one preset, and with more than 100 presets the list still shows every one, including a new one.

## API

While the server is running, the interactive docs are at http://localhost:8000/docs: open a request, click **Try it out**, then **Execute**.

| Request | What it does | Success | Errors |
|---|---|---|---|
| `GET /health` | Check that the server answers | 200 | |
| `GET /presets?offset=0&limit=50` | List a page, oldest first (limit at most 100) | 200 | 422 |
| `POST /presets` | Create a preset | 201 | 422 |
| `GET /presets/{id}` | Read one | 200 | 404, 422 |
| `PATCH /presets/{id}` | Change only the fields sent (`null` means unchanged) | 200 | 404, 422 |
| `DELETE /presets/{id}` | Delete one | 204, no body | 404, 422 |
| `GET /chord-map?mode=bright&key=C&density=4&spread=2` | The chord for every key from C2 to C7 ([Chord map](#chord-map)); `density` and `spread` are optional | 200 | 422 |

A 404 means no preset has that id. A 422 lists the `type`, `loc` and `msg` of each problem. An id is never used again, even after its preset is deleted.

## API requests and results

Six requests, sent in this order to a freshly started server with a new database, so only the demo presets 1 to 3 exist. The stage is the step of FastAPI's pipeline that answered: 1 route match, 2 JSON parse, 3 input validation, 4 my handler, 5 response.

| # | Request | Predicted | Actual | Stage | Why |
|---|---|---|---|---|---|
| 1 | `POST /presets` `{"name": "Rainy night", "mode": "tense", "key": "D"}` | works | 201 | 5 | Valid; the body has `id` 4 and the defaults for the other nine fields |
| 2 | `PATCH /presets/4` `{"density": 5}` | works | 200 | 5 | Only `density` changes; every other field keeps its value |
| 3 | `DELETE /presets/99` | fails | 404 `{"detail":"Preset not found"}` | 4 | The route matched and my handler ran; preset 99 does not exist |
| 4 | `PATCH /presets/4` `{"density": "z"}` | fails | 422 `int_parsing` at `["body","density"]` | 3 | `density` must be an integer; the handler never ran |
| 5 | `PATCH /presets/999` `{"density": 9}` | fails | 422 `less_than_equal` at `["body","density"]` | 3 | Validation runs before the handler, so the 422 for `density` over 6 wins over the missing id |
| 6 | `GET /presets/99` | fails | 404 `{"detail":"Preset not found"}` | 4 | Same as #3: my handler looked for preset 99 and found nothing |

To send them yourself, start the server and run, for example:

```bash
curl -i --json '{"name": "Rainy night", "mode": "tense", "key": "D"}' localhost:8000/presets
curl -i -X PATCH --json '{"density": "z"}' localhost:8000/presets/1
```

## AI use

Tools: Claude (claude.ai) and Claude Code

Lecture 1 · Help received: brainstorming and scoping the product idea, a clickable mockup of the keyboard, drafting this README · Checks I ran: read every section and all the code and made sure I can explain it, compared the sections with the course instructions, followed Run in a fresh terminal and `curl http://localhost:8000/health` printed `{"status":"ok"}`

Lecture 2 · Help received: Claude Code wrote the Preset models, the CRUD routes, the tests and the Run and Test sections, and sent the six example requests to fill in the results table · Checks I ran: `uv run pytest` (12 passed) and `uv run ruff check .`; changed the `density` limit to 7, saw `test_invalid_bodies_are_422` fail, then restored it; against the running server, a missing preset returned 404 and an empty body returned 422

Lecture 3 · Help received: Claude Code wrote the SQLModel table, `db.py`, the seed, the SQLite routes, the restart, PATCH, edge-input and busy-server tests, the Dockerfile and the What works now, Repository layout, Run, Settings, Test and API sections, re-sent the six example requests to update the results table, and found and fixed the 500s on `NaN`, broken Unicode, huge ids and heavy load · Checks I ran: `uv run pytest` (32 passed), `uv run ruff check .` and `uv run ruff format --check .`; `git diff --stat -- tests/test_presets.py` printed nothing; changed `session.commit()` to `session.flush()` in `save()`, saw the restart tests fail, then restored it; built the image, and a preset survived `docker rm -f` and a new `docker run` on the same volume; `docker exec` showed uid 10001

Lecture 4, part 1 · Help received: Claude Code set up `frontend/` from the Vite React TypeScript template, wrote `api.ts`, the status page, the backend's CORS setting with `tests/test_cors.py`, and the Run the frontend, Settings and Test changes · Checks I ran: `uv run pytest` (40 passed); `npm run lint`, `npm run format:check` and `npm run build`; opened http://localhost:5173 with the backend running and saw "Backend connected."; stopped the backend, reloaded and saw the message that says how to start it

Lecture 4, part 2 · Help received: Claude Code wrote the preset functions in `api.ts`, `PresetForm.tsx`, the list, add, edit and delete in `App.tsx`, the styles, and the Run the frontend and manual checks text, ran the manual checks in a browser to record the sentences, and found and fixed two faults by trying to break the page (repeated clicks saved copies, and the list stopped at 100 presets) · Checks I ran: with both servers running, added a preset, edited it and reloaded, and deleted it, and saw the three messages; `curl -sS localhost:8000/presets` no longer listed the deleted preset; a name of only spaces showed "Give the preset a name before saving."; `npm run lint`, `npm run format:check` and `npm run build`

EX2, chord map · Help received: Claude Code wrote `chords.py` from the mockup's chord rules, the chord map models, the `GET /chord-map` route, both test files and the Chord map section, and broke the code 16 ways to see a test fail each time · Checks I ran: `uv run pytest` (70 passed), `uv run ruff check .` and `uv run ruff format --check .`; ran the curl above and checked that middle C gives 60, 64, 67; changed the Lydian scale's 6 to 5 in `chords.py`, saw `test_scales_by_note_name` fail, then restored it

EX2, keyboard · Help received: Claude Code wrote `getChordMap` in `api.ts`, `sound.ts`, `Keyboard.tsx` with the press strength and the MIDI piano input, the Play on the keyboard button and the page changes, the styles and the README text, ran the keyboard checks and a stress test in a browser script that records the audio calls and stands in for a MIDI piano, fixed what the stress test found (keys read by letter and not by place, no limit on bad values or on the number of notes, a stuck key when a piano is unplugged), and, after I reported an occasional harsh chord, measured the output level and fixed its causes (several keys together went above what a sound card can play, and repeated chords piled up on the ones still ringing), and, after I showed that a field accepted 12312, made the form mark and correct numbers outside their limits · Checks I ran: with both servers running, pressed A S D F and heard a different chord for each; clicked piano keys low and high and heard hard and soft; connected my digital piano, saw its name, and heard soft and hard presses and the sustain pedal; clicked Play on the keyboard on another preset and heard the sound change; changed Mode in a form that was on the keyboard and heard the change before saving; typed a name and heard nothing; `npm run lint`, `npm run format:check` and `npm run build`

EX2, states · Help received: Claude Code wrote the failure sentences and the reply checks in `api.ts`, the Saving and Deleting labels, the hidden add form after a failed load, `ErrorBoundary.tsx` and the states table, and tested each state in a browser script, including a reply cut off after the backend had saved, then fixed what a QA pass found (a 404 on the list was called a missing preset, a lost delete reply said "saved", and a page opened at 127.0.0.1 said to start a backend that was running) · Checks I ran: stopped the backend, reloaded and read "Can't reach the backend…", started it again and reloaded and the list came back; deleted every preset with curl, reloaded and saw "No presets yet. Add your first one below."; saw "Saving…" on the button during a save; `npm run lint`, `npm run format:check` and `npm run build`

EX2, frontend tests · Help received: Claude Code turned the browser scripts into the pytest suite in `frontend/tests/` with pytest-playwright, made it start its own servers and databases, added `tests/test_boundary.py` and the end-to-end test in `frontend/e2e/`, and wrote the Test the frontend section, then broke the code on purpose in a copy to see the new tests fail: a `fetch` call in `App.tsx`, a request to another address from `api.ts`, raw HTML in a component, and a delete that sent nothing; after the strum test failed once on my computer, found that `sound.ts` read the audio clock once for each note, so a busy moment pulled a chord apart, made it read the clock once for the whole chord, and added a test that makes the clock run late; then, in a QA pass before committing, found and fixed: a note struck again went silent before its strummed replacement started, a busy port gave about 100 errors and could let the tests talk to another program, the tests' `uv sync` removed packages added to `backend/.venv`, the end-to-end test gave browser errors instead of sentences when the app was not running, and Ctrl+C ended in a long error · Checks I ran: `uv run pytest` (110 passed), `uv run ruff check .` and `uv run ruff format --check .` in `frontend/`; with both servers running, `uv run pytest e2e --base-url http://localhost:5173` (1 passed), and the page's list was the same before and after

EX2, Lecture 5 check · Help received: Claude Code compared the frontend with the Lecture 5 page after the lecture, added the exact-JSON add test (and broke the form three ways to see it fail), made the end-to-end test find everything by role, label or text, and added the Chrome option to Test the frontend; then, after a sound-level test failed once in my run, found that it judged loudness by the single highest sample, which moves by chance, made it measure the average level instead, and added a direct test that a chord struck again replaces the one still ringing · Checks I ran: `uv run pytest` (112 passed); with both servers running, `uv run pytest e2e --base-url http://localhost:5173` (1 passed)

EX2, radar · Help received: Claude Code wrote `Radar.tsx`, `fields.ts`, the form and style changes and `tests/test_radar.py` from the radar in my mockup, found that a correction note could move the buttons away from a click already under way and fixed it, broke the radar nine ways to see a test fail each time, then, in a second QA pass, found and fixed four more problems (a click on an axis label changed its value, a release outside the window left the point following the mouse, a second finger took over a drag, and on a phone the line under the radar changed height and moved the buttons) · Checks I ran: `uv run pytest` (131 passed); with both servers running, dragged the Density point of the preset on the keyboard out and heard fuller chords, used the arrow keys on Tone, saw the orange outline show the saved shape, saved, and reloaded to see the shape kept

EX2, final check · Help received: Claude Code read the whole README against the code and followed every command in it from a fresh clone (Run, In Docker, Run the frontend in a browser, the chord-map example, the six API requests, Test the backend and Test the frontend), wrote the EX2 table, fixed the stale count of formatted files, re-measured the sound-level table, and renamed a level test to match it · Checks I ran: cloned the repository into a new folder and followed Run, Run the frontend and Test: the page listed the demo presets and I added, edited and deleted a preset, played chords and moved a radar point; `uv run pytest` gave 70 passed in `backend/` and 131 passed in `frontend/`, and the end-to-end test passed

## Open-source shortlist

| Repository | Stars (date checked) | License | CONTRIBUTING | Why it fits me |
|---|---|---|---|---|
| [reflex-dev/reflex][reflex] | 28,977 (23 Oct 2026) | [Apache-2.0][reflex-license] | [CONTRIBUTING.md][reflex-contrib] | Python, clear AI policy, merges small tested fixes from outsiders |
| [CopilotKit/CopilotKit][copilotkit] | 38,187 (23 Oct 2026) | [MIT][copilotkit-license] | [CONTRIBUTING.md][copilotkit-contrib] | Very active, has open "good first issue" items |
| [Anil-matcha/Open-Generative-AI][oga] | 31,286 (23 Oct 2026) | [MIT][oga-license] | None in the repo | Small fixes merge fast, but review is selective. Used for [#388][pr4] |

**reflex: review notes** (read on 26 Oct 2026, from [#7614][reflex-7614], an outside contributor's merged PR)
- Reviewers asked for the changelog fragment to be classified as `breaking` instead of `bugfix`, because the change altered existing behaviour.
- Reviewers asked for tests of every invalid input (strings, booleans, `None`), not only `-1`, so the checks can't be removed without a test failing.
- Tests: required. "Any feature or significant change added should be accompanied with unit tests."
- Changelog: required. Every PR that changes a published package adds a news fragment under `news/` (test-only or CI-only PRs use the `skip-changelog` label).
- Commit message or sign-off: CONTRIBUTING has no DCO and no commit-message rule.

**Issues worked on:** [reflex#3189][reflex-3189], [reflex#7250][reflex-7250] and [Open-Generative-AI#379][oga-379]. The results are under Open-source contributions.

[reflex]: https://github.com/reflex-dev/reflex
[reflex-license]: https://github.com/reflex-dev/reflex/blob/main/LICENSE
[reflex-contrib]: https://github.com/reflex-dev/reflex/blob/main/CONTRIBUTING.md
[reflex-7614]: https://github.com/reflex-dev/reflex/pull/7614
[reflex-3189]: https://github.com/reflex-dev/reflex/issues/3189
[reflex-7250]: https://github.com/reflex-dev/reflex/issues/7250
[copilotkit]: https://github.com/CopilotKit/CopilotKit
[copilotkit-license]: https://github.com/CopilotKit/CopilotKit/blob/main/LICENSE
[copilotkit-contrib]: https://github.com/CopilotKit/CopilotKit/blob/main/CONTRIBUTING.md
[oga]: https://github.com/Anil-matcha/Open-Generative-AI
[oga-license]: https://github.com/Anil-matcha/Open-Generative-AI/blob/main/LICENSE
[oga-379]: https://github.com/Anil-matcha/Open-Generative-AI/issues/379

## Open-source contributions

| Student | Repository | License | Stars (checked) | PR | Summary | Merge evidence |
|---|---|---|---|---|---|---|
| Yam Pilosof (yam333) | [reflex-dev/reflex][reflex] | [Apache-2.0][reflex-license] | 28,968 (21 Oct 2026) | [#7626][pr1] | Follow-ups to #7264: typed metaclass default, `BaseStateMeta` docs, a test fix and 2 new tests | [b2e009a][pr1-merge] on `main`, 22 Oct 2026 |
| Yam Pilosof (yam333) | [reflex-dev/reflex][reflex] | [Apache-2.0][reflex-license] | 28,985 (2 Nov 2026) | [#7716][pr2] | Fixed #3189: `rx.callout` now accepts a component or component Var as `icon` instead of raising `TypeError`, and an icon name no longer leaks into the root CSS; added tests and a news fragment | [565b88b][pr2-merge] on `main`, 3 Nov 2026 |
| Yam Pilosof (yam333) | [reflex-dev/reflex][reflex] | [Apache-2.0][reflex-license] | 28,986 (2 Nov 2026) | [#7717][pr3] | Fixed #7250: documented why an `on_click` on a dropdown trigger's child does not run while the menu is modal, and what to use instead (`on_open_change`, `on_select`, `modal=False`) | [b04a9ca][pr3-merge] on `main`, 2 Nov 2026 (22:05 UTC) |
| Yam Pilosof (yam333) | [Anil-matcha/Open-Generative-AI][oga] | [MIT][oga-license] | 32,460 (5 Nov 2026) | [#388][pr4] | Fixed #379: added a "Run with Docker" section to the README explaining that the image needs the git submodules, which caused `docker compose up --build` to fail with an `lstat` error | [2ad1a71][pr4-merge] on `main`, 16 Nov 2026 |

[pr1]: https://github.com/reflex-dev/reflex/pull/7626
[pr1-merge]: https://github.com/reflex-dev/reflex/commit/b2e009a8266f44b1f4fa62008064d9a7229a817b
[pr2]: https://github.com/reflex-dev/reflex/pull/7716
[pr2-merge]: https://github.com/reflex-dev/reflex/commit/565b88ba34c293a74574d1fd58e6938b72bb7123
[pr3]: https://github.com/reflex-dev/reflex/pull/7717
[pr3-merge]: https://github.com/reflex-dev/reflex/commit/b04a9ca9b7d54e4fa50da69f2de7a48b4aed481e
[pr4]: https://github.com/Anil-matcha/Open-Generative-AI/pull/388
[pr4-merge]: https://github.com/Anil-matcha/Open-Generative-AI/commit/2ad1a71fe96df18b9776b404db4db8466fa0666d
