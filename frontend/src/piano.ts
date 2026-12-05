// The Sound menu's choice, and the Classical piano's recordings: 29 notes of a real
// grand piano (public/piano/README.md says where they come from). This file loads
// them; sound.ts plays them. Until they have loaded, or if they can't, the synth
// plays instead, so a key always makes a sound.
import { getPianoRecording } from "./api.ts";

export const SOUNDS = ["piano", "synth"] as const;
export type Sound = (typeof SOUNDS)[number];

/** How far the recordings have got. */
export type PianoState = "not loaded" | "loading" | "ready" | "failed";

const STORAGE_KEY = "psanter-sound";

// One recording for every third note, C1 (24) to C8 (108): C, D#, F# and A in each
// octave. Any note is at most one semitone from one of them.
const LOWEST_RECORDED = 24;
const HIGHEST_RECORDED = 108;
const NAMES = ["C", "Ds", "Fs", "A"]; // "Ds" is D#, as the files are named

// The recordings ring for up to 24 seconds, but a note is faded out by the end of
// its ring (at most 10 seconds), so only the start is kept: decoded sound takes a
// lot of memory (about 90 MB for these 10 seconds). The kept part ends in a short
// fade, not a click.
const KEEP_S = 10;
const TAIL_S = 0.3;
// Each recording is scaled so its loudest moment is this level: a chord on the
// piano is then about as loud as on the synth (frontend/tests/test_piano.py).
const RECORDING_LEVEL = 3.2;

let chosen: Sound = storedSound();
let state: PianoState = "not loaded";
const recordings = new Map<number, AudioBuffer>();
const listeners = new Set<() => void>();

/** The saved choice, or the piano when there is none or storage is blocked. */
function storedSound(): Sound {
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    return SOUNDS.find((sound) => sound === saved) ?? "piano";
  } catch {
    return "piano"; // a private window or blocked site data
  }
}

export function chosenSound(): Sound {
  return chosen;
}

export function pianoState(): PianoState {
  return state;
}

/** Call `listener` whenever the choice or the loading changes. Returns the way to
 * stop listening, as React's useSyncExternalStore expects. */
export function onSoundChange(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

function changed(): void {
  for (const listener of listeners) listener();
}

export function chooseSound(sound: Sound): void {
  chosen = sound;
  try {
    localStorage.setItem(STORAGE_KEY, sound);
  } catch {
    // Storage is blocked: the choice still holds until the page is reloaded.
  }
  changed();
  if (sound === "piano") void loadPiano();
}

/** Whether a key press now plays the recordings. */
export function playsPiano(): boolean {
  return chosen === "piano" && state === "ready";
}

/** The recorded note nearest to `note`, and its recording. */
export function recordingFor(note: number): {
  note: number;
  buffer: AudioBuffer;
} {
  const nearest = Math.min(
    HIGHEST_RECORDED,
    Math.max(
      LOWEST_RECORDED,
      LOWEST_RECORDED + 3 * Math.round((note - LOWEST_RECORDED) / 3),
    ),
  );
  return { note: nearest, buffer: recordings.get(nearest)! };
}

/** "C4" for 60, "Ds4" for 63. */
function fileName(note: number): string {
  return `${NAMES[(note % 12) / 3]}${Math.floor(note / 12) - 1}.mp3`;
}

/** Load every recording once. Decoding needs an audio context, but the page's own
 * may only start after a click, so a silent offline one decodes them: they are then
 * ready before the first key is pressed. */
export async function loadPiano(): Promise<void> {
  if (state === "loading" || state === "ready") return;
  state = "loading";
  changed();
  try {
    const decoder = new OfflineAudioContext(2, 1, 44100);
    const notes: number[] = [];
    for (let note = LOWEST_RECORDED; note <= HIGHEST_RECORDED; note += 3) {
      notes.push(note);
    }
    const buffers = await Promise.all(
      notes.map(async (note) => {
        const bytes = await getPianoRecording(fileName(note));
        return trimmed(decoder, await decoder.decodeAudioData(bytes));
      }),
    );
    notes.forEach((note, index) => recordings.set(note, buffers[index]));
    state = "ready";
  } catch {
    state = "failed"; // the synth keeps playing; the Sound menu says why
  }
  changed();
}

/** The first KEEP_S seconds, ending in a fade, at RECORDING_LEVEL at its loudest. */
function trimmed(context: BaseAudioContext, whole: AudioBuffer): AudioBuffer {
  const length = Math.min(whole.length, Math.round(KEEP_S * whole.sampleRate));
  const tail = Math.round(TAIL_S * whole.sampleRate);
  const kept = context.createBuffer(
    whole.numberOfChannels,
    length,
    whole.sampleRate,
  );
  let loudest = 0;
  for (let channel = 0; channel < whole.numberOfChannels; channel++) {
    const samples = whole.getChannelData(channel);
    for (let i = 0; i < length; i++) {
      loudest = Math.max(loudest, Math.abs(samples[i]));
    }
  }
  const scale = loudest > 0 ? RECORDING_LEVEL / loudest : 1;
  for (let channel = 0; channel < whole.numberOfChannels; channel++) {
    const from = whole.getChannelData(channel);
    const to = kept.getChannelData(channel);
    for (let i = 0; i < length; i++) {
      const fading = Math.min(1, (length - i) / tail);
      to[i] = from[i] * scale * fading;
    }
  }
  return kept;
}
