# Runbook

[Back to the README](../README.md)

More detail than the README's [Run](../README.md#run), [Real-model run](../README.md#real-model-run), [Failure drills](../README.md#failure-drills) and [Troubleshooting](../README.md#troubleshooting).

## The Compose stack

| Service | On your computer | Inside Compose's network |
|---|---|---|
| `frontend` | http://localhost:8080: the landing page, and the app at `/play/`; it forwards `/api/…` to the backend | `frontend:8080` |
| `backend` | http://localhost:8000 and `/docs`, for `curl` and your own checks | `backend:8000` |
| `ai-service` | not published: only the backend can call it | `ai-service:8001` |

Both published ports listen on `127.0.0.1` only, so other computers on your network can't reach them. To look around:

```bash
docker compose ps                 # each service with "(healthy)"
curl localhost:8080/health        # {"status":"ok"}  the page's own server
curl localhost:8000/health        # {"status":"ok"}  the backend
curl -sS localhost:8001/health    # curl: (7) Failed to connect: the AI service is not published
docker compose logs -f backend    # the backend's log; Ctrl+C stops following, not the app
```

Accounts and presets live in the Docker volume `psanter_backend-data`. What each command keeps:

| Command | What it does | Your accounts and presets |
|---|---|---|
| `docker compose stop` | stops the containers | kept |
| `docker compose down` | removes the containers and their network | **kept** |
| `docker compose down -v` | also deletes the volume | **deleted**: no accounts, and the four demo presets |

To keep a copy of the accounts and presets, while nobody is saving one:

```bash
docker compose cp backend:/app/data/app.db backup.db
```

To put that copy back, for example after `down -v`, write it as the backend's own user (a plain `docker compose cp` back in would leave a file the backend can't write to):

```bash
docker compose stop backend
docker compose run --rm --no-deps -v "$PWD/backup.db:/backup.db:ro" backend \
  python -c "import shutil; shutil.copyfile('/backup.db', '/app/data/app.db')"
docker compose start backend
```

Stop the [development servers](development.md) before you start Compose: they use the same ports. If port 8000 or 8080 is taken, set `BACKEND_PORT` or `FRONTEND_PORT` in `.env`.

A database made before accounts (by `v1.0.0-rc.1` or earlier) is upgraded the first time the new backend starts: it gets an owner column, and the presets already there become shared demo presets, which guests see and nobody can change. At every start, the backend also adds any demo preset in `backend/app/seed.py` that the database doesn't have yet (as The classic was added to the server's) and brings the demos back to their values there, so a change to a demo reaches a database made before it; an account's own copies stay as they are, and an account gets no new copy. Guests see the demos in their order in `seed.py`, The classic first. A database made before presets saved their sound gets the three columns for it, and its presets play on the Classical piano with no layer. Take a backup first, as above: rolling back to the old code later brings back the old code, not the old data.

## A real model

