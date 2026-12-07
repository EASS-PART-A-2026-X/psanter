import { useEffect, useRef, useState } from "react";
import type { CSSProperties, PointerEvent } from "react";
import type { ChordMap } from "./api.ts";
import type { Choice } from "./instruments.ts";
import LayerMenu from "./LayerMenu.tsx";
import NextChordNotes from "./NextChordNotes.tsx";
import RecordControl from "./RecordControl.tsx";
import RetryAlert from "./RetryAlert.tsx";
import SoundMenu from "./SoundMenu.tsx";
import {
  NORMAL_STRENGTH,
  playChord,
  releaseChord,
  wakeAudio,
} from "./sound.ts";
import type { SoundSettings, Voice } from "./sound.ts";

// Notes are MIDI numbers, as in the backend: C4 is 60. The map covers C2 to C7.
const FIRST_KEY = 36;
const LAST_KEY = 96;
const BLACK_KEYS = [1, 3, 6, 8, 10]; // places in the octave, counted from C
const LOWEST_OCTAVE = 2;
const HIGHEST_OCTAVE = 5;
const SOFTEST_CLICK = 40; // a click at the very top of a key

// The computer keys that play, as piano keys above the C of the chosen octave:
// the row A to ; is the white keys, and W E T Y U O P are the black keys between.
// They are named by their place on the keyboard (event.code), not by the letter
// they type, so they work with Caps Lock, with Shift, and in a Hebrew layout.
const COMPUTER_KEYS: Record<string, number> = {
  KeyA: 0,
  KeyW: 1,
  KeyS: 2,
  KeyE: 3,
  KeyD: 4,
  KeyF: 5,
  KeyT: 6,
  KeyG: 7,
  KeyY: 8,
  KeyH: 9,
  KeyU: 10,
  KeyJ: 11,
  KeyK: 12,
  KeyO: 13,
  KeyL: 14,
  KeyP: 15,
  Semicolon: 16,
};

// The number keys play the three good next chords, in the order they are
// numbered under the keyboard. The number pad works too.
const NEXT_CHORD_KEYS: Record<string, number> = {
  Digit1: 0,
  Digit2: 1,
  Digit3: 2,
  Numpad1: 0,
  Numpad2: 1,
  Numpad3: 2,
};

/** A note's name in the chord map's scale (`names` is its note_names): 68 is "G#4"
 * in D Lydian and "Ab4" in C Major. The octave number goes with the letter, as on
 * sheet music, so where the scale has B# or Cb, 60 is "B#3" and 71 is "Cb5". */
function noteName(names: string[], note: number): string {
  const name = names[note % 12];
  const octave = Math.floor(note / 12) - 1;
  if (note % 12 === 0 && name.startsWith("B")) return `${name}${octave - 1}`;
  if (note % 12 === 11 && name.startsWith("C")) return `${name}${octave + 1}`;
  return `${name}${octave}`;
}

/** How aged a white key's ivory looks, from 0 to 1. Worked out from the note
 * itself, so each key keeps its own tint on every visit. */
function ageOf(note: number): number {
  return (Math.imul(note + 1, 0x9e3779b1) >>> 0) / 2 ** 32;
}

/** A C's name whatever the scale, such as "C2": for the keyboard's own label. */
const plainName = (c: number) => `C${Math.floor(c / 12) - 1}`;

/** "KeyA" is shown as "a", "Semicolon" as ";". */
const letterOf = (code: string) =>
  code === "Semicolon" ? ";" : code.slice(3).toLowerCase();

const isBlack = (note: number) => BLACK_KEYS.includes(note % 12);

const pianoNames = (access: MIDIAccess) =>
  [...access.inputs.values()].map((input) => input.name ?? "a MIDI device");

const ALL_KEYS: number[] = [];
for (let note = FIRST_KEY; note <= LAST_KEY; note++) ALL_KEYS.push(note);
const WHITE_KEYS = ALL_KEYS.filter((note) => !isBlack(note));
const whitesBelow = (note: number) =>
  WHITE_KEYS.filter((white) => white < note).length;

// On a phone or a tablet, 61 keys would be too narrow for a finger. A narrower
// screen shows a window of the keyboard instead, from the C of the chosen octave
// up: one octave on a phone, two on a tablet. Octave down and Octave up move it.
const PHONE = "(max-width: 640px)";
const TABLET = "(max-width: 1100px)";
const LAST_C_OCTAVE = 7; // C7, the last key, is the C of octave 7

