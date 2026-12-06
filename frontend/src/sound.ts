// Makes the sound, with the browser's Web Audio API: recordings of a real piano
// (piano.ts loads them), or a simple built-in synth, as the Sound menu says. Which
// notes to play comes from the backend's chord map; how they sound comes from the
// preset's sound settings and how hard the key was hit, the same for both.
import type { PresetInput } from "./api.ts";
import { playsPiano, recordingFor } from "./piano.ts";

/** The preset fields that shape the sound. */
export type SoundSettings = Pick<
  PresetInput,
  "velocity" | "tone" | "space" | "strum_ms" | "attack_ms" | "ring_s"
>;

/** One sounding note: what is needed to fade it out early. */
export type Voice = {
  note: number;
  velocity: number; // how hard it was played, 1 to 127, as MIDI says it
  gain: GainNode;
  sources: AudioScheduledSourceNode[]; // the synth's oscillators, or one recording
  // The note's own shape: silent until startsAt, up to `peak` over `attack`
  // seconds, held there until holdUntil, then dying away until endsAt.
  startsAt: number;
  attack: number;
  peak: number;
  holdUntil: number;
  endsAt: number;
  // Set once the note is being faded out early: from which moment, from which
  // level, and until when.
  fade: { from: number; level: number; until: number } | null;
};

/** How hard a key was hit, 1 to 127, as a MIDI piano reports it. At this strength a
 * note plays at exactly the preset's velocity; a computer key always uses it. */
export const NORMAL_STRENGTH = 100;

const RELEASE_S = 0.45; // how long a note takes to fade after its key is released
// Every note of a chord sounds at least this long before a release fades it. The
// later notes of a strum start after a quick tap has ended, and without this they
// would be dropped: the same tap would play two notes one time and three the next.
const SHORTEST_NOTE_S = 0.05;
const QUIET = 0.0003; // close enough to silence; an exponential fade can't reach 0
// The most notes sounding at once. Past it the oldest fade out, as on a hardware
// synth: with the sustain pedal down, fast playing would pile up without end.
const MAX_VOICES = 48;
// The level of everything together. It leaves room for several keys at once: the
// loudest single chord reaches about half of what a sound card can play.
const MASTER_LEVEL = 0.8;
// A recording already dies away by itself, as the real string did, so the piano
// holds its level for this part of the ring and fades only over the rest.
const PIANO_HOLD = 0.6;

let context: AudioContext | null = null;
let master: GainNode; // every note goes in here
let dry: GainNode; // the direct sound
let wet: GainNode; // the sound through the room echo
let limiter: DynamicsCompressorNode; // the last step before the speakers
let capture: MediaStreamAudioDestinationNode | null = null; // a copy, for a recording
const noteListeners = new Set<(voice: Voice) => void>();
const sounding: Voice[] = []; // oldest first
// The newest voice of each pitch. Striking a note that still rings replaces it, as
// a piano hammer restarts its string. Two copies of one pitch would add up or
// cancel out by chance, so the same chord would be loud one time and soft the next.
const newestOf = new Map<number, Voice>();

/** The one audio context. Browsers only allow sound after a click or a key press,
 * so it is created on the first note, not when the page loads. */
function audio(): AudioContext {
  if (context) {
    if (context.state === "suspended") void context.resume();
    return context;
  }
  context = new AudioContext();
  master = context.createGain();
  master.gain.value = MASTER_LEVEL;
  dry = context.createGain();
  wet = context.createGain();
  const room = context.createConvolver();
  room.buffer = roomEcho(context);
  // A safety net, not an effect: it leaves normal playing alone and only turns
  // the level down when many keys together come near the most a sound card can
  // play. Past that point the wave is cut off flat, which sounds harsh.
  limiter = context.createDynamicsCompressor();
  limiter.threshold.value = -6; // start working at half of the maximum
  limiter.knee.value = 0;
  limiter.ratio.value = 20;
  limiter.attack.value = 0.002; // seconds to react
  limiter.release.value = 0.15;
  master.connect(dry);
  master.connect(room);
  room.connect(wet);
  dry.connect(limiter);
  wet.connect(limiter);
  limiter.connect(context.destination);
  return context;
}

/** Get the audio ready during a click. A MIDI piano's key press does not count as
 * a click for the browser, so without this its first notes would be silent. */
export function wakeAudio(): void {
  audio();
}

/** The audio clock now, in seconds. Called during a click, it also gets the audio
 * ready, as wakeAudio does. */
export function audioNow(): number {
  return audio().currentTime;
}

/** Everything the speakers get, as a stream a MediaRecorder can record. */
export function outputStream(): MediaStream {
  const context = audio();
  if (!capture) {
    capture = context.createMediaStreamDestination();
    limiter.connect(capture);
  }
  return capture.stream;
}

/** Hear about every note as it starts. Returns how to stop listening. */
export function onNote(listener: (voice: Voice) => void): () => void {
  noteListeners.add(listener);
  return () => noteListeners.delete(listener);
}

