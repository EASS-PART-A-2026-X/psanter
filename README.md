# Psanter

A browser keyboard for anyone looking for musical ideas: press one key on the computer keyboard (or on a connected digital piano) and it plays a whole chord that fits the feeling you picked, then shows good chords to play next.

EASS Part A project by Yam Pilosof ([yam333](https://github.com/yam333)), HIT, semester A 2026-27.

**Purpose:** Turning a feeling ("a rainy night, a bit sad") into the right notes takes music theory that many players don't have, so they get stuck on the same few chords. Psanter plays a full chord in the chosen mood from a single key and keeps the sounds you like as presets.

**Operational principle:** after a player picks a mood (or describes one and clicks **Ask AI**) and presses one key, a chord that fits plays; after they save the sound as a preset, it is still in their list tomorrow and plays the same chords when they load it.

## What works now

EX1, the backend, is finished. EX2, the frontend, is in progress: the page lists the presets and lets you add, edit and delete them ([Run the frontend](#run-the-frontend)), and the backend works out the chords ([Chord map](#chord-map)). The rest of this README also describes the whole product; the parts marked as planned come later: the keyboard in EX2, and the AI service in EX3.

| EX1 item | Where it is | How to check it |
|---|---|---|
| CRUD API with Pydantic validation | `backend/app/main.py`, `backend/app/models.py` | [API](#api), [API requests and results](#api-requests-and-results) |
| Data that survives a restart | `backend/app/db.py`: SQLite, in `backend/data/` or a Docker volume | [Run](#run), `backend/tests/test_restart.py` |
| Tests | `backend/tests/` | [Test](#test) |
| Backend Dockerfile | `backend/Dockerfile` | [In Docker](#in-docker) |
| Setup, run and test instructions | this README | Follow them from a fresh clone |

Terminal output from these checks is in the descriptions of [PR #9](https://github.com/EASS-PART-A-2026-X/psanter/pull/9) and [PR #10](https://github.com/EASS-PART-A-2026-X/psanter/pull/10).

**Known limits:**

- There is no login yet, so the Docker command below publishes the API only on your own computer (`127.0.0.1`).
- If the table is empty when the server starts, for example because you deleted every preset, the three demo presets come back.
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

The frontend's keyboard (planned) will ask for the map once when a preset's four values change and then only look notes up, so the sound starts with no delay.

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

The first version will leave out recording and MIDI file download, piano samples (it will use a simple built-in synth sound), and chord progressions written by the AI.

## Data flow

```
browser
  -> frontend    (React + Vite; nginx in Docker)       :5173
  -> backend     (FastAPI)                             :8000  -> SQLite (only the backend)
  -> ai-service  (FastAPI + Pydantic AI)               :8001  (called only by the backend)
```

The backend and its SQLite database exist, and the frontend has the preset screens. The keyboard and the AI service are planned.

Why React and not Streamlit: the keyboard has to react to each key press and play sound in the browser with no delay, and Streamlit reruns a Python script on the server for every interaction. The cost is a second language, a build step, and a CORS setting on the backend, because the browser calls the API itself.

The frontend will be a React app built with Vite: the mood menu, the keyboard, the sound controls and the presets. It will play the sound in the browser (Web Audio) and listen to a connected digital piano (Web MIDI) or to the computer keys. All of its HTTP calls will go to the backend through one `api` module, including the call that fetches the chord map. In Docker, nginx will serve the built app and forward `/api` to the backend, so the browser only talks to the frontend. The frontend will never touch the database or call the AI service itself.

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
    main.tsx         starts React
    index.css        page styles
  public/favicon.svg the browser tab icon
  index.html         the page Vite serves
  vite.config.ts     dev server: port 5173 only
  .env.example       every setting
  package.json       dependencies and the npm scripts
  package-lock.json  the exact package versions
  tsconfig*.json     TypeScript settings
  .oxlintrc.json     lint rules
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

From `frontend/`, after `npm ci`:

```bash
npm run lint           # oxlint: prints no problems
npm run format:check   # All matched files use Prettier code style!
npm run build          # checks the types, then builds into dist/
```

The frontend's automated tests are planned. Until then, these are the manual checks, each done in a browser with both servers running. The sentences are what the page showed:

| Check | What the page shows | Backend log |
|---|---|---|
| Add "Sunday morning" (hopeful, G) | "Added Sunday morning." and the preset in the list; still there after a reload | `POST /presets` 201 |
| Open it, set Density to 6, **Save changes** | "Saved Sunday morning."; still 6 after a reload | `PATCH /presets/4` 200 |
| Open it, **Delete** | "Deleted Sunday morning."; gone from `curl -sS localhost:8000/presets` too | `DELETE /presets/4` 204 |
| Add with a name of only spaces | "Give the preset a name before saving." | no new line: nothing was sent |
| Add with an empty name, or Density 9 | The browser marks the field and sends nothing | no new line |
| Send Density 9 anyway (remove the input's `max` in the browser's dev tools) | "Please fix: density: Input should be less than or equal to 6", and the form keeps what was typed | `POST /presets` 422 |
| Add a preset named `<b>b</b>[prize](http://e.co)` | The name exactly as typed: no bold text and no link | `POST /presets` 201 |
| Delete a preset with curl, then **Save changes** on it in the page | "That preset no longer exists. Reload this page to see the current list." | `PATCH` 404 |
| Stop the backend, then **Save changes** | "No reply from the backend, so the change may or may not have been saved. Check that the backend is running, then reload this page before you try again." | none |

Where a rule is checked: the browser checks the inputs' `required`, `min` and `max`; `PresetForm.tsx` checks for an empty name before any request; the backend checks everything and is the only one that counts, because curl skips the first two.

`grep -rn "fetch(" frontend/src` prints one line, in `api.ts`: no other file calls the backend.

Two more cases were checked with a browser script, because a hand is too slow for the first and the second needs many presets: three clicks on **Add preset** in the same instant store one preset, and with more than 100 presets the list still shows every one, including a new one.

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

## Open-source shortlist

| Repository | Stars (date checked) | License | CONTRIBUTING | Why it fits me |
|---|---|---|---|---|
| [reflex-dev/reflex][reflex] | 28,977 (23 Oct 2026) | [Apache-2.0][reflex-license] | [CONTRIBUTING.md][reflex-contrib] | Python, clear AI policy, merges small tested fixes from outsiders |
| [CopilotKit/CopilotKit][copilotkit] | 38,187 (23 Oct 2026) | [MIT][copilotkit-license] | [CONTRIBUTING.md][copilotkit-contrib] | Very active, has open "good first issue" items |
| [Anil-matcha/Open-Generative-AI][oga] | 31,286 (23 Oct 2026) | [MIT][oga-license] | None in the repo | Backup: small fixes merge fast, but review is selective |

**reflex: review notes** (read on 26 Oct 2026, from [#7614][reflex-7614], an outside contributor's merged PR)
- Reviewers asked for the changelog fragment to be classified as `breaking` instead of `bugfix`, because the change altered existing behaviour.
- Reviewers asked for tests of every invalid input (strings, booleans, `None`), not only `-1`, so the checks can't be removed without a test failing.
- Tests: required. "Any feature or significant change added should be accompanied with unit tests."
- Changelog: required. Every PR that changes a published package adds a news fragment under `news/` (test-only or CI-only PRs use the `skip-changelog` label).
- Commit message or sign-off: CONTRIBUTING has no DCO and no commit-message rule.

**Issues worked on:** [reflex#3189][reflex-3189] and [reflex#7250][reflex-7250]. The results are under Open-source contributions.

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

## Open-source contributions

| Student | Repository | License | Stars (checked) | PR | Summary | Merge evidence |
|---|---|---|---|---|---|---|
| Yam Pilosof (yam333) | [reflex-dev/reflex][reflex] | [Apache-2.0][reflex-license] | 28,968 (21 Oct 2026) | [#7626][pr1] | Follow-ups to #7264: typed metaclass default, `BaseStateMeta` docs, a test fix and 2 new tests | [b2e009a][pr1-merge] on `main`, 22 Oct 2026 |
| Yam Pilosof (yam333) | [reflex-dev/reflex][reflex] | [Apache-2.0][reflex-license] | 28,985 (2 Nov 2026) | [#7716][pr2] | Fixed #3189: `rx.callout` now accepts a component or component Var as `icon` instead of raising `TypeError`, and an icon name no longer leaks into the root CSS; added tests and a news fragment | [565b88b][pr2-merge] on `main`, 3 Nov 2026 |
| Yam Pilosof (yam333) | [reflex-dev/reflex][reflex] | [Apache-2.0][reflex-license] | 28,986 (2 Nov 2026) | [#7717][pr3] | Fixed #7250: documented why an `on_click` on a dropdown trigger's child does not run while the menu is modal, and what to use instead (`on_open_change`, `on_select`, `modal=False`) | [b04a9ca][pr3-merge] on `main`, 2 Nov 2026 (22:05 UTC) |

[pr1]: https://github.com/reflex-dev/reflex/pull/7626
[pr1-merge]: https://github.com/reflex-dev/reflex/commit/b2e009a8266f44b1f4fa62008064d9a7229a817b
[pr2]: https://github.com/reflex-dev/reflex/pull/7716
[pr2-merge]: https://github.com/reflex-dev/reflex/commit/565b88ba34c293a74574d1fd58e6938b72bb7123
[pr3]: https://github.com/reflex-dev/reflex/pull/7717
[pr3-merge]: https://github.com/reflex-dev/reflex/commit/b04a9ca9b7d54e4fa50da69f2de7a48b4aed481e
