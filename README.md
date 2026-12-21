# Psanter

**Ideas for your next track, found by ear, not by theory.** Pick a mood, or describe a feeling and let the AI pick, and every key plays a whole chord that fits, with the good next chords marked. When something sounds nice, record it and save it as MIDI: the blueprint of a track, ready for your music program.

<p align="center">
  <a href="https://psanter.duckdns.org/play/">
    <img src="docs/images/hero.gif" width="880" alt="Playing Psanter in expressive mode. Each key plays a whole chord, and the numbers 1, 2 and 3 mark good next chords. The whole page takes the colours of the mood and fades from one into the next: violet for dreamy, blue for jazzy, red for tense, gold for cinematic.">
  </a>
</p>

<p align="center">
  <b><a href="https://psanter.duckdns.org">▶ Play it now</a></b> · <a href="#run">Run</a> · <a href="#test">Test</a> · <a href="#how-it-works">How it works</a> · <a href="#when-something-fails">Failures</a> · <a href="#evaluation">Evaluation</a> · <a href="#open-source-evidence">Open source</a> · <a href="#all-the-docs">Docs</a>
</p>

**Purpose:** I wanted to make music but don't know music theory, so I never knew which chords would sound good together. Psanter lets me find something that sounds nice by ear, and keep it as the blueprint of a track.

**Operational principle:** after a player picks a mood (or describes one to the AI) and presses one key, a chord that fits plays; after they sign in and save the sound as a preset, it is still in their list tomorrow and plays the same chords.

## Feel, play, keep

<table>
  <tr>
    <td width="33%" align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/feel-dark.gif"><img src="docs/images/feel-light.gif" width="280" alt="The mood menu opens, Jazzy is picked, and the page takes its lettering, its colour and its sound."></picture></td>
    <td width="33%" align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/play-dark.gif"><img src="docs/images/play-light.gif" width="280" alt="Pressing A lights a whole chord on the keyboard. Three keys get the numbers 1, 2 and 3, and pressing a number plays that next chord."></picture></td>
    <td width="33%" align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/keep-dark.gif"><img src="docs/images/keep-light.gif" width="280" alt="Record is clicked, chords are played, Stop is clicked, and Save MIDI saves a .mid file."></picture></td>
  </tr>
  <tr>
    <td valign="top"><b>1. Feel.</b> Pick one of nine moods, or write "rainy night, a bit sad" and let the AI turn it into a sound.</td>
    <td valign="top"><b>2. Play.</b> Press <kbd>A</kbd> for a whole chord. Then follow the numbers: <kbd>1</kbd> <kbd>2</kbd> <kbd>3</kbd> are good next chords. <kbd>B</kbd> plays each one as an arpeggio, up and back down.</td>
    <td valign="top"><b>3. Keep.</b> Record it and save it as MIDI or audio. Sign in to keep the sound itself as a preset.</td>
  </tr>
</table>

The first visit starts a guided tour of these steps. The picture at the top is expressive mode: the brush button turns it on. Everything else is in [What you can do](docs/features.md).

**User stories**

1. As a player, I can pick a mood and shape its sound, so that one key plays a whole chord with that feeling and I can see good chords to play next.
2. As a player, I can describe a feeling in my own words and get a preset for it, so that I can start playing without knowing the theory.
3. As a player, I can save, list, edit and delete presets in my own account, so that the sounds I like are there next time and nobody else changes them.

## How it works

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/architecture-dark.svg">
    <img src="docs/images/architecture-light.svg" width="880" alt="The browser runs the React page and calls the frontend, nginx, which forwards /api to the backend, FastAPI. The backend alone uses the SQLite database and alone calls the AI service, Pydantic AI, which asks a model. Docker Compose runs the three services.">
  </picture>
</p>

Three services, each with its own dependencies, tests and Dockerfile. **Only the backend** touches the database and calls the AI service, and it works out every chord from the mood's scale ([the rules](docs/chord-map.md)). I chose React because the keyboard must sound the moment a key goes down; the price is a second language and a build step. More: [architecture](docs/architecture.md), [accounts](docs/accounts.md), [API](docs/api.md), [security review](docs/security.md).