/** Three seconds of fading noise: played through it, a note sounds like in a hall. */
function roomEcho(context: AudioContext): AudioBuffer {
  const length = context.sampleRate * 3;
  const buffer = context.createBuffer(2, length, context.sampleRate);
  for (let channel = 0; channel < 2; channel++) {
    const samples = buffer.getChannelData(channel);
    for (let i = 0; i < length; i++) {
      samples[i] = (Math.random() * 2 - 1) * (1 - i / length) ** 3;
    }
  }
  return buffer;
}

/** A MIDI note number as a pitch: A4 (69) is 440 Hz, and 12 notes up doubles it. */
export function frequency(note: number): number {
  return 440 * 2 ** ((note - 69) / 12);
}

/** Keep a value inside its limits. Not a number at all counts as the lowest. */
function within(value: number, low: number, high: number): number {
  return Number.isFinite(value) ? Math.min(high, Math.max(low, value)) : low;
}

/** The settings, forced into the preset's limits. A form that is on the keyboard
 * can hold anything while it is being typed, and a velocity of 5000 or a ring of a
 * million seconds must never reach the speakers. */
function safe(settings: SoundSettings): SoundSettings {
  return {
    velocity: within(settings.velocity, 1, 127),
    tone: within(settings.tone, 0, 100),
    space: within(settings.space, 0, 100),
    strum_ms: within(settings.strum_ms, 0, 200),
    attack_ms: within(settings.attack_ms, 0, 2000),
    ring_s: within(settings.ring_s, 0.5, 10),
  };
}

/** How loud a note is at a moment: its own shape, or its fade once that began. */
function levelAt(voice: Voice, time: number): number {
  const fading = voice.fade;
  if (fading && time >= fading.from) {
    if (time >= fading.until) return QUIET;
    const through = (time - fading.from) / (fading.until - fading.from);
    return fading.level * (QUIET / fading.level) ** through;
  }
  const peakAt = voice.startsAt + voice.attack;
  if (time <= voice.startsAt) return 0;
  if (time < peakAt) {
    return voice.peak * ((time - voice.startsAt) / voice.attack);
  }
  if (time >= voice.endsAt) return QUIET;
  if (time <= voice.holdUntil) return voice.peak;
  const through = (time - voice.holdUntil) / (voice.endsAt - voice.holdUntil); // 0 to 1
  return voice.peak * (QUIET / voice.peak) ** through;
}

/** Fade a note out over `seconds`. The fade begins now, or `notBefore` seconds
 * after the note starts if that is later.
 *
 * The fade must begin at exactly the level the note has at that moment. Any other
 * level makes the sound jump, which is heard as a click. So the level is worked
 * out from the note's shape, and the shape is drawn again up to that moment. */
function fade(
  context: AudioContext,
  voice: Voice,
  seconds: number,
  notBefore: number = 0,
): void {
  const from = Math.max(context.currentTime, voice.startsAt + notBefore);
  const until = from + seconds;
  // Already fading out, and done at least as soon: leave it.
  if (voice.fade && voice.fade.until <= until) return;
  const level = Math.max(levelAt(voice, from), QUIET);
  const onOwnShape = voice.fade === null || from <= voice.fade.from;
  const rising = onOwnShape && from <= voice.startsAt + voice.attack;
  const gain = voice.gain.gain;
  gain.cancelScheduledValues(from); // drop what was planned from here on
  if (rising) {
    gain.linearRampToValueAtTime(level, from); // the same straight rise, cut short
  } else {
    gain.exponentialRampToValueAtTime(level, from); // the same dying-away curve
  }
  gain.exponentialRampToValueAtTime(QUIET, until);
  voice.fade = { from, level, until };
  for (const source of voice.sources) {
    source.stop(until + 0.05);
  }
}

/** The synth's note: three oscillators give a fuller tone than one: the note, a
 * slightly detuned copy, and a quiet one an octave up. */
function synthSources(
  context: AudioContext,
  pitch: number,
  into: AudioNode,
): OscillatorNode[] {
  const body = context.createOscillator();
  body.type = "triangle";
  body.frequency.value = pitch;
  const copy = context.createOscillator();
  copy.frequency.value = pitch;
  copy.detune.value = 5;
  const copyLevel = context.createGain();
  copyLevel.gain.value = 0.5;
  const shine = context.createOscillator();
  shine.frequency.value = pitch * 2;
  const shineLevel = context.createGain();
  shineLevel.gain.value = 0.18;
  body.connect(into);
  copy.connect(copyLevel).connect(into);
  shine.connect(shineLevel).connect(into);
  return [body, copy, shine];
}

/** The piano's note: the nearest recording, played a little faster or slower to
 * reach the note (one semitone at most), as a tape played fast sounds higher. */
