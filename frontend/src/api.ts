// The only module that talks to the backend. Components call these functions and
// never call fetch or build URLs themselves.

// Vite reads VITE_BACKEND_URL from frontend/.env when the dev server starts or the
// app is built. The address must be reachable from the user's browser.
export const BACKEND_URL: string =
  import.meta.env.VITE_BACKEND_URL || "http://localhost:8000";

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

const CANT_REACH = `Can't reach the backend at ${BACKEND_URL}. Start it (uv run fastapi dev in backend/) and reload this page.`;
const MAY_HAVE_SAVED =
  "No reply from the backend, so the change may or may not have been saved. Check that the backend is running, then reload this page before you try again.";

/** One item of the `detail` list in the backend's 422 reply. */
type ValidationProblem = { loc: (string | number)[]; msg: string };

/** Turn a 4xx or 5xx reply into words a user can act on, never raw JSON. */
async function describeError(response: Response): Promise<string> {
  if (response.status === 404) {
    return "That preset no longer exists. Reload this page to see the current list.";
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
  return `The backend returned ${response.status}.`;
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
  } catch {
    // No reply arrived: the backend is stopped, too slow, at another address, or it
    // did not allow this page's origin (CORS). The browser does not say whether the
    // request got there, so after a write the honest answer is "may have been saved".
    throw new ApiError(method === "GET" ? CANT_REACH : MAY_HAVE_SAVED);
  }
  if (!response.ok) throw new ApiError(await describeError(response));
  return response;
}

const PAGE_SIZE = 100; // the most the backend returns in one reply

/** Every preset, oldest first. Asks for page after page until one is not full. */
export async function listPresets(): Promise<Preset[]> {
  const presets: Preset[] = [];
  for (;;) {
    const response = await request(
      "GET",
      `/presets?offset=${presets.length}&limit=${PAGE_SIZE}`,
    );
    const page: Preset[] = await response.json();
    presets.push(...page);
    if (page.length < PAGE_SIZE) return presets;
  }
}

export async function createPreset(preset: PresetInput): Promise<Preset> {
  const response = await request("POST", "/presets", preset);
  return response.json();
}

export async function updatePreset(
  id: number,
  changes: PresetInput,
): Promise<Preset> {
  const response = await request("PATCH", `/presets/${id}`, changes);
  return response.json();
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
  return response.json();
}
