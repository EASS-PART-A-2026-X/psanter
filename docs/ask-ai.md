# Ask AI and the AI service contract

[Back to the README](../README.md)

How the backend and the AI service talk, and what happens when they can't.

```mermaid
sequenceDiagram
    participant P as Page
    participant B as Backend
    participant A as AI service
    P->>B: POST /presets/suggest {"description": "rainy night"}
    B->>A: POST /suggest {"description": "rainy night"}
    Note over A: removes any instruction in the<br/>description, then asks the model
    A-->>B: 200, a preset (12 fields)
    Note over B: checks it against the contract,<br/>then as a preset typed by hand
    B-->>P: 200, the preset, not saved
    Note over P: puts its sound on the table, on the<br/>player's own instrument, ready to play and shape
    P->>B: POST /presets, only if the user clicks Save
```

The contract between the backend and the AI service. Each side keeps its own Pydantic model of it (`ai-service/app/schemas.py` and `backend/app/ai_client.py`), because they are deployed separately:

| Part | `POST /suggest` on the AI service |
|---|---|
| Request | `{"description": "..."}`: 1 to 300 characters after trimming spaces, no other fields |
| Success | `200` with the 12 preset fields from `name` to `sustain_pedal`, each within the limits of the [Preset record](api.md#the-preset-record); the instrument and the layer are not part of it |
| Bad request | `422` with FastAPI's `{"detail": [...]}` |
| Run failed | `429` budget spent, `502` output still invalid after the agent's retries, `504` no answer within 25 s, `500` the model provider failed |

The backend never trusts the reply: it checks it against its copy of the contract, then again as a `SuggestedPreset`, the same checks as a preset typed by hand, without the instrument and the layer. A new field in the reply is ignored, so adding one is safe; renaming, removing or retyping one is a breaking change, which `test_contract.py` catches once the snapshot is regenerated.

## When Ask AI fails

Each kind of failure is retried by exactly one layer, or by none, because every retry costs time and often money. Ask AI saves nothing, so the backend may repeat its call to the AI service; the page never repeats a request by itself. The [failure drills](runbook.md#failure-drills) show the main cases on your own stack.

| What failed | How it shows up | The one layer that retries | The backend answers | The page says |
|---|---|---|---|---|
| Not delivered: refused, unknown name, slow to connect | `ConnectError`, `ConnectTimeout` | the backend: 3 tries, free (nothing ran) | `503` | "The AI service is not available right now. Try again in a minute; everything else still works." |
| Sent, no answer in 30 s | `ReadTimeout` | none: no new try starts after 27 s, and the model may still be running this one, so a second would be paid twice | `503` | the same |
| Busy or too slow | `503` from a proxy, or the AI service's `504` after 25 s | the backend: up to 3 tries, none after 27 s, so a `504` gets one more (**paid**) | `503` | the same |
| Budget spent | the AI service's `429` (`UsageLimitExceeded`) | none: a retry would spend a fresh budget | `503` | the same |
| Invalid output | the agent retries twice, then the AI service answers `502` | the agent | `502` | "The AI answered with something Psanter can't use. Try again, or describe the feeling in other words." |
| The model provider failed or is unreachable | `ModelHTTPError` or `ModelAPIError`: the AI service answers `500` | the provider's own SDK | `503` | "The AI service is not available right now. …" |
| A crash in the AI service | `500` | none | `503` | the same |
| 3 Ask AI requests in a row failed in one of the ways above that answer `503` (a budget spent excepted) | the circuit breaker opens | none: for 30 s the backend answers at once and calls nothing; then one request tries, and a success closes it | `503` | the same |
| Broken contract | another `4xx`, or a `200` of the wrong shape | none: it would break again | `502` | "The AI answered with something Psanter can't use. …" |
| A bad description: empty, only spaces, over 300 characters, extra fields | the backend's own `422`; the AI service is never called | none | `422` | "Describe a feeling first, …", or the problem in words |
| The backend itself is down (in Docker) | nginx's own `502` page | none | | "The backend is not answering (error 502). Start it (docker compose up), then try again." |

The backend's retries wait 0.5 s, then 1 s, each plus up to 0.5 s at random (jitter, so requests that failed at the same moment don't all try again at the same moment), and each one is logged (`Retrying … in 0.529 seconds as it raised ConnectError …`). When the circuit opens, the log says `Ask AI: 3 failed requests in a row; no calls for 30 s`. The `detail` text is fixed: the cause goes to the backend's log, never to the user, because it can name internal addresses. The AI service logs the usage of each run (`suggest ok: requests=2 tool_calls=2 tokens=209`) and never the description.

Each layer waits longer than the worst case inside it, so the layer nearest the problem is the one that reports it:

```text
page            waits up to 100 s for Ask AI
  nginx         waits up to 95 s for the backend (in Docker)
    backend     at most 3 tries, none after 27 s, each up to 30 s: about 60 s
      AI service    25 s per run, then 504
        model       5 requests, 5 tool calls and a 20,000-token threshold per run
```

The request limit is sized by design, not from a fake model's counts: list_moods (1) + standard_key (1) + the answer (1) + 2 output retries = 5. Measured in Docker on 5 Dec 2026: with the AI service stopped, `503` after about 5 s (three name lookups of about 1 s, plus the backoff); with an AI service that never answers, `503` after 30.0 s and the page's sentence at 30.3 s (91.6 s before the time limit); a 4th request after 3 failures, `503` in 0.008 s; and Ask AI worked again 30 s after the circuit opened. With nginx's earlier 60 s limit, nginx answered its own `504` at 60 s while the backend was still trying, so it now waits 95 s.
