# Course checkpoints

[Back to the README](../README.md)

Where each requirement of the course is, and how to check it.

| Requirement | Where it is | How to check it |
|---|---|---|
| EX1: CRUD API with Pydantic validation | `backend/app/main.py`, `models.py` | [API](api.md) |
| EX1: data that survives a restart | `backend/app/db.py`: SQLite in `backend/data/` or a Docker volume | [Run the backend](development.md#run-the-backend), `backend/tests/test_restart.py` |
| EX1: tests | `backend/tests/` | [Test the backend](testing.md#test-the-backend) |
| EX1: backend Dockerfile | `backend/Dockerfile` | [Run the backend in Docker](development.md#run-the-backend-in-docker) |
| EX2: browser UI for the core flows | `frontend/src/` | [Run the frontend](development.md#run-the-frontend) |
| EX2: connected to EX1 through its API only | `frontend/src/api.ts`; CORS in the backend | `frontend/tests/test_boundary.py` |
| EX2: error states | `api.ts`, `App.tsx`, `ErrorBoundary.tsx` | [How it works](architecture.md), `frontend/tests/test_states.py` |
| EX2: an automated UI flow | `frontend/e2e/test_e2e.py`, plus `frontend/tests/` | [Test the frontend](testing.md#test-the-frontend) |
| EX1 and EX2: reproducible instructions | the README | follow [Run](../README.md#run) and [Test](../README.md#test) from a fresh clone |
| EX3: an independent AI service with Pydantic AI | `ai-service/` | [Run the AI service](development.md#run-the-ai-service), [Test the AI service](testing.md#test-the-ai-service) |
| EX3: the backend calls it over HTTP, with time limits, typed errors and a contract check | `backend/app/ai_client.py`, the `POST /presets/suggest` route | [The contract](ask-ai.md), `backend/tests/test_suggest.py`, `test_contract.py` |
| EX3: Ask AI in the browser, with its loading and error states | `frontend/src/MoodHero.tsx`, `api.ts` | `frontend/tests/test_ask_ai.py`, the end-to-end test |
| EX3: CI: each service's tests and the whole stack, on every push and pull request | `.github/workflows/ci.yml` | [Test](../README.md#test); `gh run list --commit <sha>` |
| EX3: a runbook: setup, run, test, failure drills, a real-model run, troubleshooting | the README and [docs/runbook.md](runbook.md): [Run](../README.md#run), [Real-model run](../README.md#real-model-run), [Test](../README.md#test), [When Ask AI fails](ask-ai.md#when-ask-ai-fails), [Failure drills](runbook.md#failure-drills), [Troubleshooting](runbook.md#troubleshooting), [Security review](security.md), [Releases](runbook.md#releases) | follow it from a fresh clone |
| EX3: a fresh clone starts with no real keys | `.env.example`; `.env` is never committed | `scripts/clean-checkout.sh` prints `Clean checkout OK: <sha>` |
| EX3: all three services with `docker compose up --build` | `compose.yaml`, a `Dockerfile` in each service | [The Compose stack](runbook.md#the-compose-stack) |
| EX3: data that starts itself and survives `down` | `backend/app/seed.py` (the demo presets: at every start, each one the database lacks is added and each is brought back to the code's values), `backend/app/db.py`; the `backend-data` volume | [The Compose stack](runbook.md#the-compose-stack) (`down` against `down -v`), `backend/tests/test_restart.py` |
| EX3: failure tests: each way the AI call fails has a status, a sentence and at most one retrying layer | `backend/app/ai_client.py`, `ai-service/app/main.py` | [When Ask AI fails](ask-ai.md#when-ask-ai-fails), [Failure drills](runbook.md#failure-drills), `backend/tests/test_suggest.py`, `ai-service/tests/test_suggest.py` |
| Beyond the minimum: accounts, so each player's presets are their own | `backend/app/auth.py`, `backend/app/main.py`, `frontend/src/AccountMenu.tsx` | [Accounts](accounts.md), `backend/tests/test_accounts.py`, `frontend/tests/test_accounts.py` |
| Beyond the minimum: a time limit for the whole Ask AI request, a circuit breaker and random waits (Lecture 9's stretch goals) | `backend/app/ai_client.py` | [When Ask AI fails](ask-ai.md#when-ask-ai-fails), drills 2 and 7 in [Failure drills](runbook.md#failure-drills), `backend/tests/test_suggest.py` |
| Beyond the minimum: record what you play and save it as a WAV file or a MIDI file, with nothing stored on the server | `frontend/src/RecordControl.tsx`, `frontend/src/recorder.ts` (the WAV and MIDI files, written by hand) | [Run the frontend](development.md#run-the-frontend), `frontend/tests/test_record.py` |
| Beyond the minimum: four sounds (recordings of a piano, a harp and strings, and the synth) and a layer: a second sound under the first, with its own level, both saved with each preset | `frontend/src/instruments.ts`, `sound.ts`, `SoundMenu.tsx`, `LayerMenu.tsx`; the recordings in `frontend/public/`; the three fields in `backend/app/models.py` and their upgrade in `db.py` | [Run the frontend](development.md#run-the-frontend), `frontend/tests/test_piano.py`, `test_instruments.py`, `test_editor.py`; `backend/tests/test_presets.py`, `test_restart.py` |
| Beyond the minimum: an arpeggio, from a switch under the keys or the B key: the strum goes up the chord and back down, as far apart as Strum sets | `frontend/src/sound.ts` (`arpeggioOf`, `playChord`), `frontend/src/Keyboard.tsx` | **Arpeggio** under the keys in the app; `frontend/tests/test_arpeggio.py`, and `test_an_arpeggio_is_in_the_timing` in `frontend/tests/test_record.py` |
| Beyond the minimum: the backend and the page start even when the AI service doesn't | `compose.yaml` (`required: false` on the backend's wait for the AI service), `compose.ai-fails.yaml` | drill 8 in [Failure drills](runbook.md#failure-drills); the CI step "Without the AI service, the page and the presets still work" |
| EX3: a small AI evaluation dataset with results | `ai-service/evals/` | [Evaluation](evaluation.md), `ai-service/tests/test_evals.py` |
| Beyond the minimum: a guard against prompt injection, enforced in code and measured | `ai-service/app/guard.py`, `ai-service/app/main.py` | [Security review](security.md), [Evaluation](evaluation.md) (the 6 Dec row), `ai-service/tests/test_guard.py` |
| Beyond the minimum: a landing page whose keyboard plays the chosen mood's chords by itself, each mood with its own effect, and points a visitor who tries its keys to **Start playing**, with the account in a window and the app at `/play/` | `frontend/index.html`, `frontend/src/landing/`; `absolute_redirect off` in `frontend/nginx.conf.template` | open http://localhost:8080; `frontend/tests/test_landing.py` |
| Beyond the minimum: expressive mode, a scene of its own for each mood, each fading into the next | `frontend/src/Scene.tsx`, `expressive.css`, `expressive.ts`, `ExpressiveSwitch.tsx` | the brush beside the colour theme in the app; `frontend/tests/test_expressive.py` |
| Beyond the minimum: a guided tour for new players, learned by doing on the real page | `frontend/src/tour.ts`, `Tour.tsx`, `TourArt.tsx`, `tour.css` | **Tour** at the top of the app; `frontend/tests/test_tour.py` |
| Beyond the minimum: Psanter live over HTTPS, with Ask AI on Gemini's free tier, at no cost (Lecture 10: HTTPS before private records go public) | https://psanter.duckdns.org; `compose.deploy.yaml`, `deploy/Caddyfile` | open the address; [Deploy](deploy.md); the CI job `deploy (behind Caddy, over HTTPS)`; [Evaluation](evaluation.md) (the 7 Dec row) |
| EX3: a recorded demo, narrated in English | the README's [Release and demo](../README.md#release-and-demo) | coming, recorded from `v1.0.0` |
| EX3: a release tag on a commit with green CI | [`v1.0.0`](https://github.com/EASS-PART-A-2026-X/psanter/releases/tag/v1.0.0), on `9a55698`: the version I demo | [Releases](runbook.md#releases); `gh release list`; the [CI run](https://github.com/EASS-PART-A-2026-X/psanter/actions/runs/49333105723) for that commit |
| EX3: three pull requests merged into projects with more than 10,000 stars | four merged, with the merge commits | [Open-source evidence](../README.md#open-source-evidence) |

Terminal output from these checks is in the descriptions of [PR #9](https://github.com/EASS-PART-A-2026-X/psanter/pull/9) and [PR #10](https://github.com/EASS-PART-A-2026-X/psanter/pull/10) for EX1, and [PR #25](https://github.com/EASS-PART-A-2026-X/psanter/pull/25), [PR #26](https://github.com/EASS-PART-A-2026-X/psanter/pull/26), [PR #29](https://github.com/EASS-PART-A-2026-X/psanter/pull/29), [PR #30](https://github.com/EASS-PART-A-2026-X/psanter/pull/30) and [PR #31](https://github.com/EASS-PART-A-2026-X/psanter/pull/31) for EX2. EX3 (the AI service, Docker Compose, CI, an evaluation and a demo) is due on 11 January 2027.