The short version is in the README: [Real-model run](../README.md#real-model-run). The AI service uses `TestModel` unless you choose a model. To use a real one, copy `.env.example` to `.env` (Git ignores it), set `AI_MODEL` and, for a hosted model, its key, then run `docker compose up -d --wait` again. Only the AI service receives the keys in `.env`.

For a free local model through [Ollama](https://ollama.com/download) running on your computer, pull it once (`ollama pull qwen2.5:7b`). Inside a container `localhost` is the container itself, so Docker reaches your computer as `host.docker.internal`: that is the address in `OLLAMA_BASE_URL`.

Delete `.env` (and run `docker compose up -d --wait`) to go back to `TestModel`. Ollama unloads a model after about 5 idle minutes, and loading it again can take longer than the AI service's 25 seconds; the backend then retries, so the first answer is only slower.

Each run is capped at 25 s, 5 requests, 5 tool calls and 20,000 tokens ([the time budget](ask-ai.md#when-ask-ai-fails)); the scores of `qwen2.5:7b` and of Gemini's `gemini-3.5-flash-lite` against the keyword baseline are in [Evaluation](evaluation.md), with the command that measures a model.

## Failure drills

Each drill breaks one thing on the running Compose stack, says what you should see, and brings it back. Run them from the repository root with the stack up (`docker compose up --build --wait`) and an account signed in at http://localhost:8080/play/. The times were measured on 5 Dec 2026 (drill 8 on 6 Dec) with `TestModel`; why each failure behaves this way is in [When Ask AI fails](ask-ai.md#when-ask-ai-fails).

| # | What to stop | Command | What the user sees | Bring it back |
|---|---|---|---|---|
| 1 | The AI service | `docker compose stop ai-service` | **Ask AI**: "The AI service is not available right now. Try again in a minute; everything else still works." after about 5 s. The presets still load, play and save. | `docker compose start ai-service`; the next **Ask AI** works. If it comes while the service is still starting, the backend's retry covers it (1.6 s). After 3 failed **Ask AI**, wait 30 s first ([drill 7](#failure-drills)). |
| 2 | The AI service, frozen: it takes the request and never answers | `docker compose pause ai-service` | "Asking the AI… 3 s. This can take up to a minute." with **Stop waiting**; then the sentence from drill 1 at 30.3 s, after one try: a try that got no answer is not repeated | `docker compose unpause ai-service` |
| 3 | The backend | `docker compose stop backend` | Reload the page: "The backend is not answering (error 502). Start it (docker compose up), then try again.", with **Try again** in Play and **Reload list** in Save. nginx takes about 4 s to answer the 502. | `docker compose start backend`, then **Try again**: the presets and the keys are back. nginx looks the backend up again every 10 s, so a backend recreated with a new address is found too. |
| 4 | The containers, keeping the data | `docker compose down`, then `docker compose up --wait` | The same accounts and presets, and you are still signed in | |
| 5 | The data | `docker compose down -v`, then `docker compose up --wait` | Every account and sign-in is gone (`401`); a guest sees the four demo presets | Put a backup back ([The Compose stack](#the-compose-stack)) |
| 6 | A real model that can't be reached | A `.env` with `AI_MODEL=ollama:qwen2.5:7b` and `OLLAMA_BASE_URL=http://host.docker.internal:9/v1` (a port where nothing answers, as when Ollama is not running), then `docker compose up -d --wait` | The sentence from drill 1 after 1.8 s. The model's own client tries 3 times; the AI service logs `model provider unreachable` and answers `500`, which the backend does not retry. | Start Ollama and use its real address, or delete `.env` and run `docker compose up -d --wait` to go back to `TestModel` |
| 7 | The AI service, for 3 requests in a row | `docker compose stop ai-service`, then **Ask AI** 3 times | The 4th **Ask AI** answers at once (0.008 s) with the sentence from drill 1: the backend calls nothing for 30 s, and its log says `3 failed requests in a row; no calls for 30 s` | `docker compose start ai-service`; **Ask AI** works again 30 s after the third failure, not sooner |
| 8 | The AI service, from the start | `docker compose down`, then `docker compose -f compose.yaml -f compose.ai-fails.yaml up -d`, which starts an AI service that exits at once, as broken code would | Compose warns `optional dependency "ai-service" failed to start` and starts the backend and the page anyway, in about 7 s. You are still signed in, the presets load, play and save, and **Ask AI** gives the sentence from drill 1 after about 6 s | `docker compose up --wait` starts the real AI service again. After 3 failed **Ask AI**, wait 30 s first ([drill 7](#failure-drills)) |

Drill 5 deletes every account and preset, so take a backup first; if you already have a `.env`, keep a copy before drill 6. The same checks from a terminal, for drill 1:

```bash
curl -c /tmp/psanter-drill.txt --json '{"username": "drill", "password": "drill-password"}' localhost:8080/api/auth/register   # or /api/auth/login, if drill exists
docker compose stop ai-service
curl -w "\n%{http_code} in %{time_total}s\n" -b /tmp/psanter-drill.txt --json '{"description": "rainy night"}' localhost:8080/api/presets/suggest
# {"detail":"AI service unavailable"}
# 503 in about 5 s
curl -s -o /dev/null -w "%{http_code}\n" -b /tmp/psanter-drill.txt localhost:8080/api/presets   # 200: the presets still work
docker compose logs backend | grep -E "Retrying|Ask AI failed"   # each retry, its wait and its cause
docker compose start ai-service
curl -s -o /dev/null -w "%{http_code}\n" -X DELETE -b /tmp/psanter-drill.txt localhost:8080/api/auth/me   # 204: the drill account is gone
```

## Troubleshooting

Problems I actually ran into, and what fixed them.

| Symptom | Cause | Fix |
|---|---|---|
| `Cannot connect to the Docker daemon`, or `failed to connect to the docker API` | Docker Desktop is not running | start Docker Desktop, then wait until `docker info` answers |
| `port is already allocated` or `address already in use` on 8000 or 8080 | the development servers, or another stack, hold the port | stop them, or set `BACKEND_PORT` or `FRONTEND_PORT` in `.env` |
| `Failed to spawn: fastapi` | `uv run` was started outside the service's folder | `cd` into `backend/` or `ai-service/` first |
| VS Code: `Import "pydantic_ai" could not be resolved` | VS Code uses another Python than the service's | **Python: Select Interpreter**, then the service's `.venv/bin/python` |
| With a real model, Ask AI says the AI service is not available | Ollama is not running, the model is not pulled, or `OLLAMA_BASE_URL` says `localhost` inside Docker | start Ollama, `ollama pull <tag>`, and use `http://host.docker.internal:11434/v1` |
| The first Ask AI after a pause is slow | Ollama unloaded the idle model and loads it again | ask once to warm it up |
| "Can't read the backend's replies from this address" | the development page was opened at `127.0.0.1:5173` | open http://localhost:5173 |
| The letter keys don't play | the cursor is in a form field | click an empty part of the page |
| `Port 5183 is already in use, and the tests need it` | another program holds a port the browser tests use | `ss -ltnp \| grep :5183`, then stop that program |
| `The lockfile at uv.lock needs to be updated` | `pyproject.toml` changed without `uv lock` | `uv lock` (or add packages with `uv add`), then commit `uv.lock` |
| A Pydantic Logfire advert in the terminal | Pydantic AI's banner | set `PYDANTIC_AI_NO_BANNER=1` |
| An account works in one stack but "Wrong username or password" in another | the Docker stack and the development servers each have their own database | sign up again in that stack, or use the one where the account was made |
| Every CI job fails after 2 or 3 seconds: "The job was not started because recent account payments have failed or your spending limit needs to be increased" | a private repository spends the course organization's free GitHub Actions minutes, and they ran out (14 Dec 2026) | the repository is public since then, and GitHub's runners are free for public repositories; then `gh run rerun <run id> --failed`. Nothing here is mine to pay |
| From WSL, `curl localhost:11434` fails although Ollama runs on Windows | WSL's own network can't see Windows' `localhost` | reach it from a container as `host.docker.internal` (see [Evaluation](evaluation.md)) |

## Releases

Every release tag points at a commit whose CI is green on `main`. Pushing a tag starts no CI run, so the check comes first. From `main`, with everything committed and pushed:

```bash
git switch main && git pull --ff-only
gh run list --workflow ci.yml --commit "$(git rev-parse HEAD)" --json status,conclusion,headSha
git tag -a v1.0.0-rc.1 -m "Release candidate 1: three services, CI, runbook"
git push origin v1.0.0-rc.1
gh release create v1.0.0-rc.1 --verify-tag --prerelease --generate-notes
```

Tag only when every run listed shows `"status": "completed"` and `"conclusion": "success"`, with a `headSha` equal to `git rev-parse HEAD`; an empty list means CI never ran on that commit. A fix after a release candidate makes a new commit, which needs its own green CI before it can be tagged `v1.0.0-rc.2`. The version I demo is `v1.0.0`.

| Tag | What it is |
|---|---|
| `v0.2.0` to `v0.2.4` | EX2: the browser frontend and the backend; `v0.2.4` is the one I submitted |
| `v1.0.0-rc.1` | EX3's first release candidate: three services in Docker Compose, CI, this runbook |
| `v1.0.0` | EX3's final version, the one I demo, on `0ca3b48`. I first tagged `ec93b0f` on 12 Dec 2026, then moved the tag twice, before any video or submission used it: on 14 Dec to `9a55698`, for the arpeggio, and on 16 Dec to `0ca3b48`, for the two guitars. The [demo video](https://youtu.be/HHHl0su4yFQ) was recorded from it on 16 Dec, so it doesn't move again: a later change gets its own version. |

Rolling back means running an older tag. That brings back the code, not the data: the presets volume keeps whatever the newer version wrote. So before trying a new version on presets you care about, take a backup ([The Compose stack](#the-compose-stack)).
