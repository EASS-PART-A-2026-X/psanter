// The Record button's work: it keeps what is played, from Record to Stop, and turns
// it into a WAV file or a MIDI file. Nothing leaves the browser: the take lives in
// this tab until the player saves it as a file or discards it.
import { audioNow, onNote, outputStream } from "./sound.ts";
import type { Voice } from "./sound.ts";

/** A take stops by itself after 10 minutes, so it can't fill the browser's memory. */
export const LONGEST_TAKE_S = 600;

/** One note of a take, in seconds from the moment Record was pressed. */
export type TakeNote = {
  note: number; // MIDI number: C4 (middle C) is 60
  velocity: number; // 1 to 127
  on: number;
  off: number;
};

export type Take = {
  seconds: number;
  notes: TakeNote[];
  // What was heard, compressed as the browser records it; null when this browser
  // can't record sound. Save audio turns it into a WAV file.
  audio: Blob | null;
};

// The kinds of recording a browser may make, best first: Chrome and Firefox make
// WebM, and some Safari versions make only MP4. All of them keep the take small
// while it waits; few players open them, so they are never saved as they are.
const RECORDING_TYPES = [
  "audio/webm;codecs=opus",
  "audio/ogg;codecs=opus",
  "audio/mp4",
];

function recordingType(): string | null {
  if (typeof MediaRecorder === "undefined") return null;
  return (
    RECORDING_TYPES.find((type) => MediaRecorder.isTypeSupported(type)) ?? null
  );
}

/** Each note as it sounded between `from` and `until` on the audio clock: from its
 * start (a strum starts each note a little later) until its key was let go, it
 * died away by itself, or the take stopped, whichever came first. */
export function notesBetween(
  voices: Voice[],
  from: number,
  until: number,
): TakeNote[] {
  const notes: TakeNote[] = [];
  for (const voice of voices) {
    if (voice.startsAt >= until) continue; // a strum's last notes, after Stop
    const ended = Math.min(voice.fade?.from ?? Infinity, voice.endsAt, until);
    notes.push({
      note: voice.note,
      velocity: voice.velocity,
      on: voice.startsAt - from,
      off: Math.max(ended, voice.startsAt) - from,
    });
  }
  return notes;
}

/** Records one take at a time. */
export class Recorder {
  private startedAt = 0; // on the audio clock
  private voices: Voice[] = [];
  private stopListening: (() => void) | null = null;
  private media: MediaRecorder | null = null;
  private pieces: Blob[] = [];

  /** Start a take. Call it during a click: the browser allows sound only then. */
  start(): void {
    this.startedAt = audioNow();
    this.voices = [];
    this.stopListening = onNote((voice) => this.voices.push(voice));
    const type = recordingType();
    this.media = null;
    this.pieces = [];
    if (type) {
      const media = new MediaRecorder(outputStream(), { mimeType: type });
      media.ondataavailable = (event) => {
        if (event.data.size > 0) this.pieces.push(event.data);
      };
      media.start();
      this.media = media;
    }
  }

  /** Stop the take and hand it over. */
  async stop(): Promise<Take> {
    const stoppedAt = audioNow();
    this.stopListening?.();
    this.stopListening = null;
    const notes = notesBetween(this.voices, this.startedAt, stoppedAt);
    this.voices = [];
    let audio: Blob | null = null;
    const media = this.media;
    if (media) {
      // The last piece of sound arrives just before "stop".
      await new Promise<void>((done) => {
        media.onstop = () => done();
        media.stop();
      });
      audio = new Blob(this.pieces, { type: media.mimeType });
      this.media = null;
      this.pieces = [];
    }
    return { seconds: stoppedAt - this.startedAt, notes, audio };
  }

  /** Stop without keeping anything: the page is going away. */
  abandon(): void {
    this.stopListening?.();
    this.stopListening = null;
    if (this.media && this.media.state !== "inactive") this.media.stop();
    this.media = null;
    this.voices = [];
    this.pieces = [];
  }
}

// --- the WAV file ----------------------------------------------------------------
// A WAV file is a 44-byte header that says how to read the rest, then the sound
// itself: for each moment, one number per channel (left, then right). Every player
// opens it. The cost is size: about 11 MB a minute.

const SAMPLE_RATE = 48_000; // moments a second; WebM and Ogg recordings use 48,000
const BYTES_PER_SAMPLE = 2; // 16-bit numbers, as on a CD

/** The sound as a WAV file's bytes. `channels` holds one list of samples per
 * channel, each sample from -1 to 1. Numbers in a WAV file are little-endian: the
 * smallest byte first. */
