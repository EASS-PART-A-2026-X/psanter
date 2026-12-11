# Accounts

[Back to the README](../README.md)

Who may see and change what, and how signing in works.

Playing needs no account; saving and Ask AI do. The rule for who sees what fits in one line (`owner_id` in `backend/app/main.py`):

| Who | Sees | Can change | Ask AI |
|---|---|---|---|
| A guest (not signed in) | the four demo presets, which have no owner | nothing: every write is `401` | no: `401` |
| An account | exactly its own presets; it starts with its own copies of the demos | its own presets | yes |

Someone else's preset, or a demo preset to an account, is a `404`, not a `403`: a `403` would tell a stranger that the id exists. **401** means "who are you?" (sign in); the backend never needs **403**, because no one ever reaches a preset they may see but not change.

**Signing in** (authentication, `backend/app/auth.py`):

- An account is a username and a password: no email or other personal data. The password is stored only as an **argon2id** hash (pwdlib, the library FastAPI's documentation uses), which is deliberately slow and memory-hungry, so guessing from a stolen database is expensive.
- Signing in gives the browser a long random token in a **cookie**, and the backend keeps only the token's SHA-256 with its expiry (30 days). The cookie is `HttpOnly` (no script in the page can read it), `SameSite=Lax` (requests started by other sites don't carry it), and `Secure` when `SESSION_COOKIE_SECURE=true`, behind HTTPS.
- **Sign out** deletes the sign-in on the server, so a copied token stops working at once. **Delete account** removes the account, its presets and its sign-ins.
- A wrong username and a wrong password get the same `401 Wrong username or password`, after the same work: an unknown username still checks a dummy hash, so the timing doesn't tell which accounts exist. (Signing up does say "That username is taken", which a sign-up form can't avoid.)
- **At most 5 sign-ins per username in 15 minutes** (`backend/app/auth.py:35`). The 6th is refused with `429` and a `Retry-After` header, even with the right password, and without checking a password at all; the page reads the header and says "Too many sign-ins for this username. Try again in 15 minutes." A right password wipes the count, and each attempt stops counting 15 minutes after it was made. That allows 480 guesses a day per username, instead of as many as the server can check. An unknown username is counted the same way, so a `429` doesn't tell which accounts exist either. An attempt counts before its password is checked, so sign-ins sent at the same moment can't get past the limit together.

**Why a cookie and not a JWT.** The course doesn't ask for accounts or for JWT ("optional exploration only"). Psanter's only client is its own page in a browser, where an `HttpOnly` cookie is the safest place for a sign-in: a token kept by the page's JavaScript could be stolen by injected script, and the evaluation shows the AI's text can carry instructions. A session can also be ended on the server, while a JWT stays valid until it expires, and the cookie needs no signing secret in the settings. Postman, curl (`-c`, `-b`) and `/docs` all keep and send cookies.

In development the page (5173) and the API (8000) are two origins, so the page asks the browser to send the cookie (`credentials: "include"`, `frontend/src/api.ts`), and the backend allows that for the frontend's origin only (`allow_credentials` with `FRONTEND_ORIGIN`). In Docker, nginx serves both on one origin.
