// The only module that talks to the network: to the backend, and to the page's own
// server for the instruments' recordings. Components call these functions and never
// call fetch or build URLs themselves.
import type { Layer, Sound } from "./instruments.ts";

// Vite reads VITE_BACKEND_URL from frontend/.env when the dev server starts or the
// app is built. The address must be reachable from the user's browser.
// A slash at the end is dropped: "http://localhost:8000/" would otherwise ask for
// "//presets", which the backend does not know.
export const BACKEND_URL: string = (
  import.meta.env.VITE_BACKEND_URL || "http://localhost:8000"
).replace(/\/+$/, "");

/** True when the page's own server forwards the calls, as in Docker, where the page
 * is built with VITE_BACKEND_URL=/api. The browser then sees one origin: no CORS. */
const BEHIND_PROXY = (() => {
  try {
    const backend = new URL(BACKEND_URL, window.location.href);
    return backend.origin === window.location.origin;
  } catch {
    return false; // not an address at all: the first call says so
  }
})();

const TIMEOUT_MS = 10_000; // without a limit, a hung backend leaves the page waiting
// Ask AI waits for a model. The backend gives up on the AI service within about a
// minute (no new try starts after 27 s, and a try waits at most 30 s) and says so;
// the page waits longer, so it hears that answer instead of guessing.
const AI_TIMEOUT_MS = 100_000;
/** The one request that waits for the AI. It stores nothing. */
const ASK_AI = "/presets/suggest";

export type Mode =
  | "dreamy"
  | "bright"
  | "hopeful"
  | "lofi"
  | "jazzy"
  | "dark"
  | "mysterious"
  | "tense"
  | "cinematic";

export const MODES: Mode[] = [
  "dreamy",
  "bright",
  "hopeful",
  "lofi",
  "jazzy",
  "dark",
  "mysterious",
  "tense",
  "cinematic",
];

export type Key =
  "C" | "C#" | "D" | "Eb" | "E" | "F" | "F#" | "G" | "Ab" | "A" | "Bb" | "B";

export const KEYS: Key[] = [
  "C",
  "C#",
  "D",
  "Eb",
  "E",
  "F",
  "F#",
  "G",
  "Ab",
  "A",
  "Bb",
  "B",
];

/** The body of POST and PATCH /presets. The names are the backend's field names. */
export type PresetInput = {
  name: string;
  mode: Mode;
  key: Key;
  density: number;
  spread: number;
  velocity: number;
  tone: number;
  space: number;
  strum_ms: number;
  attack_ms: number;
  ring_s: number;
  sustain_pedal: boolean;
  instrument: Sound; // what the Sound menu plays
  layer: Layer; // a second instrument under it, or "none"
  layer_level: number; // the layer's level, 10 to 100 (percent of the instrument's)
};

/** What Ask AI suggests: a preset without an instrument, which stays the player's
 * own choice (POST /presets/suggest). */
export type Suggestion = Omit<
  PresetInput,
  "instrument" | "layer" | "layer_level"
>;

/** A preset as the backend returns it: the same fields plus the id it assigned. */
export type Preset = PresetInput & { id: number };

/** A good chord to play next, from GET /chord-map. */
export type NextChord = {
  press: number; // the key to press for it, as a MIDI number (C4 is 60)
  numeral: string; // its place in the scale, such as "V"
  reason: string; // a few words, such as "resolves home"
};

/** What one key of the keyboard plays. */
export type Chord = {
  pressed: number; // the key, as a MIDI number
  root: number; // the scale note the chord is built on
  numeral: string;
  role: string; // what it does in its scale, in a word, such as "tension"
  notes: number[]; // low to high
  next_chords: NextChord[];
};

/** Every chord for one mode, key, density and spread: one per key, C2 to C7. */
export type ChordMap = {
  mode: Mode;
  key: Key;
  density: number;
  spread: number;
  scale: string; // for example "D Lydian"
  // What each of the 12 notes is called in this scale, from C: in D Lydian, 8 is
  // "G#", not "Ab".
  note_names: string[];
  chords: Chord[];
};

/** A failed call. Its message is a sentence that is ready to show to the user. */
export class ApiError extends Error {}

// One sentence for each way a call can fail. Each says what happened and what to do.
// A player on the live site can only try again; the developer running Psanter on
// this computer is also told how to fix it.
const ON_THIS_COMPUTER = ["localhost", "127.0.0.1", "[::1]"].includes(
  window.location.hostname,
);
const START_IT = BEHIND_PROXY
  ? "Start it (docker compose up)"
  : "Start it (uv run fastapi dev in backend/)";