function pianoSource(
  context: AudioContext,
  note: number,
  into: AudioNode,
): AudioBufferSourceNode {
  const recording = recordingFor(note);
  const source = context.createBufferSource();
  source.buffer = recording.buffer;
  source.playbackRate.value = 2 ** ((note - recording.note) / 12);
  source.connect(into);
  return source;
}

function startVoice(
  context: AudioContext,
  note: number,
  settings: SoundSettings,
  loudness: number, // 0 to 1
  share: number, // this note's part of the chord's level, 0 to 1
  startsAt: number, // on the audio clock
): Voice {
  const pitch = frequency(note);
  const piano = playsPiano();

  // tone: a filter that cuts the high part of the sound. Low is warm, high is bright,
  // and a louder note is a little brighter, as on a piano. A recording is already
  // rich in high sound, so the piano's range reaches further up.
  const filter = context.createBiquadFilter();
  filter.type = "lowpass";
  const touch = 0.6 + loudness * 0.6;
  filter.frequency.value = piano
    ? Math.min(20000, pitch * (2 + (settings.tone / 100) * 40) * touch)
    : Math.min(14000, pitch * (1.2 + (settings.tone / 100) * 14) * touch);
  const sources = piano
    ? [pianoSource(context, note, filter)]
    : synthSources(context, pitch, filter);

  // attack_ms: how fast the note rises. ring_s: how long it takes to die away.
  // Like a piano string, the synth has no steady level: it fades from the moment
  // it peaks. The piano holds its level while the recording dies away by itself.
  const gain = context.createGain();
  const peak = loudness ** 1.4 * 0.22 * share;
  const attack = Math.max(0.006, settings.attack_ms / 1000);
  const endsAt = startsAt + attack + settings.ring_s;
  const holdUntil =
    startsAt + attack + (piano ? settings.ring_s * PIANO_HOLD : 0);
  gain.gain.setValueAtTime(0, startsAt);
  gain.gain.linearRampToValueAtTime(peak, startsAt + attack);
  if (piano) gain.gain.setValueAtTime(peak, holdUntil);
  gain.gain.exponentialRampToValueAtTime(QUIET, endsAt);

  filter.connect(gain).connect(master);
  for (const source of sources) {
    source.start(startsAt);
    source.stop(endsAt + 0.1);
  }
  const voice: Voice = {
    note,
    velocity: Math.max(1, Math.round(loudness * 127)),
    gain,
    sources,
    startsAt,
    attack,
    peak,
    holdUntil,
    endsAt,
    fade: null,
  };
  const earlier = newestOf.get(note);
  // The same pitch, still ringing: it stops as this one starts, as a piano string
  // rings until its hammer strikes again, even when a strum starts this note later.
  if (earlier) fade(context, earlier, 0.03, startsAt - earlier.startsAt);
  newestOf.set(note, voice);
  sounding.push(voice);
  for (const listener of noteListeners) listener(voice);
  // When the note has ended, forget it, so the count is of notes still sounding.
  sources[0].onended = () => {
    const place = sounding.indexOf(voice);
    if (place !== -1) sounding.splice(place, 1);
    if (newestOf.get(note) === voice) newestOf.delete(note);
  };
  return voice;
}

/** Start every note of a chord. Returns the voices, to release them later.
 * `strength` is how hard the key was hit, 1 to 127. */
export function playChord(
  notes: number[],
  rawSettings: SoundSettings,
  strength: number = NORMAL_STRENGTH,
): Voice[] {
  const context = audio();
  const settings = safe(rawSettings);
  // A harder hit is louder: the preset's velocity, scaled by the strength.
  const hit = within(strength, 1, 127) / NORMAL_STRENGTH;
  const loudness = within(settings.velocity * hit, 1, 127) / 127;
  // space: how much of the sound goes through the room echo.
  // The audio clock keeps running while the notes are built, so it is read once:
  // every note is timed from the same moment, and the chord stays together even
  // if the computer is slow for a moment.
  const now = context.currentTime;
  const room = settings.space / 100;
  wet.gain.setTargetAtTime(room * 0.75, now, 0.05);
  dry.gain.setTargetAtTime(1 - room * 0.4, now, 0.05);
  // More notes make a richer chord, not a louder one: each takes a smaller share,
  // so a six-note chord is about as loud as a single note.
  const share = 1 / Math.sqrt(notes.length);
  // strum_ms: each note starts that much later than the one below it.
  const voices = notes.map((note, index) =>
    startVoice(
      context,
      note,
      settings,
      loudness,
      share,
      now + (index * settings.strum_ms) / 1000,
    ),
  );
  while (sounding.length > MAX_VOICES) {
    fade(context, sounding.shift()!, 0.03); // too many: let the oldest go, fast
  }
  return voices;
}

/** Fade the voices out now: the key was released. */
export function releaseChord(voices: Voice[]): void {
  if (!context) return;
  for (const voice of voices) {
    fade(context, voice, RELEASE_S, SHORTEST_NOTE_S);
  }
}