**The AI service** has one job, turning a feeling into a preset. It never plays notes and never saves:

| `POST /suggest` | |
|---|---|
| Input | `{"description": "rainy night, a bit sad"}`, 1 to 300 characters. Instructions hidden in it are removed before the model reads it |
| Output | `200` with a preset: `name` to `sustain_pedal` below. The backend checks it again, like one typed by hand, and nothing is stored until the player presses **Save** |
| Failure | `422` bad input, `429` budget spent, `502` unusable output, `504` too slow, `500` provider failed ([the full contract](docs/ask-ai.md)) |

**The preset** is the main record. A value outside its limits is refused with a `422`.

| Field | Type and limits | What it sets |
|---|---|---|
| `name` | text, 1-60 characters | what you call it |
| `mode` | dreamy, bright, hopeful, lofi, jazzy, dark, mysterious, tense or cinematic | the feeling, which sets the scale |
| `key` | one of the 12 keys, C to B | the home note |
| `density`, `spread` | integers, 1-6 and 1-3 | notes in a chord; octaves it may reach |
| `velocity`, `tone`, `space` | integers, 1-127, 0-100 and 0-100 | soft to loud; warm to bright; small room to hall |
| `strum_ms`, `attack_ms`, `ring_s` | integers, 0-200 and 0-2000; a number, 0.5-10 | rolled chords; slow swells; how long a held note rings |
| `sustain_pedal` | yes or no | notes ring on after the key is released |
| `instrument`, `layer`, `layer_level` | piano, harp, strings, nylon, steel or synth; the same or none; 10-100 in tens | what plays it, and a second sound under it |

## Setup

You need Git and Docker with Compose v2.24 or newer (Docker Desktop has it). That's all: no key, no account and no `.env`. To change a port or the model, copy [`.env.example`](.env.example), which lists every setting, to `.env`.

## Run

```bash
git clone https://github.com/EASS-PART-A-2026-X/psanter.git
cd psanter
docker compose up --build --wait   # ends with three "Healthy" lines
```

Open **http://localhost:8080**. The backend is at http://localhost:8000 (`/health`, and `/docs` to try the API); the AI service answers only the backend. The database creates itself, with four demo presets.