// To a browser, http://127.0.0.1:5173 and http://localhost:5173 are two different
// pages, and the backend only lets the localhost one read its replies. Behind the
// page's own server there is only one origin, so either address works.
const WRONG_ADDRESS = `Can't read the backend's replies from this address. Open this page at http://localhost:${window.location.port || "5173"} instead.`;
const CANT_REACH = !ON_THIS_COMPUTER
  ? "Can't reach Psanter's server. Check your connection, then try again."
  : window.location.hostname === "127.0.0.1" && !BEHIND_PROXY
    ? WRONG_ADDRESS
    : `Can't reach the backend at ${BACKEND_URL}. ${START_IT}, then try again.`;
const notAnswering = (status: number) =>
  ON_THIS_COMPUTER
    ? `The backend is not answering (error ${status}). ${START_IT}, then try again.`
    : "Psanter's server isn't answering right now. Try again in a minute.";
const TOO_SLOW = ON_THIS_COMPUTER
  ? "The backend took too long to answer. Try again."
  : "Psanter's server took too long to answer. Try again.";
const SERVER = ON_THIS_COMPUTER ? "the backend" : "Psanter's server";
// A write that got no reply may have happened: look before doing it again. After a
// preset's write the page reloads the list by itself, so it shows the truth.
const mayHaveHappened = (what: string, lookFirst: string, thing = "preset") =>
  `No reply from ${SERVER}, so the ${thing} may or may not have been ${what}. ${lookFirst}`;
const LOOK_AT_THE_LIST = "Look for it in the list before you try again.";
// A preset deleted elsewhere, such as in another tab, while it was on the table. The
// page reloads the list by itself, so its ticket goes.
const GONE_ON_UPDATE =
  "That preset was deleted, maybe in another tab. Save the sound as a new preset to keep it.";
const GONE_ON_DELETE = "That preset was already deleted, maybe in another tab.";
const WRONG_SIGN_IN = "Wrong username or password.";
/** Retry-After is in seconds; say it in whole minutes, rounded up. */
function tooManySignIns(retryAfter: string | null): string {
  const seconds = Number(retryAfter);
  const when =
    seconds > 0
      ? `in ${Math.ceil(seconds / 60)} minute${seconds > 60 ? "s" : ""}`
      : "later";
  return `Too many sign-ins for this username. Try again ${when}.`;
}
const TAKEN = "That username is taken. Choose another one.";
const SIGNED_OUT =
  "You're not signed in any more. Sign in again, then try once more.";

/** True when a call failed because the sign-in has ended (signed out in another
 * tab, or expired): the page then shows the guest's view again. */
export const isSignedOut = (problem: unknown): boolean =>
  problem instanceof ApiError && problem.message === SIGNED_OUT;
const NOT_PSANTER = ON_THIS_COMPUTER
  ? `The service at ${BACKEND_URL} did not answer like the Psanter backend. Check VITE_BACKEND_URL in frontend/.env.`
  : "Something other than Psanter's server answered. Try again later.";
const AI_UNAVAILABLE =
  "The AI service is not available right now. Try again in a minute; everything else still works.";
const AI_UNUSABLE =
  "The AI answered with something Psanter can't use. Try again, or describe the feeling in other words.";
const AI_NO_REPLY =
  "The backend did not answer in time. Nothing was saved; try again.";

/** One item of the `detail` list in the backend's 422 reply. */
type ValidationProblem = { loc: (string | number)[]; msg: string };

