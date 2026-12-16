// The Sound and Layer menus' choices, and the five recorded instruments: a grand
// piano, a harp, a string section and two guitars (each has a folder in public/, whose
// README says where its recordings come from). The choices are part of the sound on
// the table, saved with each preset. This file loads the recordings, and the guitars'
// fret noise; sound.ts plays them. Until a sound's recordings have loaded, or if they
// can't, the synth plays in its place; a layer waits silently.
import { getRecording } from "./api.ts";

export const SOUNDS = [
  "piano",
  "harp",
  "strings",
  "nylon",
  "steel",
  "synth",
] as const;
export type Sound = (typeof SOUNDS)[number];
export type Recorded = Exclude<Sound, "synth">;
/** The Layer menu's choice: a second sound under the first, or none. */
export type Layer = Sound | "none";

/** How the menus name each sound, and how a sentence does. */
export const SOUND_NAMES: Record<Sound, string> = {
  piano: "Classical piano",
  harp: "Harp",
  strings: "Strings",
  nylon: "Nylon guitar",
  steel: "Acoustic guitar",
  synth: "Synth",
};
export const SOUND_NOUNS: Record<Recorded, string> = {
  piano: "piano",
  harp: "harp",
  strings: "strings",
  nylon: "nylon guitar",
  steel: "acoustic guitar",
};

/** The two guitars: the only sounds with fret noise. */
export function isGuitar(sound: Layer): boolean {
  return sound === "nylon" || sound === "steel";
}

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
/** E2 (40), a guitar's lowest string, and every second note up: to A#5 (82) on the
 * nylon guitar, and to C6 (84) on the steel-string one. */
const NYLON_NOTES = Array.from({ length: 22 }, (_, i) => 40 + 2 * i);
const STEEL_NOTES = [...NYLON_NOTES, 84];

export const INSTRUMENTS: Record<Recorded, Instrument> = {
  // A recording dies away by itself, as the string did, so the piano, the harp and
  // the guitars hold their level for most of the ring and fade only over the rest. The
  // levels make a chord about as loud as on the synth
  // (frontend/tests/test_instruments.py).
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
  nylon: {
    notes: NYLON_NOTES,
    keepS: 10,
    level: 2.2,
    hold: 0.6,
    loop: null,
  },
  steel: {
    notes: STEEL_NOTES,
    keepS: 10,
    level: 2.2,
    hold: 0.6,
    loop: null,
  },
};

// Fret noise: what a guitarist's fingers add to the notes (public/fret-noise/). A
// string that is let go makes a small noise, recorded on five notes. A hand that moves
// along the neck slides on the strings: four recordings, played in turn.
const LET_GO_NOTES = [40, 48, 57, 63, 72];
const SLIDES = ["slide-1.mp3", "slide-2.mp3", "slide-3.mp3", "slide-4.mp3"];
const letGoNoises = new Map<number, AudioBuffer>();
let slideNoises: AudioBuffer[] = [];
let slidesPlayed = 0;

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

/** The layer's level beside the sound, in percent: 10 to 100, in steps of 10, as
 * the backend allows (layer_level). */
export const LAYER_LEVEL = { lowest: 10, highest: 100, step: 10, first: 50 };

/** The choices of both menus, as a preset holds them. */
export type Choice = { instrument: Sound; layer: Layer; layer_level: number };

const states: Record<Recorded, LoadState> = {
  piano: "not loaded",
  harp: "not loaded",
  strings: "not loaded",
  nylon: "not loaded",
  steel: "not loaded",
};
const recordings: Record<Recorded, Map<number, AudioBuffer>> = {
  piano: new Map(),
  harp: new Map(),
  strings: new Map(),
  nylon: new Map(),
  steel: new Map(),
};
const listeners = new Set<() => void>();

/** Call `listener` whenever an instrument's loading moves on. Returns the way to
 * stop listening, as React's useSyncExternalStore expects. */
export function onLoadChange(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

function changed(): void {
  for (const listener of listeners) listener();
}

/** How far a sound's recordings have got. The synth has none: it is always ready. */
export function loadState(of: Sound): LoadState {
  return of === "synth" ? "ready" : states[of];
}

/** What the keys play for these choices now: the instrument (the synth until its
 * recordings are ready), and the layer, or null when there is no layer to hear:
 * none is chosen, its recordings aren't ready, or it is what the sound plays. */
export function nowPlaying(choice: Choice): {
  main: Sound;
  layer: Sound | null;
} {
  const main =
    loadState(choice.instrument) === "ready" ? choice.instrument : "synth";
  const { layer } = choice;
  const heard =
    layer !== "none" && layer !== main && loadState(layer) === "ready"
      ? layer
      : null;
  return { main, layer: heard };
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
  const nearest = nearestOf(notes, played);
  const buffer = recordings[of].get(nearest)!;
  return {
    buffer,
    rate: 2 ** ((played - nearest) / 12),
    loop: loop && buffer.duration >= loop.to ? loop : null,
  };
}

/** The recorded note nearest to `note`: the lower of two that are as near. */
function nearestOf(recorded: readonly number[], note: number): number {
  return recorded.reduce((best, next) =>
    Math.abs(next - note) < Math.abs(best - note) ? next : best,
  );
}

/** The noise of the string that played `note` being let go, pitched to the note. */
export function letGoNoise(note: number): {
  buffer: AudioBuffer;
  rate: number;
} {
  const nearest = nearestOf(LET_GO_NOTES, note);
  // An octave higher or lower at most: past that, it sounds like a toy.
  const rate = Math.min(2, Math.max(0.5, 2 ** ((note - nearest) / 12)));
  return { buffer: letGoNoises.get(nearest)!, rate };
}

/** The noise of a hand sliding to its next chord: each recording in turn, so that
 * two slides after each other are never the same. */
export function slideNoise(): AudioBuffer {
  return slideNoises[slidesPlayed++ % slideNoises.length];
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
    if (isGuitar(of)) await loadFretNoise(decoder);
    instrument.notes.forEach((note, index) =>
      recordings[of].set(note, buffers[index]),
    );
    states[of] = "ready";
  } catch {
    states[of] = "failed"; // the menu says why; the synth or no layer plays meanwhile
  }
  changed();
}

/** Load the fret noise both guitars share. It belongs to the guitar's recordings: a
 * guitar is ready once it is here, and fails to load without it. */
async function loadFretNoise(decoder: BaseAudioContext): Promise<void> {
  if (slideNoises.length > 0) return; // the other guitar has loaded it
  const load = async (file: string) =>
    decoder.decodeAudioData(await getRecording(`fret-noise/${file}`));
  const [letGo, slides] = await Promise.all([
    Promise.all(LET_GO_NOTES.map((note) => load(fileName(note)))),
    Promise.all(SLIDES.map(load)),
  ]);
  LET_GO_NOTES.forEach((note, index) => letGoNoises.set(note, letGo[index]));
  slideNoises = slides;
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