// A touch screen has no letter keys to print on the piano keys.
const TOUCH = "(hover: none)";

/** True while the screen matches a media query, and again each time that changes. */
function useMedia(media: string): boolean {
  const [matches, setMatches] = useState(
    () => window.matchMedia(media).matches,
  );
  useEffect(() => {
    const query = window.matchMedia(media);
    const change = () => setMatches(query.matches);
    query.addEventListener("change", change);
    return () => query.removeEventListener("change", change);
  }, [media]);
  return matches;
}

/** The keys on screen, first to last, and where each one goes: in percent of the
 * keyboard's width, counted from the first key shown. A black key sits on the line
 * between two white keys, `blackShare` of a white key wide. A key outside the keys
 * shown gets a place below 0 or above 100, so a next chord there can say which way
 * it is. */
function layoutOf(first: number, last: number, blackShare: number) {
  const whites = WHITE_KEYS.filter((white) => white >= first && white <= last);
  const whiteWidth = 100 / whites.length;
  const offset = whitesBelow(first);
  const leftOf = (note: number) =>
    (whitesBelow(note) - offset) * whiteWidth -
    (isBlack(note) ? (whiteWidth * blackShare) / 2 : 0);
  const centerOf = (note: number) =>
    (whitesBelow(note) - offset + (isBlack(note) ? 0 : 0.5)) * whiteWidth;
  return {
    keys: ALL_KEYS.filter((note) => note >= first && note <= last),
    whiteWidth,
    blackWidth: whiteWidth * blackShare,
    leftOf,
    centerOf,
  };
}

/** A click low on a key is a hard hit, and high on it a soft one. */
function strengthOfClick(event: PointerEvent<HTMLButtonElement>): number {
  const box = event.currentTarget.getBoundingClientRect();
  const down = (event.clientY - box.top) / box.height; // 0 at the top, 1 at the bottom
  const inside = Math.min(1, Math.max(0, down));
  return Math.round(SOFTEST_CLICK + inside * (127 - SOFTEST_CLICK));
}

type Props = {
  chordMap: ChordMap;
  settings: SoundSettings;
  /** When on, notes keep ringing after the key is released. */
  sustainPedal: boolean;
  /** Why the chords can't be used right now, or null. The keys are hidden
   * meanwhile, but the octave and the MIDI piano stay as they are. */
  problem: string | null;
  /** Ask for the chords again, after a problem. */
  onRetry: () => Promise<unknown>;
  /** A chord was played: the page moves on from "Play" as the next step. */
  onPlay?: () => void;
  /** The Sound or Layer menu changed the sound on the table. Without it there is
   * no tools row under the keys, as on the landing page. */
  onChoice?: (change: Partial<Choice>) => void;
  /** How many octaves a wide screen shows, from the C of the chosen octave up.
   * Without it, a wide screen shows the whole keyboard. */
  octaves?: number;
};

/** The piano: plays the chord map's chord for each key, from the mouse, the
 * computer keys or a connected MIDI piano. */