/** Turn a 4xx or 5xx reply into words a user can act on, never raw JSON. */
async function describeError(
  response: Response,
  method: string,
  path: string,
): Promise<string> {
  // The backend always answers in JSON. A 502, 503 or 504 that is not JSON comes from
  // a server in front of it, such as the page's own nginx in Docker, when the backend
  // itself did not answer. It must not be taken for the backend's AI errors below.
  const isJson = response.headers.get("content-type")?.includes("json");
  if ([502, 503, 504].includes(response.status) && !isJson) {
    return notAnswering(response.status);
  }
  // 401 is "who are you?": a wrong sign-in, or a sign-in that has ended.
  if (response.status === 401) {
    return path === "/auth/login" ? WRONG_SIGN_IN : SIGNED_OUT;
  }
  // The backend allows 5 sign-ins per username in 15 minutes.
  if (path === "/auth/login" && response.status === 429) {
    return tooManySignIns(response.headers.get("retry-after"));
  }
  if (path === "/auth/register" && response.status === 409) return TAKEN;
  // The backend's own words for an AI problem. Only Ask AI calls the AI service.
  if (path === ASK_AI && response.status === 503) return AI_UNAVAILABLE;
  if (path === ASK_AI && response.status === 502) return AI_UNUSABLE;
  if (response.status === 404) {
    // Only an address with a preset's id can mean a preset is gone. A 404 on the
    // list itself means the address points somewhere else.
    if (!/^\/presets\/\d+$/.test(path)) return NOT_PSANTER;
    return method === "DELETE" ? GONE_ON_DELETE : GONE_ON_UPDATE;
  }
  if (response.status === 422) {
    const body: { detail?: ValidationProblem[] } = await response
      .json()
      .catch(() => ({}));
    // loc is a path such as ["body", "name"]: its last item is the field to fix.
    const problems = (body.detail ?? []).map(
      (problem) => `${problem.loc.at(-1)}: ${problem.msg}`,
    );
    if (problems.length > 0) return `Please fix: ${problems.join("; ")}`;
  }
  if (response.status >= 500) {
    return ON_THIS_COMPUTER
      ? `The backend failed (error ${response.status}). Check the backend's terminal for the cause, then try again.`
      : `Psanter's server ran into a problem (error ${response.status}). Try again in a minute.`;
  }
  return `${ON_THIS_COMPUTER ? "The backend" : "Psanter's server"} refused the request (error ${response.status}).`;
}

/** `expected` lists error statuses that are an answer, not a failure: they come
 * back as the response instead of being thrown. */
async function request(
  method: "GET" | "POST" | "PATCH" | "DELETE",
  path: string,
  body?: object,
  timeoutMs: number = TIMEOUT_MS,
  expected: number[] = [],
): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(`${BACKEND_URL}${path}`, {
      method,
      headers: body ? { "Content-Type": "application/json" } : undefined,
      body: body ? JSON.stringify(body) : undefined,
      // Send the sign-in cookie along. In development the API is another origin
      // (another port), where the browser only sends it when asked to.
      credentials: "include",
      signal: AbortSignal.timeout(timeoutMs),
    });
  } catch (problem) {
    // No reply arrived. A timeout means the backend is running but did not answer
    // in time. Anything else means it is stopped, at another address, or it did
    // not allow this page's origin (CORS).
    const timedOut =
      problem instanceof DOMException && problem.name === "TimeoutError";
    // Asking the AI stores nothing, so asking again is safe.
    if (path === ASK_AI) {
      throw new ApiError(timedOut ? AI_NO_REPLY : CANT_REACH);
    }
    // Signing in or out twice does no harm either.
    if (path === "/auth/login" || path === "/auth/logout") {
      throw new ApiError(timedOut ? TOO_SLOW : CANT_REACH);
    }
    // But an account, like a preset, may already exist, or be gone.
    if (path === "/auth/register") {
      throw new ApiError(
        mayHaveHappened(
          "created",
          "Try signing in with it before you sign up again.",
          "account",
        ),
      );
    }
    if (path === "/auth/me" && method === "DELETE") {
      throw new ApiError(
        mayHaveHappened(
          "deleted",
          "Try signing in with it to see, before you try again.",
          "account",
        ),
      );
    }
    // For a write the browser does not say whether the request got there first,
    // so the honest answer is "may have been saved": the frontend never sends it
    // again by itself, because that could save it twice.
    if (method !== "GET") {
      throw new ApiError(
        mayHaveHappened(
          method === "DELETE" ? "deleted" : "saved",
          LOOK_AT_THE_LIST,
        ),
      );
    }
    // Reading again is always safe.
    throw new ApiError(timedOut ? TOO_SLOW : CANT_REACH);
  }
  if (!response.ok && !expected.includes(response.status)) {
    throw new ApiError(await describeError(response, method, path));
  }
  return response;
}

/** The body of a successful reply. One that is not JSON, or not the shape asked
 * for, came from some other server at BACKEND_URL: say so instead of crashing. */
async function readJson<T>(
  response: Response,
  looksRight: (body: unknown) => boolean,
): Promise<T> {
  let body: unknown;
  try {
    body = await response.json();
  } catch {
    throw new ApiError(NOT_PSANTER);
  }
  if (!looksRight(body)) throw new ApiError(NOT_PSANTER);
  return body as T;
}

const isObject = (body: unknown): body is Record<string, unknown> =>
  typeof body === "object" && body !== null && !Array.isArray(body);

/** Enough to draw a preset; the backend's own checks guarantee the rest. */
const isPreset = (body: unknown) =>
  isObject(body) &&
  typeof body.id === "number" &&
  typeof body.name === "string";

const NUMBERS = [
  "density",
  "spread",
  "velocity",
  "tone",
  "space",
  "strum_ms",
  "attack_ms",
  "ring_s",
];

