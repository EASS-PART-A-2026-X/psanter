// Makes the sound, with the browser's Web Audio API: recordings of a real piano, harp,
// strings or guitar (instruments.ts loads them), or a simple built-in synth, as the
// preset's instrument says, and its layer's second instrument under it. Which notes to
// play comes from the backend's chord map; how they sound comes from the preset's sound
// settings and how hard the key was hit, the same for every instrument.
import type { PresetInput } from "./api.ts";
import {
  INSTRUMENTS,
  isGuitar,
  letGoNoise,
  nowPlaying,
  recordingFor,
  slideNoise,
} from "./instruments.ts";
import type { Recorded, Sound } from "./instruments.ts";

/** The preset fields that shape the sound. */
export type SoundSettings = Pick<
  PresetInput,
  | "velocity"
  | "tone"
  | "space"
  | "strum_ms"
  | "attack_ms"
  | "ring_s"
  | "instrument"
  | "layer"
  | "layer_level"
>;

/** Which part of the sound a note belongs to: the sound itself, or its layer. */
export type Part = "main" | "layer";

/** One sounding note: what is needed to fade it out early. */
export type Voice = {
  note: number;
  part: Part;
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
  // The noise a guitar's string makes when it is let go. null: none.
  letGo: Noise | null;
};

/** How a fret noise plays: how loud, and the pitch above which it is cut. */
type Noise = { level: number; cutoff: number };

/** How hard a key was hit, 1 to 127, as a MIDI piano reports it. At this strength a
 * note plays at exactly the preset's velocity; a computer key always uses it. */
export const NORMAL_STRENGTH = 100;

const RELEASE_S = 0.45; // how long a note takes to fade after its key is released
// Every note of a chord sounds at least this long before a release fades it. The
// later notes of a strum start after a quick tap has ended, and without this they
// would be dropped: the same tap would play two notes one time and three the next.
const SHORTEST_NOTE_S = 0.05;
const QUIET = 0.0003; // close enough to silence; an exponential fade can't reach 0
// The most notes sounding at once, in the sound and again in its layer. Past it the
// oldest fade out, as on a hardware synth: with the sustain pedal down, fast playing
// would pile up without end.
const MAX_VOICES = 48;
// The level of everything together. It leaves room for several keys at once: the
// loudest single chord reaches about half of what a sound card can play.
const MASTER_LEVEL = 0.8;
// Fret noise, beside the notes: each string that is let go, and the hand's slide to
// the next chord. They are quiet: heard between the chords, not over them. A string
// that has rung for longer is fainter, and so is its noise when it is let go, or the
// noise would be louder than the note: 7 dB less for each second, as in Shinyguitar.
const LET_GO_LEVEL = 0.5;
const LET_GO_FADE_DB = 7;
const SLIDE_LEVEL = 0.4;
const LET_GO_GAP_S = 0.012; // the fingers leave the strings one after the other
// The hand slides when a chord's lowest note is this many semitones from the last
// one's; nearer, another finger reaches it. After a longer rest, or in faster playing,
// there is no slide to hear.
const SLIDE_FROM = 3;
const SLIDE_AFTER_S = 0.3;
const SLIDE_BEFORE_S = 4;

let context: AudioContext | null = null;
let master: GainNode; // every note goes in here
let dry: GainNode; // the direct sound
let wet: GainNode; // the sound through the room echo
let limiter: DynamicsCompressorNode; // the last step before the speakers
let capture: MediaStreamAudioDestinationNode | null = null; // a copy, for a recording
const noteListeners = new Set<(voice: Voice) => void>();
const sounding: Voice[] = []; // oldest first
// The newest voice of each pitch, in each part ("main 60"). Striking a note that
// still rings replaces it, as a piano hammer restarts its string. Two copies of one
// pitch would add up or cancel out by chance, so the same chord would be loud one
// time and soft the next. The layer's note is another instrument's: it stays.
const newestOf = new Map<string, Voice>();
// Where the guitarist's hand is: the last guitar chord's lowest note, and when it began.
let hand: { lowest: number; at: number } | null = null;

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

/** Hear about every note of the sound as it starts (not its layer's, which plays
 * the same notes). Returns how to stop listening. */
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
    instrument: settings.instrument,
    layer: settings.layer,
    layer_level: within(settings.layer_level, 10, 100),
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

/** A recorded instrument's note: the nearest recording, played a little faster or
 * slower to reach the note, as a tape played fast sounds higher. A held strings
 * note repeats the middle of its recording for as long as it rings. */
