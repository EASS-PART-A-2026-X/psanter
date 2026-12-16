# API

[Back to the README](../README.md)

The backend's requests. With the server running, http://localhost:8000/docs shows and sends them too.

| Request | What it does | Success | Errors |
|---|---|---|---|
| `GET /health` | Check that the server answers | 200 | |
| `POST /auth/register` | Create an account `{"username", "password"}`, sign it in, and give it copies of the demos | 201 | 409, 422 |
| `POST /auth/login` | Sign in | 200 | 401, 422, 429 |
| `POST /auth/logout` | Sign out: the sign-in ends on the server too | 204, no body | |
| `GET /auth/me` | Who is signed in | 200 | 401 |
| `DELETE /auth/me` | Delete the account, its presets and its sign-ins | 204, no body | 401 |
| `GET /presets?offset=0&limit=50` | List a page, oldest first (limit at most 100): your own presets, or the demos for a guest | 200 | 422 |
| `POST /presets` | Create a preset | 201 | 401, 422 |
| `GET /presets/{id}` | Read one | 200 | 404, 422 |
| `PATCH /presets/{id}` | Change only the fields sent (`null` means unchanged) | 200 | 401, 404, 422 |
| `DELETE /presets/{id}` | Delete one | 204, no body | 401, 404, 422 |
| `GET /chord-map?mode=bright&key=C&density=4&spread=2` | The chord for every key from C2 to C7 ([chord map](chord-map.md)); `density` and `spread` are optional | 200 | 422 |
| `POST /presets/suggest` | Ask the AI service for a preset that fits `{"description": "…"}` (1 to 300 characters); nothing is saved | 200 | 401, 422, 502, 503 |

A 401 means "sign in first". A 404 means none of the presets you may see has that id: someone else's preset is a 404 too, so a stranger can't even tell it exists. A 503 means the AI service is stopped, too slow, failing or over its budget, after the backend's retries; a 502 means its answer was still unusable after the agent's own retries, or broke [the contract](ask-ai.md) ([every case](ask-ai.md#when-ask-ai-fails)). A 422 lists the `type`, `loc` and `msg` of each problem. An id is never used again, even after its preset is deleted.

## The Preset record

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
| `instrument` | one of a list | piano, harp, strings, nylon, steel, synth | piano | the Sound: what plays the chords |
| `layer` | one of a list | none, piano, harp, strings, nylon, steel, synth | none | the Layer: a second sound under the first |
| `layer_level` | integer | 10-100, in steps of 10 | 50 | the layer's level, in percent of the sound's |

The server sets the `id` and the owner (the signed-in account; none for the demo presets). An account can create, list, read, edit and delete its own presets. A value outside its limits, or a field that isn't in this table, gets a 422.

## Six requests, predicted and actual

Six requests, sent in this order on 11 Dec 2026 by a new account, on a freshly started server with a new database: the demo presets are 1 to 4, and the account's own copies of them 5 to 8. The stage is the step of FastAPI's pipeline that answered: 1 route match, 2 JSON parse, 3 input validation, 4 my handler, 5 response.

| # | Request | Predicted | Actual | Stage | Why |
|---|---|---|---|---|---|
| 1 | `POST /presets` `{"name": "Rainy night", "mode": "tense", "key": "D"}` | works | 201 | 5 | Valid; the body has `id` 9 and the defaults for the other 12 fields |
| 2 | `PATCH /presets/9` `{"density": 5}` | works | 200 | 5 | Only `density` changes; every other field keeps its value |
| 3 | `DELETE /presets/99` | fails | 404 `{"detail":"Preset not found"}` | 4 | The route matched and my handler ran; preset 99 does not exist |
| 4 | `PATCH /presets/9` `{"density": "z"}` | fails | 422 `int_parsing` at `["body","density"]` | 3 | `density` must be an integer; the handler never ran |
| 5 | `PATCH /presets/999` `{"density": 9}` | fails | 422 `less_than_equal` at `["body","density"]` | 3 | Validation runs before the handler, so the 422 for `density` over 6 wins over the missing id |
| 6 | `GET /presets/99` | fails | 404 `{"detail":"Preset not found"}` | 4 | Same as #3: my handler looked for preset 99 and found nothing |

To send them yourself, start the server, make an account, and run, for example:

```bash
curl -c cookies.txt --json '{"username": "sunday", "password": "sunday-password"}' localhost:8000/auth/register
curl -i -b cookies.txt --json '{"name": "Rainy night", "mode": "tense", "key": "D"}' localhost:8000/presets
curl -i -b cookies.txt -X PATCH --json '{"density": "z"}' localhost:8000/presets/9
```