/** Every field of a suggestion, with the right type: it fills the whole sound. */
const isSuggestion = (body: unknown) =>
  isObject(body) &&
  typeof body.name === "string" &&
  MODES.includes(body.mode as Mode) &&
  KEYS.includes(body.key as Key) &&
  NUMBERS.every((field) => typeof body[field] === "number") &&
  typeof body.sustain_pedal === "boolean";

const PAGE_SIZE = 100; // the most the backend returns in one reply

/** Every preset, oldest first. Asks for page after page until one is not full. */
export async function listPresets(): Promise<Preset[]> {
  const presets: Preset[] = [];
  for (;;) {
    const response = await request(
      "GET",
      `/presets?offset=${presets.length}&limit=${PAGE_SIZE}`,
    );
    const page = await readJson<Preset[]>(
      response,
      (body) => Array.isArray(body) && body.every(isPreset),
    );
    presets.push(...page);
    if (page.length < PAGE_SIZE) return presets;
  }
}

export async function createPreset(preset: PresetInput): Promise<Preset> {
  const response = await request("POST", "/presets", preset);
  return readJson<Preset>(response, isPreset);
}

export async function updatePreset(
  id: number,
  changes: PresetInput,
): Promise<Preset> {
  const response = await request("PATCH", `/presets/${id}`, changes);
  return readJson<Preset>(response, isPreset);
}

export async function deletePreset(id: number): Promise<void> {
  await request("DELETE", `/presets/${id}`);
}

/** Who is signed in. The cookie that proves it is out of this page's reach. */
export type Account = { username: string };

const isAccount = (body: unknown) =>
  isObject(body) && typeof body.username === "string";

/** The signed-in account, or null for a guest. */
export async function getAccount(): Promise<Account | null> {
  const response = await request(
    "GET",
    "/auth/me",
    undefined,
    TIMEOUT_MS,
    [401],
  );
  if (response.status === 401) return null;
  return readJson<Account>(response, isAccount);
}

/** A new account, signed in at once, with its own copies of the demo presets. */
export async function signUp(
  username: string,
  password: string,
): Promise<Account> {
  const response = await request("POST", "/auth/register", {
    username,
    password,
  });
  return readJson<Account>(response, isAccount);
}

export async function signIn(
  username: string,
  password: string,
): Promise<Account> {
  const response = await request("POST", "/auth/login", { username, password });
  return readJson<Account>(response, isAccount);
}

export async function signOut(): Promise<void> {
  await request("POST", "/auth/logout");
}

/** The account, its presets and every sign-in. */
export async function deleteAccount(): Promise<void> {
  await request("DELETE", "/auth/me");
}

/** A preset for a feeling described in words: the backend asks the AI service and
 * checks its answer. Nothing is saved; the user decides whether to keep it. */
export async function suggestPreset(description: string): Promise<Suggestion> {
  const response = await request(
    "POST",
    ASK_AI,
    { description },
    AI_TIMEOUT_MS,
  );
  return readJson<Suggestion>(response, isSuggestion);
}

/** The chords for these four preset values. The backend works them out. */
export async function getChordMap(
  mode: Mode,
  key: Key,
  density: number,
  spread: number,
): Promise<ChordMap> {
  // URLSearchParams writes the # of "F#" as %23. A bare # would cut the URL short.
  const query = new URLSearchParams({
    mode,
    key,
    density: String(density),
    spread: String(spread),
  });
  const response = await request("GET", `/chord-map?${query}`);
  // The keyboard looks every key up in this list, C2 to C7: all 61 must be there.
  // It names every note from note_names, so all 12 names must be there too.
  return readJson<ChordMap>(
    response,
    (body) =>
      isObject(body) &&
      Array.isArray(body.note_names) &&
      body.note_names.length === 12 &&
      body.note_names.every((name) => typeof name === "string") &&
      Array.isArray(body.chords) &&
      body.chords.length === 61 &&
      body.chords.every(
        (chord) =>
          isObject(chord) &&
          Array.isArray(chord.notes) &&
          Array.isArray(chord.next_chords),
      ),
  );
}

/** One of an instrument's recordings, such as "piano/C4.mp3", as bytes to decode.
 * They are files served with the page itself (public/piano/, public/harp/ and
 * public/strings/), not by the backend. */
export async function getRecording(file: string): Promise<ArrayBuffer> {
  const reply = await fetch(`${import.meta.env.BASE_URL}${file}`);
  if (!reply.ok) throw new Error(`${file}: ${reply.status}`);
  return reply.arrayBuffer();
}