function recordingSource(
  context: AudioContext,
  of: Recorded,
  note: number,
  into: AudioNode,
): AudioBufferSourceNode {
  const recording = recordingFor(of, note);
  const source = context.createBufferSource();
  source.buffer = recording.buffer;
  source.playbackRate.value = recording.rate;
  if (recording.loop) {
    source.loop = true;
    source.loopStart = recording.loop.from;
    source.loopEnd = recording.loop.to;
  }
  source.connect(into);
  return source;
}

/** Play one fret noise at a moment on the audio clock. */
function playNoise(
  context: AudioContext,
  buffer: AudioBuffer,
  rate: number,
  noise: Noise,
  at: number,
): void {
  const source = context.createBufferSource();
  source.buffer = buffer;
  source.playbackRate.value = rate;
  const filter = context.createBiquadFilter();
  filter.type = "lowpass";
  filter.frequency.value = noise.cutoff;
  const gain = context.createGain();
  gain.gain.value = noise.level;
  source.connect(filter).connect(gain).connect(master);
  source.start(at);
}

function startVoice(
  context: AudioContext,
  note: number,
  sound: Sound,
  part: Part,
  settings: SoundSettings,
  loudness: number, // 0 to 1
  share: number, // this note's part of the chord's level, 0 to 1
  startsAt: number, // on the audio clock
  fretNoise: boolean,
): Voice {
  const pitch = frequency(note);
  const recorded = sound === "synth" ? null : sound;

  // tone: a filter that cuts the high part of the sound. Low is warm, high is bright,
  // and a louder note is a little brighter, as on a piano. A recording is already
  // rich in high sound, so its range reaches further up.
  const filter = context.createBiquadFilter();
  filter.type = "lowpass";
  const touch = 0.6 + loudness * 0.6;
  filter.frequency.value = recorded
    ? Math.min(20000, pitch * (2 + (settings.tone / 100) * 40) * touch)
    : Math.min(14000, pitch * (1.2 + (settings.tone / 100) * 14) * touch);
  const sources = recorded
    ? [recordingSource(context, recorded, note, filter)]
    : synthSources(context, pitch, filter);

  // attack_ms: how fast the note rises. ring_s: how long it takes to die away.
  // Like a piano string, the synth has no steady level: it fades from the moment
  // it peaks. A recorded instrument holds its level for part of the ring (most of
  // it for the strings) and fades over the rest.
  const gain = context.createGain();
  const peak = loudness ** 1.4 * 0.22 * share;
  const attack = Math.max(0.006, settings.attack_ms / 1000);
  const endsAt = startsAt + attack + settings.ring_s;
  const hold = recorded ? INSTRUMENTS[recorded].hold : 0;
  const holdUntil = startsAt + attack + settings.ring_s * hold;
  gain.gain.setValueAtTime(0, startsAt);
  gain.gain.linearRampToValueAtTime(peak, startsAt + attack);
  if (hold > 0) gain.gain.setValueAtTime(peak, holdUntil);
  gain.gain.exponentialRampToValueAtTime(QUIET, endsAt);

  filter.connect(gain).connect(master);
  for (const source of sources) {
    source.start(startsAt);
    source.stop(endsAt + 0.1);
  }
  const voice: Voice = {
    note,
    part,
    velocity: Math.max(1, Math.round(loudness * 127)),
    gain,
    sources,
    startsAt,
    attack,
    peak,
    holdUntil,
    endsAt,
    fade: null,
    letGo:
      fretNoise && isGuitar(sound)
        ? { level: peak * LET_GO_LEVEL, cutoff: noiseCutoff(settings.tone) }
        : null,
  };
  const pitchOfPart = `${part} ${note}`;
  const earlier = newestOf.get(pitchOfPart);
  // The same pitch, still ringing: it stops as this one starts, as a piano string
  // rings until its hammer strikes again, even when a strum starts this note later.
  if (earlier) fade(context, earlier, 0.03, startsAt - earlier.startsAt);
  newestOf.set(pitchOfPart, voice);
  sounding.push(voice);
  if (part === "main") for (const listener of noteListeners) listener(voice);
  // When the note has ended, forget it, so the count is of notes still sounding.
  sources[0].onended = () => {
    const place = sounding.indexOf(voice);
    if (place !== -1) sounding.splice(place, 1);
    if (newestOf.get(pitchOfPart) === voice) newestOf.delete(pitchOfPart);
  };
  return voice;
}

/** Tone cuts the high part of a fret noise too, or a warm sound would have bright
 * noises: 1 kHz at 0, up to 20 kHz at 100. */
function noiseCutoff(tone: number): number {
  return 1000 + tone * 190;
}

/** A guitar plays a chord: remember where the hand is now, and say whether it had to
 * slide there. Several keys struck together are one position of the hand. */
