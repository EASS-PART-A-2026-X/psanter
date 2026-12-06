// The Sound and Layer menus' choices, and the three recorded instruments: a grand
// piano, a harp and a string section (the README in each of public/piano/, public/harp/
// and public/strings/ says where its recordings come from). This file loads them;
// sound.ts plays them. Until a sound's recordings have loaded, or if they can't, the
// synth plays in its place; a layer waits silently.
import { getRecording } from "./api.ts";

export const SOUNDS = ["piano", "harp", "strings", "synth"] as const;
export type Sound = (typeof SOUNDS)[number];
export type Recorded = Exclude<Sound, "synth">;
/** The Layer menu's choice: a second sound under the first, or none. */
export type Layer = Sound | "none";

/** How the menus name each sound, and how a sentence does. */
export const SOUND_NAMES: Record<Sound, string> = {
  piano: "Classical piano",
  harp: "Harp",
  strings: "Strings",
  synth: "Synth",
};
export const SOUND_NOUNS: Record<Recorded, string> = {
  piano: "piano",
  harp: "harp",
  strings: "strings",
};

/** How far an instrument's recordings have got. */
export type LoadState = "not loaded" | "loading" | "ready" | "failed";

type Instrument = {
  notes: readonly number[]; // the recorded notes, as MIDI numbers, lowest first
  keepS: number; // how much of each recording is kept, in seconds
  level: number; // each recording is scaled so its loudest moment is this level
  hold: number; // the part of a note's ring that it holds its level, before fading
  loop: { from: number; to: number } | null; // seconds repeated while a note is held
};

/** C1 (24) to C8 (108), every third note: C, D#, F# and A in each octave. */
const EVERY_THIRD_NOTE = Array.from({ length: 29 }, (_, i) => 24 + 3 * i);

export const INSTRUMENTS: Record<Recorded, Instrument> = {
  // A recording dies away by itself, as the string did, so the piano and the harp
  // hold their level for most of the ring and fade only over the rest. The levels
  // make a chord about as loud as on the synth (frontend/tests/test_instruments.py).
  piano: {
    notes: EVERY_THIRD_NOTE,
    keepS: 10,
    level: 3.2,
    hold: 0.6,
    loop: null,
  },
  harp: {
    notes: [
      28, 31, 35, 38, 41, 45, 48, 52, 55, 59, 62, 65, 69, 72, 76, 79, 83, 86,
      89, 93, 95, 98, 101,
    ],
    keepS: 10,
    level: 2.3,
    hold: 0.6,
    loop: null,
  },
  // A bowed note doesn't die away: the middle of the recording repeats for as long
  // as the note rings, and the note holds its level for nearly all of the ring.
  strings: {
    notes: [
      30, 34, 36, 40, 43, 47, 50, 53, 57, 59, 62, 66, 69, 72, 76, 79, 83, 86,
    ],
    keepS: 4.5,
    level: 4.4,
    hold: 0.85,
    loop: { from: 1, to: 4 },
  },
};

// A note more than this many semitones past an instrument's lowest or highest
// recording is played an octave nearer, as a player would: a recording pitched far
// up or down sounds like a toy, and a harp has no strings out there.
const REACH = 2;
const TAIL_S = 0.3; // a recording that is cut short ends in a fade this long
const BLEND_S = 0.3; // how long a repeated part's end blends into its start
const NOTE_NAMES = [
  "C",
  "Cs",
  "D",
  "Ds",
  "E",
  "F",
  "Fs",
  "G",
  "Gs",
  "A",
  "As",
  "B",
];

const SOUND_KEY = "psanter-sound";
const LAYER_KEY = "psanter-layer";
const LAYER_LEVEL_KEY = "psanter-layer-level";
/** The layer's level beside the sound, in percent: 10 to 100, in steps of 10. */
export const LAYER_LEVEL = { lowest: 10, highest: 100, step: 10, first: 50 };

let sound: Sound =
  stored(SOUND_KEY, (saved) => SOUNDS.find((s) => s === saved)) ?? "piano";
let layer: Layer =
  stored(LAYER_KEY, (saved) =>
    saved === "none" ? "none" : SOUNDS.find((s) => s === saved),
  ) ?? "none";
let layerLevel: number =
  stored(LAYER_LEVEL_KEY, (saved) => {
    const level = Number(saved);
    const { lowest, highest, step } = LAYER_LEVEL;
    return level >= lowest && level <= highest && level % step === 0
      ? level
      : undefined;
  }) ?? LAYER_LEVEL.first;

const states: Record<Recorded, LoadState> = {
  piano: "not loaded",
  harp: "not loaded",
  strings: "not loaded",
};
const recordings: Record<Recorded, Map<number, AudioBuffer>> = {
  piano: new Map(),
  harp: new Map(),
  strings: new Map(),
};
const listeners = new Set<() => void>();

/** A saved choice that passes `check`, or undefined when there is none or storage is
 * blocked (a private window, or blocked site data). */
function stored<T>(
  key: string,
  check: (saved: string | null) => T | undefined,
): T | undefined {
  try {
    return check(localStorage.getItem(key));
  } catch {
    return undefined;
  }
}

function keep(key: string, value: string): void {
  try {
    localStorage.setItem(key, value);
  } catch {
    // Storage is blocked: the choice still holds until the page is reloaded.
  }
}

/** Call `listener` whenever a choice or a loading changes. Returns the way to stop
 * listening, as React's useSyncExternalStore expects. */