export function wavFile(
  channels: Float32Array[],
  sampleRate: number,
): Uint8Array<ArrayBuffer> {
  const moments = channels[0]?.length ?? 0;
  const bytesPerMoment = channels.length * BYTES_PER_SAMPLE;
  const soundBytes = moments * bytesPerMoment;
  const file = new DataView(new ArrayBuffer(44 + soundBytes));
  const text = (at: number, word: string) => {
    for (let i = 0; i < word.length; i++) {
      file.setUint8(at + i, word.charCodeAt(i));
    }
  };
  text(0, "RIFF");
  file.setUint32(4, 36 + soundBytes, true); // the bytes after these 8
  text(8, "WAVE");
  text(12, "fmt "); // how to read the sound:
  file.setUint32(16, 16, true); // 16 bytes of it
  file.setUint16(20, 1, true); // plain numbers, not compressed
  file.setUint16(22, channels.length, true);
  file.setUint32(24, sampleRate, true);
  file.setUint32(28, sampleRate * bytesPerMoment, true); // bytes a second
  file.setUint16(32, bytesPerMoment, true);
  file.setUint16(34, BYTES_PER_SAMPLE * 8, true); // bits a sample
  text(36, "data"); // the sound itself:
  file.setUint32(40, soundBytes, true);
  let at = 44;
  for (let moment = 0; moment < moments; moment++) {
    for (const channel of channels) {
      // -1 to 1 becomes -32768 to 32767; anything louder is cut at the edge.
      const sample = Math.max(-1, Math.min(1, channel[moment]));
      file.setInt16(
        at,
        Math.round(sample * (sample < 0 ? 0x8000 : 0x7fff)),
        true,
      );
      at += BYTES_PER_SAMPLE;
    }
  }
  return new Uint8Array(file.buffer);
}

/** The take's recording as a WAV file. The browser first decodes its own recording
 * back into samples, then the samples are written out as they are. */
export async function wavOf(recording: Blob): Promise<Blob> {
  const decoder = new OfflineAudioContext(1, 1, SAMPLE_RATE);
  const sound = await decoder.decodeAudioData(await recording.arrayBuffer());
  const channels = Array.from({ length: sound.numberOfChannels }, (_, i) =>
    sound.getChannelData(i),
  );
  return new Blob([wavFile(channels, sound.sampleRate)], { type: "audio/wav" });
}

// --- the MIDI file ---------------------------------------------------------------
// A Standard MIDI File, written by hand (the format is small, and simple enough to
// check by eye). One track: its name, the tempo, the piano's sound, then every note
// starting and ending, each after a wait counted in ticks.

const TICKS_PER_BEAT = 480;
// The tempo stays at MIDI's usual 120 beats a minute: 2 beats, so 960 ticks, a second.
const TICKS_PER_SECOND = TICKS_PER_BEAT * 2;
const MICROSECONDS_PER_BEAT = 500_000;
const NOTE_OFF = 0x80;
const NOTE_ON = 0x90;
const PROGRAM = 0xc0; // channel 1's instrument: 0 is General MIDI's grand piano

/** A number as MIDI writes waits and lengths: 7 bits a byte, the first bit set on
 * every byte but the last. */
export function variableLength(value: number): number[] {
  const bytes = [value & 0x7f];
  for (let rest = value >> 7; rest > 0; rest >>= 7) {
    bytes.unshift((rest & 0x7f) | 0x80);
  }
  return bytes;
}

function fourBytes(value: number): number[] {
  return [
    (value >>> 24) & 0xff,
    (value >>> 16) & 0xff,
    (value >>> 8) & 0xff,
    value & 0xff,
  ];
}

function ascii(text: string): number[] {
  return [...text].map((letter) => letter.charCodeAt(0));
}

/** The take's notes as a MIDI file's bytes. */
export function midiFile(
  notes: TakeNote[],
  title: string,
): Uint8Array<ArrayBuffer> {
  const events: { tick: number; bytes: number[] }[] = [];
  for (const { note, velocity, on, off } of notes) {
    if (note < 0 || note > 127) continue; // MIDI has no name for it
    const start = Math.round(on * TICKS_PER_SECOND);
    const end = Math.max(start + 1, Math.round(off * TICKS_PER_SECOND));
    const strength = Math.min(127, Math.max(1, velocity));
    events.push({ tick: start, bytes: [NOTE_ON, note, strength] });
    events.push({ tick: end, bytes: [NOTE_OFF, note, 0] });
  }
  // In time order. At the same moment a note ends before one begins, so a key struck
  // again sounds again instead of being cut off at once.
  events.sort((a, b) => a.tick - b.tick || a.bytes[0] - b.bytes[0]);

  const name = [...new TextEncoder().encode(title)];
  const track = [
    ...[0, 0xff, 0x03, ...variableLength(name.length), ...name], // the track's name
    ...[0, 0xff, 0x51, 3, ...fourBytes(MICROSECONDS_PER_BEAT).slice(1)], // the tempo
    ...[0, PROGRAM, 0], // the grand piano
  ];
  let previous = 0;
  for (const { tick, bytes } of events) {
    track.push(...variableLength(tick - previous), ...bytes);
    previous = tick;
  }
  track.push(0, 0xff, 0x2f, 0); // the end of the track

  return new Uint8Array([
    ...ascii("MThd"),
    ...fourBytes(6),
    ...[0, 0], // format 0: one track
    ...[0, 1], // one track
    ...[TICKS_PER_BEAT >> 8, TICKS_PER_BEAT & 0xff],
    ...ascii("MTrk"),
    ...fourBytes(track.length),
    ...track,
  ]);
}