function Keyboard({
  chordMap,
  settings,
  sustainPedal,
  problem,
  onRetry,
  onPlay,
  onChoice,
  octaves,
}: Props) {
  const phone = useMedia(PHONE);
  const tablet = useMedia(TABLET);
  const touch = useMedia(TOUCH);
  // How many octaves show at once: null for the whole keyboard.
  const span = phone ? 1 : tablet ? 2 : (octaves ?? null);
  // Which piano key each source holds down. A source is one computer key, one
  // mouse pointer or one MIDI key, so several can play at once.
  const [held, setHeld] = useState<Record<string, number>>({});
  // The last key played, and how many chords so far: a new count starts the
  // readout's small pop again, even for the same key.
  const [last, setLast] = useState<{
    pressed: number;
    count: number;
  } | null>(null);
  const [chosenOctave, setOctave] = useState(4);
  // A window of the keyboard goes up until it ends on C7: a phone's octave can be
  // C6 to C7. The whole keyboard's letter row starts at most at C5, so its 17 keys
  // end inside the keyboard.
  const highestOctave = span ? LAST_C_OCTAVE - span : HIGHEST_OCTAVE;
  const octave = Math.min(chosenOctave, highestOctave);
  // The names of the connected MIDI pianos. null: MIDI was not asked for yet.
  const [midiPianos, setMidiPianos] = useState<string[] | null>(null);
  const [midiNote, setMidiNote] = useState(""); // what to tell the user about MIDI
  const midi = useRef<MIDIAccess | null>(null); // the browser's MIDI connection
  // The sounding notes of each source. Not state: the screen does not show them.
  const voices = useRef(new Map<string, Voice[]>());
  // A MIDI piano's own sustain pedal, and the notes it keeps ringing meanwhile.
  const pedalDown = useRef(false);
  const waitingForPedal = useRef<Voice[][]>([]);

  const chordOf = (pressed: number) => chordMap.chords[pressed - FIRST_KEY];
  const nameOf = (note: number) => noteName(chordMap.note_names, note);

  /** Returns false when the key is outside the chord map and nothing was played. */
  function noteOn(source: string, pressed: number, strength: number): boolean {
    if (pressed < FIRST_KEY || pressed > LAST_KEY) return false;
    if (problem) return true; // the chord map is out of date: play nothing
    if (voices.current.has(source)) return true; // already down
    voices.current.set(
      source,
      playChord(chordOf(pressed).notes, settings, strength),
    );
    setHeld((before) => ({ ...before, [source]: pressed }));
    setLast((before) => ({
      pressed,
      count: (before?.count ?? 0) + 1,
    }));
    onPlay?.();
    return true;
  }

  function noteOff(source: string) {
    const sounding = voices.current.get(source);
    if (!sounding) return;
    voices.current.delete(source);
    if (sustainPedal) {
      // The preset's pedal is always down: the notes ring out by themselves.
    } else if (pedalDown.current) {
      waitingForPedal.current.push(sounding);
    } else {
      releaseChord(sounding);
    }
    setHeld((before) => {
      const after = { ...before };
      delete after[source];
      return after;
    });
  }

  function movePedal(down: boolean) {
    pedalDown.current = down;
    if (down) return;
    for (const group of waitingForPedal.current) releaseChord(group);
    waitingForPedal.current = [];
  }

  async function connectMidi() {
    wakeAudio(); // this click lets the browser play the piano's first note
    if (!("requestMIDIAccess" in navigator)) {
      setMidiNote("This browser can't use MIDI. Chrome and Edge can.");
      return;
    }
    try {
      midi.current = await navigator.requestMIDIAccess();
      setMidiPianos(pianoNames(midi.current));
      setMidiNote("");
    } catch {
      setMidiNote(
        "The browser did not allow MIDI. Allow it for this page and try again.",
      );
    }
  }

  // The computer keys and the MIDI piano. This runs after every draw, so the
  // handlers always use the current chord map, sound settings and octave.
  useEffect(() => {
    function onKeyDown(event: KeyboardEvent) {
      const tag = (event.target as HTMLElement).tagName;
      // Typing in a form field must not play notes.
      if (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA") return;
      if (event.repeat || event.ctrlKey || event.metaKey || event.altKey)
        return;
      if (event.code in NEXT_CHORD_KEYS) {
        // The suggestions of the chord played last; none before the first chord.
        const next =
          last &&
          chordOf(last.pressed).next_chords[NEXT_CHORD_KEYS[event.code]];
        if (!next) return;
        event.preventDefault();
        noteOn(`key-${event.code}`, next.press, NORMAL_STRENGTH);
      } else if (event.code in COMPUTER_KEYS) {
        event.preventDefault();
        noteOn(
          `key-${event.code}`,
          12 * (octave + 1) + COMPUTER_KEYS[event.code],
          NORMAL_STRENGTH,
        );
      }
    }
    function onKeyUp(event: KeyboardEvent) {
      if (event.code in COMPUTER_KEYS || event.code in NEXT_CHORD_KEYS)
        noteOff(`key-${event.code}`);
    }
    // If the window loses focus, the key-up never arrives: let go of everything.
    function onBlur() {
      for (const source of [...voices.current.keys()]) noteOff(source);
      movePedal(false);
    }
    // A MIDI message is three numbers: what happened, which key, how hard.
    function onMidiMessage(event: MIDIMessageEvent) {
      if (!event.data || event.data.length < 3) return;
      const [status, key, value] = event.data;
      const kind = status & 0xf0; // the lower half of the first number is the channel
      if (kind === 0x90 && value > 0) {
        const played = noteOn(`midi-${key}`, key, value);
        setMidiNote(
          played ? "" : "Keys below C2 or above C7 play nothing for now.",
        );
      } else if (kind === 0x80 || kind === 0x90) {
        noteOff(`midi-${key}`); // a note-on with strength 0 also means "released"
      } else if (kind === 0xb0 && key === 64) {
        movePedal(value >= 64); // controller 64 is the sustain pedal
      }
    }
    // A piano plugged in or pulled out later: list the pianos again. The new
    // draw runs this effect again, which starts listening to the new one. A piano
    // that was pulled out can't say "released" any more, so let go of its keys.
    function onMidiChange() {
      if (!access) return;
      setMidiPianos(pianoNames(access));
      for (const source of [...voices.current.keys()]) {
        if (source.startsWith("midi-")) noteOff(source);
      }
      movePedal(false);
    }
    window.addEventListener("keydown", onKeyDown);
    window.addEventListener("keyup", onKeyUp);
    window.addEventListener("blur", onBlur);
    const access = midi.current;
    const inputs = access ? [...access.inputs.values()] : [];
    for (const input of inputs) input.onmidimessage = onMidiMessage;
    if (access) access.onstatechange = onMidiChange;
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      window.removeEventListener("keyup", onKeyUp);
      window.removeEventListener("blur", onBlur);
      for (const input of inputs) input.onmidimessage = null;
      if (access) access.onstatechange = null;
    };
  });

  // When the keyboard leaves the page, stop whatever still sounds.
  useEffect(() => {
    const sounding = voices.current;
    const waiting = waitingForPedal;
    return () => {
      for (const group of sounding.values()) releaseChord(group);
      for (const group of waiting.current) releaseChord(group);
      sounding.clear();
      waiting.current = [];
    };
  }, []);

  // What to light up: the keys held down, every note of their chords, and the
  // three next chords after the last key played.
  const pressedKeys = new Set(Object.values(held));
  const soundingNotes = new Set(
    Object.values(held).flatMap((pressed) => chordOf(pressed).notes),
  );
  const lastChord = last === null ? null : chordOf(last.pressed);
  const nextNumbers = new Map(
    lastChord?.next_chords.map((next, index) => [next.press, index + 1]),
  );
  const lowestLetterNote = 12 * (octave + 1);
  const letters = new Map(
    Object.entries(COMPUTER_KEYS).map(([code, above]) => [
      lowestLetterNote + above,
      letterOf(code),
    ]),
  );
  // On a phone or a tablet a black key is a little wider than on a piano, so a
  // finger can hit it: at least 24 px, the smallest target WCAG allows.
  const layout = span
    ? layoutOf(lowestLetterNote, lowestLetterNote + 12 * span, 0.72)
    : layoutOf(FIRST_KEY, LAST_KEY, 0.64);
  const firstShown = layout.keys[0];
  const lastShown = layout.keys[layout.keys.length - 1];

  return (
    <div className="keyboard-panel">
      {problem && <RetryAlert message={problem} onRetry={onRetry} />}
      {/* Room for the line from the start, so the keys never move when the
          first chord is named. */}
      <div className="kb-say">
        <p className="readout" role="status" hidden={problem !== null}>
          {lastChord === null || last === null ? (
            <span className="idle-hint">
              <span className="on-keys">
                Press <kbd>A</kbd>–<kbd>;</kbd> or click a key to hear a chord.
              </span>
              <span className="on-touch">Tap a key to hear a chord.</span>
            </span>
          ) : (
            <>
              {/* Shown big for the eye; the sentence after it is what a screen
                  reader says. Plain words first: what the chord does in its
                  scale, from the chord map. The Roman numeral follows, small,
                  for those who know it. */}
              <span className="now" key={last.count} aria-hidden="true">
                <span className="role">{lastChord.role}</span>
                <span className="numeral">{lastChord.numeral}</span>
                <span className="notes">
                  {lastChord.notes.map(nameOf).join(" ")}
                </span>
                {lastChord.pressed !== lastChord.root && (
                  <span
                    className="snap"
                    title={`${nameOf(lastChord.pressed)} isn't in ${chordMap.scale}, so the nearest chord that fits plays.`}
                  >
                    nearest chord
                  </span>
                )}
              </span>
              <span className="sr-only">
                {(lastChord.pressed === lastChord.root
                  ? `${nameOf(lastChord.pressed)}: `
                  : `${nameOf(lastChord.pressed)} is not in ${chordMap.scale}, so it plays the chord of ${nameOf(lastChord.root)}: `) +
                  `${lastChord.role}, chord ${lastChord.numeral} in ${chordMap.scale}, notes ${lastChord.notes.map(nameOf).join(" ")}`}
              </span>
            </>
          )}
        </p>
      </div>

      <div
        className="keys"
        role="group"
        aria-label={`Piano keys, ${plainName(firstShown)} to ${plainName(lastShown)}`}
        hidden={problem !== null}
      >
        {layout.keys.map((note) => {
          const black = isBlack(note);
          const letter = letters.get(note);
          const cName = note % 12 === 0 ? nameOf(note) : "";
          const state = pressedKeys.has(note)
            ? "pressed"
            : soundingNotes.has(note)
              ? "sounding"
              : "";
          const nextNumber = nextNumbers.get(note);
          const release = (event: PointerEvent<HTMLButtonElement>) =>
            noteOff(`pointer-${event.pointerId}`);
          return (
            <button
              key={note}
              type="button"
              tabIndex={-1} // played with the mouse or the letter keys, not Tab
              className={`key ${black ? "black" : "white"} ${state} ${nextNumber ? "next" : ""}`}
              style={
                {
                  left: `${layout.leftOf(note)}%`,
                  width: `${black ? layout.blackWidth : layout.whiteWidth}%`,
                  "--age": black ? undefined : ageOf(note).toFixed(2),
                } as CSSProperties
              }
              aria-label={nameOf(note)}
              aria-pressed={pressedKeys.has(note)}
              data-sounding={soundingNotes.has(note)}
              onPointerDown={(event) => {
                if (event.button !== 0) return; // not the right or middle button
                // Keep getting this pointer's events, even if it slides off the key.
                event.currentTarget.setPointerCapture(event.pointerId);
                noteOn(
                  `pointer-${event.pointerId}`,
                  note,
                  strengthOfClick(event),
                );
              }}
              onPointerUp={release}
              onPointerCancel={release}
              onLostPointerCapture={release}
            >
              {nextNumber && <span className="next-number">{nextNumber}</span>}
              {/* The computer key that plays it, or else the C's name. A touch
                  screen has no letter keys: it shows the C's name only. */}
              <span className="key-label">
                {touch ? cName : (letter ?? cName)}
              </span>
            </button>
          );
        })}
      </div>

      {/* Under the keys, each good next chord is written below its own key. */}
      {lastChord !== null && !problem && (
        <NextChordNotes
          next={lastChord.next_chords}
          centerOf={layout.centerOf}
          nameOf={nameOf}
        />
      )}

      {onChoice && (
        <div className="kb-tools">
          <SoundMenu
            value={settings.instrument}
            onChange={(instrument) => onChoice({ instrument })}
          />
          <LayerMenu choice={settings} onChange={onChoice} />

          <div className="octave">
            <button
              type="button"
              onClick={() => setOctave(octave - 1)}
              disabled={octave === LOWEST_OCTAVE}
            >
              Octave down
            </button>
            <button
              type="button"
              onClick={() => setOctave(octave + 1)}
              disabled={octave === highestOctave}
            >
              Octave up
            </button>
            {/* The letters are printed on the keys; this says the same for a screen reader. */}
            <span className="sr-only">
              The letter keys A to ; play {nameOf(lowestLetterNote)} to{" "}
              {nameOf(lowestLetterNote + 16)}. The number keys 1, 2 and 3 play
              the good next chords.
            </span>
          </div>

          <div className="midi">
            <button type="button" onClick={connectMidi}>
              Connect a MIDI piano
            </button>
            <span role="status">
              {midiNote ||
                (midiPianos === null
                  ? "" // nothing to say until a piano is asked for
                  : midiPianos.length > 0
                    ? `Connected: ${midiPianos.join(", ")}`
                    : "No MIDI piano found. Plug it in: it connects by itself.")}
            </span>
          </div>

          <RecordControl />
        </div>
      )}
    </div>
  );
}

export default Keyboard;
