# Run each service by hand

[Back to the README](../README.md)

For working on the code. To only use or check Psanter, one command starts everything: [Run](../README.md#run).

You need Git, [uv](https://docs.astral.sh/uv/) and [Node.js](https://nodejs.org/) 22.12 or newer. I test with uv 0.13.1, Node 22.23, npm 10.9, Docker 29.10 and Compose 5.8 on Ubuntu (WSL). uv installs Python 3.14 and the locked packages on the first run. No settings are needed, and the database creates itself.

Each service runs in its own terminal, and the page calls the backend directly. Each one has its own section here.

| Terminal | From | Command | Address |
|---|---|---|---|
| 1 | `backend/` | `uv run fastapi dev` | http://localhost:8000 |
| 2 | `ai-service/` | `uv run fastapi dev --port 8001` | http://localhost:8001 |
| 3 | `frontend/` | `npm ci`, then `npm run dev` | http://localhost:5173 |

Only **Ask AI** needs the AI service. Without it, everything else works, and Ask AI says the AI service is not available.

## Run the backend

```bash
git clone https://github.com/EASS-PART-A-2026-X/psanter.git
cd psanter/backend
uv run fastapi dev
```

The API listens on http://localhost:8000, with interactive docs at http://localhost:8000/docs. In a second terminal:

```bash
curl localhost:8000/health   # {"status":"ok"}
curl -sS localhost:8000/presets   # as a guest: the four demo presets
# Saving needs an account. -c keeps its sign-in cookie in a file; -b sends it back.
curl -sS -c cookies.txt --json '{"username": "sunday", "password": "sunday-password"}' localhost:8000/auth/register
curl -sS -b cookies.txt --json '{"name": "Sunday morning", "mode": "hopeful", "key": "G"}' localhost:8000/presets
```

Accounts and presets are stored in `backend/data/app.db`, which Git ignores. To see them survive a restart, stop the server with Ctrl+C, start it again with `uv run fastapi dev`, and run `curl -sS -b cookies.txt localhost:8000/presets`: still signed in, and "Sunday morning" is still listed. At every start, the backend adds any demo preset the database lacks. Postman keeps and sends the cookie by itself; in `/docs`, sign in with `POST /auth/login`, and the browser does the same. On curl older than 7.82, replace `--json '…'` with `-H 'Content-Type: application/json' -d '…'`.

## Run the backend in Docker

The backend alone in one container, as in EX1; [Compose](../README.md#run) does this for all three services. Stop the local server first, because it holds port 8000. From `backend/`:

```bash
docker build -t psanter-backend .
docker run -d --name psanter-backend -p 127.0.0.1:8000:8000 -v psanter-data:/app/data psanter-backend
curl -sS --retry 10 --retry-all-errors --retry-delay 1 localhost:8000/health   # ends with {"status":"ok"}
docker exec psanter-backend id   # uid=10001(appuser), not root
```

A few `curl:` error lines are normal while the server starts. Accounts and presets are saved in the `psanter-data` volume, so they outlive the container:

```bash
curl -sS -c cookies.txt --json '{"username": "sunday", "password": "sunday-password"}' localhost:8000/auth/register
curl -sS -b cookies.txt --json '{"name": "Sunday morning", "mode": "hopeful", "key": "G"}' localhost:8000/presets
docker rm -f psanter-backend
docker run -d --name psanter-backend -p 127.0.0.1:8000:8000 -v psanter-data:/app/data psanter-backend
curl -sS -b cookies.txt --retry 10 --retry-all-errors --retry-delay 1 localhost:8000/presets   # still has "Sunday morning"
```

To clean up:

```bash
docker rm -f psanter-backend    # removes the container, keeps the presets
docker volume rm psanter-data   # deletes the presets for good: a volume is not a backup
```

## Run the frontend

Keep the backend running, locally or in Docker, and the AI service for Ask AI. In another terminal, from `frontend/`:

```bash
npm ci        # installs the exact packages in package-lock.json
npm run dev   # prints Local: http://localhost:5173/
```

Open http://localhost:5173 for the landing page, and http://localhost:5173/play/ for the app. Use `localhost`, not `127.0.0.1`: the backend only accepts requests from the page's own origin (`FRONTEND_ORIGIN`). The page finds the backend at `VITE_BACKEND_URL`, http://localhost:8000 unless you change it ([Settings](#settings)). What to try there is in [What you can do](features.md).

## Run the AI service

The AI service turns a description of a feeling into a full preset. Only the backend calls it; the page never does. From `ai-service/`:

```bash
uv run fastapi dev --port 8001
```

In a second terminal:

```bash
curl localhost:8001/health   # {"status":"ok"}
curl -s localhost:8001/suggest -H "content-type: application/json" -d '{"description": "rainy night, a bit sad"}'
```

The same request through the backend, which checks the answer and saves nothing. Ask AI needs an account, so send the sign-in cookie from [Run the backend](#run-the-backend):

```bash
curl -s -b cookies.txt localhost:8000/presets/suggest --json '{"description": "rainy night, a bit sad"}'
```

Stop the AI service with Ctrl+C and send it again: `{"detail":"AI service unavailable"}` within about 2 seconds (the backend tries 3 times, 0.5 s and 1 s apart), while `curl localhost:8000/presets` still works.

With no settings, the model is Pydantic AI's `TestModel`: no network, no key and no cost. It answers every description with the smallest preset that passes the checks (`"name":"a"`, density 1, and so on), which shows the services work but chooses nothing. To try a real model, copy `ai-service/.env.example` to `.env`, set `AI_MODEL` (Lecture 6 explains a free local model through Ollama), and start with `uv run --env-file .env fastapi dev --port 8001`. On its first start the service prints an advert for Pydantic Logfire; `PYDANTIC_AI_NO_BANNER=1` hides it.

## Settings

| Setting | Read by | Default | Meaning |
|---|---|---|---|
| `DATABASE_URL` | backend | `sqlite:///./data/app.db` | the SQLite file, relative to `backend/` (`/app` in Docker) |
| `FRONTEND_ORIGIN` | backend | `http://localhost:5173` | the address the page is opened at; only its JavaScript may read the replies (CORS, not a login) |
| `AI_SERVICE_URL` | backend | `http://localhost:8001` | where the backend finds the AI service |
| `SESSION_COOKIE_SECURE` | backend | `false` | `true` behind HTTPS, so the sign-in cookie never travels over plain http; `compose.deploy.yaml` sets it |
| `VITE_BACKEND_URL` | frontend | `http://localhost:8000` | where the browser finds the backend |
| `AI_MODEL` | AI service | `test` | which model answers: `test` is the built-in fake; for example `ollama:<tag>` for a local model, or `google:<model-id>` for Gemini |
| `OLLAMA_BASE_URL`, `GOOGLE_API_KEY`, `OPENAI_API_KEY` | AI service | none | what the model in `AI_MODEL` needs: Ollama's address, or the provider's key |
| `BACKEND_PORT`, `FRONTEND_PORT` | Compose | `8000`, `8080` | the ports on your computer, if those are taken |
| `COMPOSE_FILE` | Compose, on the server | `compose.yaml` | `compose.yaml:compose.deploy.yaml` puts Caddy and HTTPS in front ([Deploy](deploy.md)) |
| `SITE_ADDRESS` | Caddy, on the server | none: required with `compose.deploy.yaml` | the server's public name, for example `<name>.duckdns.org` |
| `BACKEND_URL` | the frontend's nginx, in Compose | `http://backend:8000` | where nginx forwards the page's `/api/…` calls |

With Compose, `compose.yaml` sets the address settings for you (`DATABASE_URL`, `AI_SERVICE_URL`, `BACKEND_URL`, and `VITE_BACKEND_URL=/api` when the page is built), and the root `.env.example` lists the few you might change. For the services run by hand, `backend/.env.example`, `frontend/.env.example` and `ai-service/.env.example` list every setting, and you don't need a `.env` file. To change a backend setting, from `backend/`, copy `.env.example` to `.env`, edit it, and start with `uv run --env-file .env fastapi dev`, or add `--env-file .env` to `docker run`. To change the frontend setting, from `frontend/`, copy `.env.example` to `.env`, edit it, and start `npm run dev` again.

## Repository layout

```text
.github/workflows/ci.yml   the checks GitHub runs on every push and pull request
PRODUCT.md        who Psanter is for and what it must do: the product facts the design follows
DESIGN.md         the design system as it ships: colours, type, shapes and rules
.impeccable/      the design briefs for the app and the landing page, and design.json (DESIGN.md's
                  tokens as data), kept by the Impeccable design tool
scripts/clean-checkout.sh  the grader's path, on a fresh clone of one commit
compose.yaml      the three services, their health checks, ports and the data volume
compose.ai-fails.yaml  drill 8 and CI: an AI service that exits at once
compose.deploy.yaml  on the server only: Caddy and HTTPS in front, the Secure cookie, restarts
deploy/Caddyfile  Caddy's settings: HTTPS for the site's name, HSTS, forwarding to the page
.env.example      the Compose settings you might change (copy to .env)
backend/
  app/            main.py (routes), models.py, db.py, seed.py, chords.py,
                  ai_client.py (the only code that calls the AI service),
                  auth.py (accounts, passwords and sign-ins)
  tests/          backend tests; ai_openapi.json, the AI service's contract snapshot
  Dockerfile, .dockerignore, .env.example, pyproject.toml, uv.lock
frontend/
  index.html      the landing page; play/index.html, the app
  src/            main.tsx (starts the app), api.ts (the only file that uses the network),
                  App.tsx (the one sound on the table), MoodHero.tsx (the mood menu and Ask AI), MoodTitle.tsx, moods.ts,
                  ShapePanel.tsx, KeySteps.tsx (the key by arrow key, its boxes and its tip),
                  Radar.tsx, radarGeometry.ts, fields.ts, Hint.tsx (the "?"
                  notes), Keyboard.tsx, NextChordNotes.tsx (the next chords under their keys),
                  sound.ts, instruments.ts (the recorded sounds: their notes and loading),
                  SoundMenu.tsx and LayerMenu.tsx (the Sound, the Layer and its level),
                  RecordControl.tsx and recorder.ts (Record, and the take's WAV and MIDI files),
                  SavePanel.tsx (the name and the tickets), AccountMenu.tsx,
                  AccountForm.tsx (the account form, also in the landing's window),
                  ThemeSwitch.tsx, theme.ts, ExpressiveSwitch.tsx, Scene.tsx, expressive.ts and
                  expressive.css (expressive mode: its button, its lights and patterns),
                  firstAction.ts (a note that waits for the first click), storage.ts (what
                  this browser remembers), tour.ts, Tour.tsx, TourArt.tsx and
                  tour.css (the guided tour: its steps, its card and light, its pictures),
                  pianoKeys.ts (the keys' layout, names and letter keys, for both keyboards),
                  arrows.ts (hand-drawn arrows, for the tour and the landing page),
                  RetryAlert.tsx (an error with Try again), ErrorBoundary.tsx, Logo.tsx,
                  index.css (the poster look); landing/ (the landing page: Landing.tsx,
                  ShowKeys.tsx and effects.ts (the keyboard that plays by itself, and each
                  mood's effect), ArrowsToStart.tsx (the arrows to Start playing),
                  Examples.tsx, AccountDialog.tsx, PauseButton.tsx, landing.css);
                  fonts/ (Barlow and each mood's lettering, served by the page, with licences)
  public/         piano/, harp/, strings/, nylon/ and steel/: each instrument's recordings
                  (29, 23, 18, 22 and 23), and fret-noise/ (9) for the guitars, with their
                  licence and where they come from; banner.jpg, the picture a chat such as
                  Discord shows under a shared link
  tests/          browser tests that start their own servers
  e2e/            browser tests against the servers you are running
  Dockerfile (builds the page, then serves it with nginx), nginx.conf.template,
  .dockerignore, .env.example, package.json, package-lock.json, pyproject.toml, uv.lock
ai-service/
  app/            main.py (GET /health, POST /suggest, its failure statuses), agent.py (the agent,
                  its tools, its rule, its usage limits), guard.py (what the model reads of
                  a description), schemas.py
  evals/          cases.yaml (10 descriptions and what fits each), run_evals.py (graders, baseline)
  tests/          tests with fake models: no key, no network
  Dockerfile, .dockerignore, .env.example, pyproject.toml, uv.lock
docs/             the pages the README links to: how to use, build and check Psanter, and the
                  full AI-use notes; images/, the README's GIFs and diagram
```