export function onSoundChange(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

function changed(): void {
  for (const listener of listeners) listener();
}

export function chosenSound(): Sound {
  return sound;
}

export function chosenLayer(): Layer {
  return layer;
}

export function chosenLayerLevel(): number {
  return layerLevel;
}

export function chooseSound(chosen: Sound): void {
  sound = chosen;
  keep(SOUND_KEY, chosen);
  changed();
  void loadInstrument(chosen);
}

export function chooseLayer(chosen: Layer): void {
  layer = chosen;
  keep(LAYER_KEY, chosen);
  changed();
  if (chosen !== "none") void loadInstrument(chosen);
}

export function chooseLayerLevel(level: number): void {
  layerLevel = level;
  keep(LAYER_LEVEL_KEY, String(level));
  changed();
}

/** How far a sound's recordings have got. The synth has none: it is always ready. */
export function loadState(of: Sound): LoadState {
  return of === "synth" ? "ready" : states[of];
}

/** What the keys play now: the sound (the synth until its recordings are ready),
 * and the layer with its level in percent, or null when there is no layer to hear:
 * none is chosen, its recordings aren't ready, or it is what the sound plays. */
export function nowPlaying(): {
  main: Sound;
  layer: Sound | null;
  layerLevel: number;
} {
  const main = loadState(sound) === "ready" ? sound : "synth";
  const heard =
    layer !== "none" && layer !== main && loadState(layer) === "ready"
      ? layer
      : null;
  return { main, layer: heard, layerLevel };
}

/** Where a recorded sound plays a note from: the nearest recording, played a little
 * faster or slower to reach the note, as a tape played fast sounds higher. `loop` is
 * the part to repeat while the note is held, if the instrument has one. */
export function recordingFor(
  of: Recorded,
  note: number,
): {
  buffer: AudioBuffer;
  rate: number;
  loop: { from: number; to: number } | null;
} {
  const { notes, loop } = INSTRUMENTS[of];
  let played = note;
  while (played < notes[0] - REACH) played += 12;
  while (played > notes[notes.length - 1] + REACH) played -= 12;
  let nearest = notes[0];
  for (const recorded of notes) {
    if (Math.abs(recorded - played) < Math.abs(nearest - played))
      nearest = recorded;
  }
  const buffer = recordings[of].get(nearest)!;
  return {
    buffer,
    rate: 2 ** ((played - nearest) / 12),
    loop: loop && buffer.duration >= loop.to ? loop : null,
  };
}

/** "C4.mp3" for 60, "Ds4.mp3" for 63: the files write a sharp as "s". */
function fileName(note: number): string {
  return `${NOTE_NAMES[note % 12]}${Math.floor(note / 12) - 1}.mp3`;
}

/** Load an instrument's recordings once. Decoding needs an audio context, but the
 * page's own may only start after a click, so a silent offline one decodes them: they
 * are then ready before the first key is pressed. */
export async function loadInstrument(of: Sound): Promise<void> {
  if (of === "synth" || states[of] === "loading" || states[of] === "ready")
    return;
  states[of] = "loading";
  changed();
  try {
    const decoder = new OfflineAudioContext(2, 1, 44100);
    const instrument = INSTRUMENTS[of];
    const buffers = await Promise.all(
      instrument.notes.map(async (note) => {
        const bytes = await getRecording(`${of}/${fileName(note)}`);
        return prepared(
          decoder,
          await decoder.decodeAudioData(bytes),
          instrument,
        );
      }),
    );
    instrument.notes.forEach((note, index) =>
      recordings[of].set(note, buffers[index]),
    );
    states[of] = "ready";
  } catch {
    states[of] = "failed"; // the menu says why; the synth or no layer plays meanwhile
  }
  changed();
}

/** A recording made ready to play. Only the first `keepS` seconds are kept: decoded
 * sound takes a lot of memory (about 90 MB for 10 seconds of all the piano's notes).
 * The kept part ends in a short fade, not a click, and is scaled so its loudest moment
 * is the instrument's level. A part that repeats is blended across its join: its last
 * BLEND_S fade into the sound just before its start, so the jump back lands where the
 * sound already is. Exported for frontend/tests/test_instruments.py. */
export function prepared(
  context: BaseAudioContext,
  whole: AudioBuffer,
  instrument: Pick<Instrument, "keepS" | "level" | "loop">,
): AudioBuffer {
  const rate = whole.sampleRate;
  const length = Math.min(whole.length, Math.round(instrument.keepS * rate));
  const tail = Math.round(TAIL_S * rate);
  const kept = context.createBuffer(whole.numberOfChannels, length, rate);
  let loudest = 0;
  for (let channel = 0; channel < whole.numberOfChannels; channel++) {
    const samples = whole.getChannelData(channel);
    for (let i = 0; i < length; i++)
      loudest = Math.max(loudest, Math.abs(samples[i]));
  }
  const scale = loudest > 0 ? instrument.level / loudest : 1;
  const loop = instrument.loop;
  const from = loop ? Math.round(loop.from * rate) : 0;
  const to = loop ? Math.round(loop.to * rate) : 0;
  const blend = Math.round(BLEND_S * rate);
  const blends = loop !== null && to <= length && from >= blend;
  for (let channel = 0; channel < whole.numberOfChannels; channel++) {
    const original = whole.getChannelData(channel);
    const out = kept.getChannelData(channel);
    for (let i = 0; i < length; i++) {
      out[i] = original[i] * scale * Math.min(1, (length - i) / tail);
    }
    if (!blends) continue;
    // Across the blend the end fades out as the sound before the start fades in,
    // each by a quarter of a circle, so the level doesn't dip in the middle.
    for (let i = 0; i < blend; i++) {
      const through = ((i + 1) / blend) * (Math.PI / 2);
      out[to - blend + i] =
        (original[to - blend + i] * Math.cos(through) +
          original[from - blend + i] * Math.sin(through)) *
        scale;
    }
  }
  return kept;
}
