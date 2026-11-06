# Psanter

A browser keyboard for anyone looking for musical ideas: press one key on the computer keyboard (or on a connected digital piano) and it plays a whole chord that fits the feeling you picked, then shows good chords to play next.

EASS Part A project by Yam Pilosof ([yam333](https://github.com/yam333)), HIT, semester A 2026-27.

**Purpose:** Turning a feeling ("a rainy night, a bit sad") into the right notes takes music theory that many players don't have, so they get stuck on the same few chords. Psanter plays a full chord in the chosen mood from a single key and keeps the sounds you like as presets.

**Operational principle:** after a player picks a mood (or describes one and clicks **Ask AI**) and presses one key, a chord that fits plays; after they save the sound as a preset, it is still in their list tomorrow and plays the same chords when they load it.

## What works now

EX1 is the backend, and only the backend exists so far. The rest of this README also describes the whole product; the parts marked as planned come later: the chord map and the frontend in EX2, and the AI service in EX3.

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
| `spread` | integer | 1-3 | 2 | octaves the chord covers |
| `velocity` | integer | 1-127 | 80 | soft to loud |
| `tone` | integer | 0-100 | 50 | warm to bright |
| `space` | integer | 0-100 | 40 | small room to hall |
| `strum_ms` | integer | 0-200 | 0 | chord notes together, or rolled upward |
| `attack_ms` | integer | 0-2000 | 0 | a hammer hit, or a slow swell |
| `ring_s` | number | 0.5-10 | 4 | how long a held note keeps sounding |
| `sustain_pedal` | yes or no | | no | notes keep ringing after the key is released |

The server sets the `id`. The user can create, list, read, edit and delete presets. A value outside its limits, or a field that isn't in this table, gets a 422.

**Chord map** (planned for EX2; backend logic, no AI): each mode will have a scale, an order for adding notes, and starting values for the sound settings. For a preset, the backend will calculate which notes play for each key from C2 to C7, and up to three good next chords for each key with a short reason (for example "resolves home"). The frontend will ask for the map once when the preset changes and then only look notes up, so the sound starts with no delay. The same preset will always give the same map, which the tests will check.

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

Only the backend and its SQLite database exist so far. The frontend and the AI service are planned.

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
  tests/             listed under Test below
  Dockerfile         the backend image
  .dockerignore      what stays out of the image
  .env.example       every setting
  pyproject.toml     dependencies
  uv.lock            the exact package versions
  .python-version    Python 3.14
```

## Run

You need Git, plus uv to run it locally or Docker to run the image. I tested with uv 0.13.1 and Docker 29.9.

Some commands use `curl --json`, which needs curl 7.82 or newer (check with `curl --version`). On an older version, replace `--json '…'` with `-H 'Content-Type: application/json' -d '…'`.

Get the code:

```bash
git clone https://github.com/EASS-PART-A-2026-X/psanter.git
cd psanter
```

No settings are needed before the first command. The database creates itself on the first start.

On that first start the backend adds three demo presets. If the table is empty when the server starts, for example because you deleted every preset, the demo presets come back.

### Locally

You need [uv](https://docs.astral.sh/uv/). It installs Python 3.14 (from `backend/.python-version`) and the exact packages in `backend/uv.lock` the first time you run a command.

Start the backend from the repository root (if you're already in `backend/`, skip the `cd` line):

```bash
cd backend
uv run fastapi dev
```

The server listens on http://localhost:8000. In a second terminal, check that it answers:

```bash
curl http://localhost:8000/health
```

Expected output: `{"status":"ok"}`. The interactive API docs are at http://localhost:8000/docs: open a request, click **Try it out**, then **Execute**.

Presets are saved in `backend/data/app.db`, which Git ignores. To see that they last, create one in the second terminal:

```bash
curl -sS --json '{"name": "Sunday morning", "mode": "hopeful", "key": "G"}' localhost:8000/presets
```

Then stop the server with Ctrl+C in the first terminal, start it again with `uv run fastapi dev`, and list the presets in the second terminal:

```bash
curl -sS localhost:8000/presets
```

The list still has "Sunday morning". Stop the server with Ctrl+C when you're done. To start over with a new database, delete `backend/data/` while the server is stopped.

### In Docker

You need Docker running. Stop the local server first, because it holds port 8000. From the repository root (if you're already in `backend/`, skip the `cd` line):

```bash
cd backend
docker build -t psanter-backend .
docker run -d --name psanter-backend -p 127.0.0.1:8000:8000 -v psanter-data:/app/data psanter-backend
curl -sS --retry 10 --retry-all-errors --retry-delay 1 localhost:8000/health
```

The last line must be `{"status":"ok"}`. A few `curl:` error lines before it are normal while the server starts. The server runs as an ordinary user, not root: `docker exec psanter-backend id` shows `uid=10001(appuser)`.

Presets are saved in the named volume `psanter-data`, so they outlive the container. To see that, create a preset, replace the container and list the presets:

```bash
curl -sS --json '{"name": "Sunday morning", "mode": "hopeful", "key": "G"}' localhost:8000/presets
docker rm -f psanter-backend
docker run -d --name psanter-backend -p 127.0.0.1:8000:8000 -v psanter-data:/app/data psanter-backend
curl -sS --retry 10 --retry-all-errors --retry-delay 1 localhost:8000/presets
```

The list still has "Sunday morning".

To finish, `docker rm -f psanter-backend` removes the container and keeps the presets. `docker volume rm psanter-data` deletes them for good, so a volume is not a backup.

### Settings

| Setting | Default | Meaning |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./data/app.db` | Where the SQLite file lives, relative to `backend/` (`/app` in Docker) |

The default works, so you don't need a `.env` file. `backend/.env.example` lists every setting. To use another path, from `backend/`, copy `.env.example` to `.env`, edit it, and start with `uv run --env-file .env fastapi dev`, or add `--env-file .env` to `docker run`.

## Test

From the repository root (if you're already in `backend/`, skip the `cd` line):

```bash
cd backend
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

Expected: `32 passed`, `All checks passed!` and every file already formatted. The tests need no running server and no network, and they never touch `backend/data/`:

- `tests/test_presets.py`: the CRUD rules. Each test gets a fresh, empty database in memory. The comment at the top of the file lists the input partitions each test covers.
- `tests/test_patch_rules.py`: the same limits, sent through `PATCH`.
- `tests/test_restart.py`: starts the app twice on one temporary file, to prove that new, edited and deleted presets stay that way, that the demo presets are valid, aren't added twice and come back to an empty table, and that a deleted id is never used again.
- `tests/test_edge_inputs.py`: inputs that would otherwise crash the server with a 500: `NaN`, `Infinity`, broken Unicode, and numbers too big for SQLite.
- `tests/test_busy_server.py`: more connections than the default limit, and a preset deleted while another request is changing it.

## API

The interactive docs are at http://localhost:8000/docs while the server is running.

| Request | What it does | Success | Errors |
|---|---|---|---|
| `GET /health` | Check that the server answers | 200 | |
| `GET /presets?offset=0&limit=50` | List a page, oldest first (limit at most 100) | 200 | 422 |
| `POST /presets` | Create a preset | 201 | 422 |
| `GET /presets/{id}` | Read one | 200 | 404, 422 |
| `PATCH /presets/{id}` | Change only the fields sent (`null` means unchanged) | 200 | 404, 422 |
| `DELETE /presets/{id}` | Delete one | 204, no body | 404, 422 |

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
