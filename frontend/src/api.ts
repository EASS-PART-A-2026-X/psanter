// The only module that talks to the backend. Components call these functions and
// never call fetch or build URLs themselves.

// Vite reads VITE_BACKEND_URL from frontend/.env when the dev server starts or the
// app is built. The address must be reachable from the user's browser.
// A slash at the end is dropped: "http://localhost:8000/" would otherwise ask for
// "//presets", which the backend does not know.
export const BACKEND_URL: string = (
  import.meta.env.VITE_BACKEND_URL || "http://localhost:8000"
).replace(/\/+$/, "");

const TIMEOUT_MS = 10_000; // without a limit, a hung backend leaves the page waiting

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
};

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
  chords: Chord[];
};

/** A failed call. Its message is a sentence that is ready to show to the user. */
export class ApiError extends Error {}

// One sentence for each way a call can fail. Each says what happened and what to do.
// To a browser, http://127.0.0.1:5173 and http://localhost:5173 are two different
// pages, and the backend only lets the localhost one read its replies.
const WRONG_ADDRESS = `Can't read the backend's replies from this address. Open this page at http://localhost:${window.location.port || "5173"} instead.`;
const CANT_REACH =
  window.location.hostname === "127.0.0.1"
    ? WRONG_ADDRESS
    : `Can't reach the backend at ${BACKEND_URL}. Start it (uv run fastapi dev in backend/) and reload this page.`;
const TOO_SLOW =
  "The backend took too long to answer. Reload this page to try again.";
const mayHaveHappened = (what: string) =>
  `No reply from the backend, so the preset may or may not have been ${what}. Check that the backend is running, then reload this page before you try again.`;
const NOT_PSANTER = `The service at ${BACKEND_URL} did not answer like the Psanter backend. Check VITE_BACKEND_URL in frontend/.env.`;

/** One item of the `detail` list in the backend's 422 reply. */
type ValidationProblem = { loc: (string | number)[]; msg: string };

/** Turn a 4xx or 5xx reply into words a user can act on, never raw JSON. */
async function describeError(
  response: Response,
  path: string,
): Promise<string> {
  if (response.status === 404) {
    // Only an address with a preset's id can mean a preset is gone. A 404 on the
    // list itself means the address points somewhere else.
    return /^\/presets\/\d+$/.test(path)
      ? "That preset no longer exists. Reload this page to see the current list."
      : NOT_PSANTER;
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
    return `The backend failed (error ${response.status}). Check the backend's terminal for the cause, then reload this page.`;
  }
  return `The backend refused the request (error ${response.status}).`;
}

async function request(
  method: "GET" | "POST" | "PATCH" | "DELETE",
  path: string,
  body?: PresetInput,
): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(`${BACKEND_URL}${path}`, {
      method,
      headers: body ? { "Content-Type": "application/json" } : undefined,
      body: body ? JSON.stringify(body) : undefined,
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
  } catch (problem) {
    // No reply arrived. For a write the browser does not say whether the request
    // got there first, so the honest answer is "may have been saved": the frontend
    // never sends it again by itself, because that could save it twice.
    if (method !== "GET") {
      throw new ApiError(
        mayHaveHappened(method === "DELETE" ? "deleted" : "saved"),
      );
    }
    // For a read, a timeout means the backend is running but did not answer in
    // time. Anything else means it is stopped, at another address, or it did not
    // allow this page's origin (CORS). Reading again is always safe.
    const timedOut =
      problem instanceof DOMException && problem.name === "TimeoutError";
    throw new ApiError(timedOut ? TOO_SLOW : CANT_REACH);
  }
  if (!response.ok) throw new ApiError(await describeError(response, path));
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
  return readJson<ChordMap>(
    response,
    (body) =>
      isObject(body) &&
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