| Command | Your accounts and presets |
|---|---|
| `docker compose down` | **kept**, in the volume `psanter_backend-data` |
| `docker compose down -v` | **deleted** |
| `docker compose cp backend:/app/data/app.db backup.db` | copied to a backup ([put it back](docs/runbook.md#the-compose-stack)) |

To work on the code, run each service in its own terminal, with [uv](https://docs.astral.sh/uv/) and Node.js 22.12 or newer ([details and settings](docs/development.md)):

| From | Command | Address |
|---|---|---|
| `backend/` | `uv run fastapi dev` | http://localhost:8000 |
| `ai-service/` | `uv run fastapi dev --port 8001` | http://localhost:8001 |
| `frontend/` | `npm ci`, then `npm run dev` | http://localhost:5173 |

The database is the file that `DATABASE_URL` names: `sqlite:///./data/app.db` in `backend/` by default, and the volume above with Compose.

### Real-model run

Optional. By default, Ask AI uses Pydantic AI's `TestModel`: free and offline, but it gives every feeling the same small preset. For a free local model, run `ollama pull qwen2.5:7b`, put these two lines in `.env`, and run `docker compose up -d --wait` ([more](docs/runbook.md#a-real-model)):

```text
AI_MODEL=ollama:qwen2.5:7b
OLLAMA_BASE_URL=http://host.docker.internal:11434/v1
```

Each request may use at most 25 seconds, 5 model calls and about 20,000 tokens. The [live site](https://psanter.duckdns.org) runs Gemini on its free tier ([how it's deployed](docs/deploy.md)), so type nothing private into Ask AI there, and choose a password you use nowhere else.

## Test

No test needs a key, a network or a real model.

| From | Command | Result |
|---|---|---|
| `backend/` | `uv run pytest` | 193 passed |
| `ai-service/` | `uv run pytest` | 64 passed |
| `frontend/` | `npm ci`, `uv run playwright install chromium` (once), then `uv run pytest` | 329 passed, in a real browser (3 to 15 minutes) |
| `frontend/`, with the stack running | `uv run pytest e2e --base-url http://localhost:8080` | 2 passed, from the page to the database |
| the repository root | `scripts/clean-checkout.sh` | everything above on a fresh clone, ending with `Clean checkout OK` |

[CI](.github/workflows/ci.yml) runs the same tests on every push to `main` and every pull request, then the whole stack, then the stack behind HTTPS as on the server. What each test covers: [testing](docs/testing.md).

The backend's tests compare its calls with a saved copy of the AI service's contract. After changing that contract on purpose, save it again from `ai-service/`:

```bash
uv run python -c "import json; from app.main import app; print(json.dumps(app.openapi(), indent=2))" > ../backend/tests/ai_openapi.json
```

## When something fails

Each failure has one status, one sentence for the player, and at most one layer that retries. Presets and playing keep working without the AI.

| What fails | Status | The page says | Who retries |
|---|---|---|---|
| The AI service is down or unreachable | `503` | "The AI service is not available right now. Try again in a minute; everything else still works." | the backend, 3 tries |
| It accepts the request, then says nothing for 30 s | `503` | the same | nobody: the model may still be working |
| It answers "busy" or "too slow" (`503`, `504`) | `503` | the same | the backend, with no new try after 27 s |
| The model provider fails | `503` | the same | the provider's own client |
| The request's budget is spent, or the AI service crashes | `503` | the same | nobody |
| Three requests in a row fail | `503` at once, for 30 s | the same | nobody: the circuit breaker is open |
| The model's answer is unusable | `502` | "The AI answered with something Psanter can't use. Try again, or describe the feeling in other words." | the AI agent, twice |
| The AI service breaks the contract | `502` | the same | nobody |
| The description is empty or too long | `422` | "Describe a feeling first, for example "rainy night, a bit sad"." (the box stops at 300 characters) | nobody |
| The backend is down | `502` from nginx | "The backend is not answering (error 502). Start it (docker compose up), then try again." | nobody: the player presses **Try again** |

### Failure drills

Break it yourself, with the stack running and an account signed in ([all eight drills, with timings](docs/runbook.md#failure-drills)):

| Stop | What you see | Bring it back |
|---|---|---|
| `docker compose stop ai-service` | **Ask AI** gives the first sentence above in about 5 s; everything else works | `docker compose start ai-service` |
| `docker compose stop backend`, then reload | the last sentence above, with **Try again** | `docker compose start backend` |
| `docker compose down`, then `docker compose up --wait` | the same presets, and you are still signed in | nothing to do |

### Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `Cannot connect to the Docker daemon` | Docker Desktop isn't running | start it, and wait until `docker info` answers |
| `port is already allocated` | another program uses 8000 or 8080 | set `BACKEND_PORT` or `FRONTEND_PORT` in `.env` |
| The letter keys don't play | the cursor is in a text box | click an empty part of the page |
| Ask AI fails with a local model | Ollama isn't running, or the address says `localhost` | start it, and use `host.docker.internal` |

[More problems I ran into](docs/runbook.md#troubleshooting).

## Evaluation

Do the suggestions fit the feeling? Ten messy descriptions, two of them with a hidden instruction, are scored by six graders. From `ai-service/`: `uv run python -m evals.run_evals`.

| Date | `AI_MODEL` | Cases | Checks passed | Injection cases | Sound fits (0-1) | Effects fit (0-1) |
|---|---|---|---|---|---|---|
| 27 Nov 2026 | unset (keyword baseline) | 10 | 27/30 | 4/6 | 0.483 | none used |
| 27 Nov 2026 | `ollama:qwen2.5:7b` | 10 × 3 | 83/90 | 12/18 | 0.678 | 0.926 |
| 27 Nov 2026 | `ollama:qwen2.5:7b`, again | 10 × 3 | 82/90 | 12/18 | 0.650 | 0.917 |
| 6 Dec 2026 | unset (baseline), with the guard | 10 | 29/30 | 6/6 | 0.483 | none used |
| 7 Dec 2026 | `google:gemini-3.5-flash-lite`, with the guard | 10 | 30/30 | 6/6 | 0.950 | 0.889 |

The local model obeyed both hidden instructions every time, so a guard now removes them in code before any model reads the text. **Known limit:** the guard goes by wording, so an instruction put in other words can still reach the model. [Method and full results](docs/evaluation.md) · [every known limit](docs/architecture.md#known-limits).

## AI use

- **Tools:** Claude (claude.ai) and Claude Code, with the Impeccable design skill and the humanizer writing skill.
- **Help received:** scoping the product, writing most of the code, tests and documentation, and looking for bugs.
- **Checks I ran:** I read every change, ran each stage's checks myself, and can explain each part.
- **Every stage, with its help and its checks:** [docs/ai-use.md](docs/ai-use.md).

## Release and demo

- **Demo video, narrated in English:** [watch it on YouTube](https://youtu.be/HHHl0su4yFQ) (5:22), recorded from `v1.0.0` with a real local model (`ollama:qwen2.5:7b`).
- **Final version:** [`v1.0.0`](https://github.com/EASS-PART-A-2026-X/psanter/releases/tag/v1.0.0), on commit `0ca3b48`, whose [CI run on `main`](https://github.com/EASS-PART-A-2026-X/psanter/actions/runs/49849820062) is green.
- **Release candidate:** [`v1.0.0-rc.1`](https://github.com/EASS-PART-A-2026-X/psanter/releases/tag/v1.0.0-rc.1) ([how I release and roll back](docs/runbook.md#releases)).

Every course requirement, where it is and how to check it: [course checkpoints](docs/course-checkpoints.md).

## Open-source evidence

Four pull requests of mine, merged into projects with more than 10,000 stars ([how I chose them](docs/open-source.md)):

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
[reflex]: https://github.com/reflex-dev/reflex
[reflex-license]: https://github.com/reflex-dev/reflex/blob/main/LICENSE
[oga]: https://github.com/Anil-matcha/Open-Generative-AI
[oga-license]: https://github.com/Anil-matcha/Open-Generative-AI/blob/main/LICENSE

## All the docs

| To use it | To build it | To check it |
|---|---|---|
| [What you can do](docs/features.md) | [Run each service by hand](docs/development.md) | [Testing](docs/testing.md) |
| [Runbook](docs/runbook.md) | [Architecture](docs/architecture.md) | [Evaluation](docs/evaluation.md) |
| [Deploy](docs/deploy.md) | [Ask AI and its contract](docs/ask-ai.md) | [Security review](docs/security.md) |
| [Accounts](docs/accounts.md) | [API](docs/api.md) and [chord map](docs/chord-map.md) | [Course checkpoints](docs/course-checkpoints.md) |

**Credits:** the piano is the Salamander Grand Piano by Alexander Holm ([CC BY 3.0](https://creativecommons.org/licenses/by/3.0/)). The harp and the strings are from [VSCO 2: Community Edition by Versilian Studios (Sam Gossner)](https://versilian-studios.com/vsco-community/), [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). The guitars are the Meta Nylon Guitar and the Meta Steel Guitar from [Meta Open Sound](https://github.com/facebookincubator/Meta-open-sound), and their fret noise is from [Shinyguitar by Karoryfer Lecolds](https://github.com/sfzinstruments/karoryfer.shinyguitar) and ["Fret Noise" by JohnLaVine333](https://freesound.org/s/251763/), all CC0 1.0.
