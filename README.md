# Psanter

Press one key and hear a whole chord that fits the mood you picked, with good chords to play next.

![The Psanter page: a chord lit up on the keyboard, with three suggested next keys, and a preset open beside its radar chart](docs/images/psanter.png)

**Purpose:** Turning a feeling ("a rainy night, a bit sad") into the right notes takes music theory that many players don't have, so they get stuck on the same few chords. Psanter plays a full chord in the chosen mood from a single key and keeps the sounds you like as presets.

**Operational principle:** after a player picks a mood (or describes one and clicks **Ask AI**) and presses one key, a chord that fits plays; after they save the sound as a preset, it is still in their list tomorrow and plays the same chords when they load it.

EX1 (the backend) and EX2 (the frontend) are complete. EX3 has begun: the AI service runs and is tested on its own, and the backend starts calling it in the next step.

[Run](#run) · [Test](#test) · [How it works](#how-it-works) · [API](#api) · [Course checkpoints](#course-checkpoints) · [AI use](#ai-use) · [Open-source contributions](#open-source-contributions)

## Where the design is going

<!-- Design preview from the mockup. Remove this section once the page itself has this look. -->

![The design mockup cycling through the nine moods: each one changes the lettering of the mood's name, the colours, and the radar's dashed default shape](docs/images/design-preview.gif)

This is my design mockup, not the current page: the look I am building toward. Each mood gets its own lettering and colours, and the radar shows the mood's starting shape as a dashed outline. The working page today is the screenshot at the top.

## Run

You need Git, [uv](https://docs.astral.sh/uv/) and [Node.js](https://nodejs.org/) 22.12 or newer, plus Docker if you want the backend image. I test with uv 0.13.1, Node 22.23, npm 10.9 and Docker 29.9 on Ubuntu (WSL). uv installs Python 3.14 and the locked packages on the first run. No settings are needed, and the database creates itself.

### Run the backend

```bash
git clone https://github.com/EASS-PART-A-2026-X/psanter.git
cd psanter/backend
uv run fastapi dev
```

The API listens on http://localhost:8000, with interactive docs at http://localhost:8000/docs. In a second terminal:

```bash
curl localhost:8000/health   # {"status":"ok"}
curl -sS --json '{"name": "Sunday morning", "mode": "hopeful", "key": "G"}' localhost:8000/presets
```

Presets are stored in `backend/data/app.db`, which Git ignores. To see one survive a restart, stop the server with Ctrl+C, start it again with `uv run fastapi dev`, and run `curl -sS localhost:8000/presets`: "Sunday morning" is still listed. When the table is empty at startup, three demo presets are added. On curl older than 7.82, replace `--json '…'` with `-H 'Content-Type: application/json' -d '…'`.

### Run the backend in Docker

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

Keep the backend running, locally or in Docker. In another terminal, from `frontend/`:

```bash
npm ci        # installs the exact packages in package-lock.json
npm run dev   # prints Local: http://localhost:5173/
```

Open http://localhost:5173. Use `localhost`, not `127.0.0.1`: the backend only accepts requests from the page's own origin (`FRONTEND_ORIGIN`). The page finds the backend at `VITE_BACKEND_URL`, http://localhost:8000 unless you change it ([Settings](#settings)). It lists the three demo presets. Things to try:

- Press A S D F G H J K L ; (white keys) or W E T Y U O P (black keys), or click a key on the screen. The pressed key turns blue, the other notes of the chord orange, and three suggested next keys get numbered green rings. Z and X move the letter keys an octave down or up.
- Click low on a key for a hard press and high on it for a soft one. Letter keys always play at the preset's velocity.
- To play a digital piano (Chrome or Edge), plug it in and click **Connect a MIDI piano**. Harder presses play louder and slightly brighter, and its sustain pedal works.
- Click a preset to open it. Change its numbers or drag the points of its radar chart; you can also select a point and use the arrow keys. The dashed orange outline shows the saved values. **Play on the keyboard** puts a form on the keyboard, so you hear each change before you save.
- Add, save and delete presets. The page says "Added …", "Saved …" or "Deleted …" once the backend has confirmed the change.

If the letter keys stop playing, the cursor is in a form field; click the page title. If you stop the backend and reload, the page says it can't reach the backend and how to start it.

### Run the AI service

The AI service turns a description of a feeling into a full preset. The backend does not call it yet; that is the next step, so for now it runs on its own. From `ai-service/`:

```bash
uv run fastapi dev --port 8001
```

In a second terminal:

```bash
curl localhost:8001/health   # {"status":"ok"}
curl -s localhost:8001/suggest -H "content-type: application/json" -d '{"description": "rainy night, a bit sad"}'
```

With no settings, the model is Pydantic AI's `TestModel`: no network, no key and no cost. It answers with the smallest preset that passes the checks (`"name":"a"`, density 1, and so on), which shows the service works but chooses nothing. To try a real model, copy `ai-service/.env.example` to `.env`, set `AI_MODEL` (Lecture 6 explains a free local model through Ollama), and start with `uv run --env-file .env fastapi dev --port 8001`. On its first start the service prints an advert for Pydantic Logfire; `PYDANTIC_AI_NO_BANNER=1` hides it.

### Settings

| Setting | Read by | Default | Meaning |
|---|---|---|---|
| `DATABASE_URL` | backend | `sqlite:///./data/app.db` | the SQLite file, relative to `backend/` (`/app` in Docker) |
| `FRONTEND_ORIGIN` | backend | `http://localhost:5173` | the address the page is opened at; only its JavaScript may read the replies (CORS, not a login) |
| `VITE_BACKEND_URL` | frontend | `http://localhost:8000` | where the browser finds the backend |
| `AI_MODEL` | AI service | `test` | which model answers: `test` is the built-in fake; for example `ollama:<tag>` for a local model |

`backend/.env.example`, `frontend/.env.example` and `ai-service/.env.example` list every setting, and you don't need a `.env` file. To change a backend setting, from `backend/`, copy `.env.example` to `.env`, edit it, and start with `uv run --env-file .env fastapi dev`, or add `--env-file .env` to `docker run`. To change the frontend setting, from `frontend/`, copy `.env.example` to `.env`, edit it, and start `npm run dev` again.

## Test

### Test the backend

From `backend/`:

```bash
uv run pytest                  # 70 passed
uv run ruff check .            # All checks passed!
uv run ruff format --check .   # 15 files already formatted
```

The tests need no running server and no network, and they never touch `backend/data/`. They cover the CRUD rules and their limits, `PATCH`, persistence across a restart, inputs such as `NaN` and broken Unicode, a busy server, CORS, and every chord the chord map can return.

### Test the AI service

From `ai-service/`:

```bash
uv run pytest                  # 9 passed
uv run ruff check .            # All checks passed!
uv run ruff format --check .   # 6 files already formatted
```

The tests need no key and no network. `tests/conftest.py` sets `ALLOW_MODEL_REQUESTS = False`, so a real model call fails the test instead of costing money, and each test swaps in a fake model: `TestModel`, or a `FunctionModel` that plays a script. They cover the 422s, both of the agent's tools, and the rule the model must follow that no single field can express: a strummed chord's last note must start before its first note has died away, so `strum_ms × (density − 1)` must be at most `ring_s × 1000`. One test has the model break that rule once and then correct itself; in another it never does, and the service gives up after its retries.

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

If Google Chrome is installed, you can skip the download and add `--browser-channel chrome` to both `uv run pytest` commands. On Linux or WSL, if the browser reports missing system libraries, run `uv run playwright install-deps chromium` once (it asks for your password).

`uv run pytest` needs no running servers. A real Chromium opens the real page against the real backend, which the tests start themselves on ports 5183 and 8010 (plus 5184 and 8011), with a new database for every test. Those ports must be free; your own servers on 5173 and 8000, and your presets, are left alone.

The test files cover the preset screens, the four states, out-of-range numbers, the radar, which chord each key plays, press strength and MIDI, the output level, attempts to break the keyboard, wrong backend addresses, and the rule that only `api.ts` talks to the network. What each file checks, and what the checks observed, is in [docs/testing.md](docs/testing.md).

#### End-to-end test

Start the backend and the frontend first ([Run](#run)). Then, from `frontend/`:

```bash
uv run pytest e2e --base-url http://localhost:5173   # 1 passed
```

It adds a preset with a random name, checks it is listed, reloads and checks it is still there, then deletes it through the page. It uses your real database and leaves it as it was. If the app isn't ready, it stops with one sentence, using the page's own message when there is one.

<details>
<summary>Checks by hand, with the sentences the page showed</summary>

These were done in a browser with both servers running before the automated tests existed; the tests now repeat them.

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

</details>

## How it works

```mermaid
flowchart LR
    page["Browser page<br/>React + Vite, :5173"] -->|HTTP + JSON| api["Backend<br/>FastAPI, :8000"]
    api --> db[("SQLite<br/>backend/data/app.db")]
    api -.->|next step| ai["AI service<br/>FastAPI + Pydantic AI, :8001"]
```

Only the backend reads and writes the database, and only the backend will call the AI service. The page plays the sound itself with Web Audio and reads a MIDI piano with Web MIDI. All of its HTTP calls go through one module, `frontend/src/api.ts`.

The backend works out the chords. `GET /chord-map` takes the four preset fields that decide the notes (`mode`, `key`, `density`, `spread`) and returns a chord and three suggested next chords for each of the 61 keys from C2 to C7. The page fetches a new map only when one of those four values changes and looks notes up locally after that, so a key press sounds at once. The rules and an example are in [docs/chord-map.md](docs/chord-map.md).

I chose React over Streamlit because the keyboard has to react to every key press and play sound in the browser with no delay, while Streamlit reruns a Python script on the server for each interaction. The cost is a second language, a build step, and a CORS setting on the backend, since the browser calls the API directly.

Every screen has a loading, an empty, an error and a content state, and every failure is a sentence with a next step:

| State | What the page shows |
|---|---|
| Loading | "Loading presets…", or "Saving…" and "Deleting…" on the buttons |
| Empty | "No presets yet. Add your first one below." |
| Error | for example "Can't reach the backend at http://localhost:8000. Start it (uv run fastapi dev in backend/) and reload this page." |
| Content | the presets, the keyboard and the add form; "Added …" appears only after the backend confirms |

The page never repeats a request by itself. When the reply to a save is lost, the preset may already be stored, so the page says it "may or may not have been saved" and asks you to reload before trying again. Every case and its exact sentence are in [docs/testing.md](docs/testing.md#what-the-page-shows-in-each-state).

<details>
<summary>Known limits</summary>

- There is no login, so the Docker command publishes the API only on your own computer (`127.0.0.1`).
- The sound is a simple synth built into the page, not piano samples.
- A MIDI piano needs Chrome or Edge, and its keys below C2 or above C7 play nothing.
- With more than about 100 presets, dragging a radar point of the preset on the keyboard is less smooth.
- Black keys are always named C#, Eb, F#, Ab and Bb, so in C# minor the page shows Eb where a score would write D#.
- Pydantic's default lax mode accepts obvious conversions: `"density": "4"` becomes 4 and `"sustain_pedal": "yes"` becomes true.

</details>

<details>
<summary>Product sketch: user stories, the Preset record, and the AI service</summary>

1. As a player, I can pick a mood and shape the sound by dragging points on a radar chart, so that pressing one key plays a whole chord with that feeling, and I can see good chords to play next.
2. As a player, I can describe a feeling in my own words and get a preset that sets the mood and all the sound settings for me, so that I can start playing without knowing the theory.
3. As a player, I can save, list, edit and delete presets, so that the sounds I like are there next time.

**Preset**, the main record. The backend owns all data in SQLite.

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

**The AI service.** One job: turn a description of a feeling into a preset. It runs on its own for now ([Run the AI service](#run-the-ai-service)).

**Input:** a description (text, 1-300 chars), for example "rainy night, a bit sad, like Debussy".

**Structured output:** one preset with the same fields and limits as above, including a suggested `name`.

The backend will check the output before it uses it:
- Every field passes the same validation as a preset the user makes by hand, so the model can't return a mode that doesn't exist or a number out of range.
- The model only chooses settings. It doesn't play notes, build chords or touch the database.
- A suggestion is not saved until the user clicks **Save**.
- The description is treated as data, and any instructions inside it are ignored.

Its tests use Pydantic AI's `TestModel` and `FunctionModel`, so they need no API key and no network ([Test the AI service](#test-the-ai-service)). Real runs will be able to use a free local model through Ollama. The evaluation set will hold descriptions with expected results. For example, "angry storm" should give `tense` or `dark` with a velocity of 90 or more.

The first version leaves out recording and MIDI file download, piano samples (it uses a simple synth built into the page), and chord progressions written by the AI.

</details>

<details>
<summary>Repository layout</summary>

```text
backend/
  app/            main.py (routes), models.py, db.py, seed.py, chords.py
  tests/          backend tests
  Dockerfile, .dockerignore, .env.example, pyproject.toml, uv.lock
frontend/
  src/            api.ts (the only file that calls the backend), App.tsx, PresetForm.tsx,
                  Radar.tsx, fields.ts, Keyboard.tsx, sound.ts, ErrorBoundary.tsx, index.css
  tests/          browser tests that start their own servers
  e2e/            one browser test against the servers you are running
  .env.example, package.json, package-lock.json, pyproject.toml, uv.lock
ai-service/
  app/            main.py (GET /health, POST /suggest), agent.py (the agent, its tools, its rule), schemas.py
  tests/          tests with fake models: no key, no network
  .env.example, pyproject.toml, uv.lock
docs/             detailed test results, the chord map, the full AI-use notes
```

</details>

## API

| Request | What it does | Success | Errors |
|---|---|---|---|
| `GET /health` | Check that the server answers | 200 | |
| `GET /presets?offset=0&limit=50` | List a page, oldest first (limit at most 100) | 200 | 422 |
| `POST /presets` | Create a preset | 201 | 422 |
| `GET /presets/{id}` | Read one | 200 | 404, 422 |
| `PATCH /presets/{id}` | Change only the fields sent (`null` means unchanged) | 200 | 404, 422 |
| `DELETE /presets/{id}` | Delete one | 204, no body | 404, 422 |
| `GET /chord-map?mode=bright&key=C&density=4&spread=2` | The chord for every key from C2 to C7 ([chord map](docs/chord-map.md)); `density` and `spread` are optional | 200 | 422 |

A 404 means no preset has that id. A 422 lists the `type`, `loc` and `msg` of each problem. An id is never used again, even after its preset is deleted.

<details>
<summary>Six requests with predicted and actual results</summary>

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

</details>

## Course checkpoints

| Requirement | Where it is | How to check it |
|---|---|---|
| EX1: CRUD API with Pydantic validation | `backend/app/main.py`, `models.py` | [API](#api) |
| EX1: data that survives a restart | `backend/app/db.py`: SQLite in `backend/data/` or a Docker volume | [Run the backend](#run-the-backend), `backend/tests/test_restart.py` |
| EX1: tests | `backend/tests/` | [Test the backend](#test-the-backend) |
| EX1: backend Dockerfile | `backend/Dockerfile` | [Run the backend in Docker](#run-the-backend-in-docker) |
| EX2: browser UI for the core flows | `frontend/src/` | [Run the frontend](#run-the-frontend) |
| EX2: connected to EX1 through its API only | `frontend/src/api.ts`; CORS in the backend | `frontend/tests/test_boundary.py` |
| EX2: error states | `api.ts`, `App.tsx`, `ErrorBoundary.tsx` | [How it works](#how-it-works), `frontend/tests/test_states.py` |
| EX2: an automated UI flow | `frontend/e2e/test_e2e.py`, plus `frontend/tests/` | [Test the frontend](#test-the-frontend) |
| EX1 and EX2: reproducible instructions | this README | follow [Run](#run) and [Test](#test) from a fresh clone |
| EX3, begun: an independent AI service with Pydantic AI | `ai-service/` | [Run the AI service](#run-the-ai-service), [Test the AI service](#test-the-ai-service) |

Terminal output from these checks is in the descriptions of [PR #9](https://github.com/EASS-PART-A-2026-X/psanter/pull/9) and [PR #10](https://github.com/EASS-PART-A-2026-X/psanter/pull/10) for EX1, and [PR #25](https://github.com/EASS-PART-A-2026-X/psanter/pull/25), [PR #26](https://github.com/EASS-PART-A-2026-X/psanter/pull/26), [PR #29](https://github.com/EASS-PART-A-2026-X/psanter/pull/29), [PR #30](https://github.com/EASS-PART-A-2026-X/psanter/pull/30) and [PR #31](https://github.com/EASS-PART-A-2026-X/psanter/pull/31) for EX2. EX3 (the AI service, Docker Compose, CI, an evaluation and a demo) is due on 11 January 2027.

## AI use

Tools: Claude (claude.ai) and Claude Code. They helped me scope the product, write most of the code, tests and documentation, and look for bugs. I read every change, ran the checks below myself, and can explain each part. The full note for each stage is in [docs/ai-use.md](docs/ai-use.md).

| Stage | Help received | Checks I ran |
|---|---|---|
| Lecture 1 | scoping the idea, a clickable mockup, the first README | followed Run in a fresh terminal; `/health` returned `{"status":"ok"}` |
| Lecture 2 | the Preset models, CRUD routes and tests | 12 passed; raised a limit and saw a test fail; a 404 and a 422 by hand |
| Lecture 3 | SQLite, the seed, the Dockerfile, restart and edge-input tests | 32 passed; swapped `commit()` for `flush()` and saw the restart tests fail; a preset survived a new container; uid 10001 |
| Lecture 4 | the frontend setup, `api.ts`, CORS, the preset screens | added, edited and deleted presets in the browser; the backend-stopped message |
| EX2 chord map | `chords.py`, `GET /chord-map` and its tests | 70 passed; middle C gives 60, 64, 67; a broken scale failed a test |
| EX2 keyboard | the sound, the keyboard, press strength, MIDI, fixes for harsh chords and out-of-range numbers | played chords; soft and hard presses and the pedal on my own digital piano |
| EX2 states | the failure sentences, reply checks, the error boundary | stopped the backend and read the message; an empty list; "Saving…" |
| EX2 browser tests | the pytest and Playwright suite, the boundary and end-to-end tests, fixes from QA | 110 passed; end-to-end test passed |
| Lecture 5 check | the exact-JSON test, role-based locators, a steadier sound-level test | 112 passed; end-to-end test passed |
| EX2 radar | `Radar.tsx` and its tests, fixes from two QA passes | 131 passed; dragged points, heard the change, saved and reloaded |
| EX2 final check | read the README against the code and followed it from a fresh clone | my own fresh clone: 70 and 131 passed, end-to-end test passed |
| README rewrite | this shorter README, with the details moved to `docs/` | read the new README and the `docs/` pages on GitHub and opened their links |
| Design preview | recorded my design mockup into the GIF under "Where the design is going" | watched the GIF on GitHub |
| EX2 review | checked the tracked files, known vulnerabilities, browser console errors, control names and contrast, and the production build; updated `dnspython` and `opentelemetry-api` to their patched versions | `uv run --with pip-audit pip-audit` in `backend/` found no known vulnerabilities; 70 passed in `backend/` and 131 in `frontend/` |
| EX3 AI service | set up `ai-service/` as in Lecture 6: the schemas, the agent with its two tools and its rule, the two endpoints and the tests; broke seven rules to see a test fail each time | `uv run pytest` in `ai-service/` (9 passed); `curl` to `/health` and `/suggest` on port 8001; deleted the check in `strum_fits_ring` and saw two tests fail |

## Open-source contributions

The course asks each student for three pull requests merged into open-source projects with more than 10,000 stars. Each row is one of mine, with a link to the PR and to the commit that put it on the project's `main` branch.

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

<details>
<summary>How I chose the projects: shortlist, review notes and issues</summary>

Before contributing, the course asks for two or three candidate projects, checked for stars, license and contribution rules, and notes from reading one reviewed pull request.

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

</details>