function handSlides(notes: number[], now: number): boolean {
  const before = hand;
  hand = { lowest: Math.min(...notes), at: now };
  if (!before) return false;
  const rest = now - before.at;
  return (
    Math.abs(hand.lowest - before.lowest) >= SLIDE_FROM &&
    rest >= SLIDE_AFTER_S &&
    rest <= SLIDE_BEFORE_S
  );
}

/** The order an arpeggio plays a chord in: up from the lowest note, then back down
 * to it, without playing the top note twice. C E G becomes C E G E C. */
export function arpeggioOf(notes: number[]): number[] {
  const up = [...notes].sort((a, b) => a - b);
  return [...up, ...up.slice(0, -1).reverse()];
}

/** Start every note of a chord. Returns the voices, to release them later.
 * `strength` is how hard the key was hit, 1 to 127. `arpeggio`: the strum goes up
 * and back down, instead of only up. With Strum at 0 there is no strum, so the
 * notes sound together either way. `fretNoise`: a guitar's notes come with the noises
 * of the player's fingers; no other instrument has them. */
export function playChord(
  notes: number[],
  rawSettings: SoundSettings,
  strength: number = NORMAL_STRENGTH,
  arpeggio: boolean = false,
  fretNoise: boolean = false,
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
  // A layer makes the sound richer, not louder, in the same way: the sound and its
  // layer split the level so that together they are as loud as the sound alone.
  // At 100% they are equal; at 50% the layer is half as loud as the sound.
  const { main, layer } = nowPlaying(settings);
  const mix = layer ? settings.layer_level / 100 : 0;
  const parts: [Part, Sound, number][] = [
    ["main", main, 1 / Math.sqrt(1 + mix * mix)],
  ];
  if (layer) parts.push(["layer", layer, mix / Math.sqrt(1 + mix * mix)]);
  const guitar = parts.find(([, sound]) => isGuitar(sound));
  if (guitar && handSlides(notes, now) && fretNoise) {
    const level = loudness ** 1.4 * 0.22 * guitar[2] * SLIDE_LEVEL;
    const cutoff = noiseCutoff(settings.tone);
    playNoise(context, slideNoise(), 1, { level, cutoff }, now);
  }
  // strum_ms: each note starts that much later than the one before it: up the
  // chord, or for an arpeggio up and back down.
  const order = arpeggio && settings.strum_ms > 0 ? arpeggioOf(notes) : notes;
  const voices = parts.flatMap(([part, sound, weight]) =>
    order.map((note, index) =>
      startVoice(
        context,
        note,
        sound,
        part,
        settings,
        loudness,
        share * weight,
        now + (index * settings.strum_ms) / 1000,
        fretNoise,
      ),
    ),
  );
  for (const part of ["main", "layer"] as const) {
    const ofPart = sounding.filter((voice) => voice.part === part);
    // Math.max: slice would count a negative end from the back of the list.
    const tooMany = Math.max(0, ofPart.length - MAX_VOICES);
    for (const oldest of ofPart.slice(0, tooMany)) {
      sounding.splice(sounding.indexOf(oldest), 1);
      fade(context, oldest, 0.03); // too many: let the oldest go, fast
    }
  }
  return voices;
}

/** Fade the voices out now: the key was released. `pedal` is how far down a MIDI
 * piano's sustain pedal is, 0 (up) to 1 (down). Partly down, a piano's dampers
 * only brush the strings, so the notes fade more slowly: the further down, the
 * nearer to their own full ring. A fade only ever gets shorter: pressing the pedal
 * further down again can't bring back what has already faded. */
export function releaseChord(voices: Voice[], pedal: number = 0): void {
  if (!context) return;
  const now = context.currentTime;
  let letGo = 0; // how many guitar strings have been let go so far
  for (const voice of voices) {
    // From the quick release (pedal up) to the note's whole ring (pedal down),
    // in even steps to the ear: each step of the pedal multiplies the time.
    const ring = Math.max(RELEASE_S, voice.endsAt - now);
    const seconds = RELEASE_S * (ring / RELEASE_S) ** within(pedal, 0, 1);
    // A guitar string makes its noise once, when the finger leaves it: not while a
    // pedal holds the note, and not if the note has died away or already faded.
    const leaves = pedal === 0 && voice.fade === null && now < voice.endsAt;
    fade(context, voice, seconds, SHORTEST_NOTE_S);
    if (voice.letGo && leaves) {
      const { buffer, rate } = letGoNoise(voice.note);
      const at = Math.max(now, voice.startsAt + SHORTEST_NOTE_S);
      const fainter = 10 ** ((-LET_GO_FADE_DB * (at - voice.startsAt)) / 20);
      const noise = { ...voice.letGo, level: voice.letGo.level * fainter };
      playNoise(context, buffer, rate, noise, at + letGo * LET_GO_GAP_S);
      letGo += 1;
    }
  }
}
