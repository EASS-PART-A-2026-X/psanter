import { useEffect, useRef, useState } from "react";
import type { CSSProperties, PointerEvent } from "react";
import type { ChordMap } from "./api.ts";
import {
  COMPUTER_KEYS,
  FIRST_KEY,
  LAST_KEY,
  ageOf,
  isBlack,
  layoutOf,
  noteName,
  plainName,
  useMedia,
} from "./pianoKeys.ts";
import Hint from "./Hint.tsx";
import { isGuitar } from "./instruments.ts";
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
import { read, write } from "./storage.ts";
import type { TakeStage } from "./tour.ts";

const LOWEST_OCTAVE = 2;
const HIGHEST_OCTAVE = 5;
const SOFTEST_CLICK = 40; // a click at the very top of a key
// A MIDI sustain pedal sends 0 to 127 for how far down it is. A plain footswitch
// only sends 0 and 127; a half-damper pedal sends the values between too. The ends
// of its travel count as fully up and fully down: a pedal at rest may send a little.
const PEDAL_UP = 8; // this or less: up
const PEDAL_DOWN = 120; // this or more: all the way down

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

// B turns the arpeggio on and off: B for "broken chord", the other name for an
// arpeggio. It is on the bottom row, away from the letters that play keys. The
// choice is this browser's, like the colour theme: a preset doesn't save it.
const ARPEGGIO_KEY = "KeyB";
const ARPEGGIO_STORE = "psanter-arpeggio";
// Whether the guitars play with fret noise: this browser's choice too. On at first.
const FRET_NOISE_STORE = "psanter-fret-noise";

/** "KeyA" is shown as "a", "Semicolon" as ";". */
const letterOf = (code: string) =>
  code === "Semicolon" ? ";" : code.slice(3).toLowerCase();

const pianoNames = (access: MIDIAccess) =>
  [...access.inputs.values()].map((input) => input.name ?? "a MIDI device");

// On a phone or a tablet, 61 keys would be too narrow for a finger. A narrower
// screen shows a window of the keyboard instead, from the C of the chosen octave
// up: one octave on a phone, two on a tablet. Octave down and Octave up move it.
const PHONE = "(max-width: 640px)";
const TABLET = "(max-width: 1100px)";
const LAST_C_OCTAVE = 7; // C7, the last key, is the C of octave 7

// A touch screen has no letter keys to print on the piano keys.
const TOUCH = "(hover: none)";

/** How far down a MIDI sustain pedal is, from 0 (up) to 1 (all the way down). */
function pedalDepth(value: number): number {
  const depth = (value - PEDAL_UP) / (PEDAL_DOWN - PEDAL_UP);
  return Math.min(1, Math.max(0, depth));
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
  /** A chord was played: the page moves on from "Play" as the next step. `good`:
   * it was one of the good next chords after the one before. */
  onPlay?: (good: boolean) => void;
  /** The Sound or Layer menu changed the sound on the table. */
  onChoice: (change: Partial<Choice>) => void;
  /** Where the player's recording is, each time that changes. */
  onTake?: (stage: TakeStage) => void;
  /** The player saved a take to a file. */
  onTakeSaved?: () => void;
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
  onTake,
  onTakeSaved,
}: Props) {
  const phone = useMedia(PHONE);
  const tablet = useMedia(TABLET);
  const touch = useMedia(TOUCH);
  // How many octaves show at once: null for the whole keyboard.
  const span = phone ? 1 : tablet ? 2 : null;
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
  // A MIDI piano's own sustain pedal: how far down it is, 0 (up) to 1 (down), and
  // the notes it keeps ringing meanwhile.
  const pedal = useRef(0);
  const waitingForPedal = useRef<Voice[][]>([]);
  // On: the strum goes up the chord and back down. Strum sets how far apart the
  // notes are, so at 0 there is no arpeggio: the switch is greyed out, and keeps
  // its choice for when Strum goes up again.
  const [arpeggio, setArpeggio] = useState(() => read(ARPEGGIO_STORE) === "on");
  const strummed = settings.strum_ms > 0;
  // For screen readers: B changes it without moving the focus to the button.
  const [arpeggioSaid, setArpeggioSaid] = useState("");
  // Only the guitars have fret noise, so its switch shows only when one is the sound
  // or the layer.
  const [fretNoise, setFretNoise] = useState(
    () => read(FRET_NOISE_STORE) !== "off",
  );
  const guitar = isGuitar(settings.instrument) || isGuitar(settings.layer);

  const chordOf = (pressed: number) => chordMap.chords[pressed - FIRST_KEY];
  const nameOf = (note: number) => noteName(chordMap.note_names, note);

  /** Returns false when the key is outside the chord map and nothing was played. */
  function noteOn(source: string, pressed: number, strength: number): boolean {
    if (pressed < FIRST_KEY || pressed > LAST_KEY) return false;
    if (problem) return true; // the chord map is out of date: play nothing
    if (voices.current.has(source)) return true; // already down
    voices.current.set(
      source,
      playChord(
        chordOf(pressed).notes,
        settings,
        strength,
        arpeggio,
        fretNoise,
      ),
    );
    setHeld((before) => ({ ...before, [source]: pressed }));
    setLast((before) => ({
      pressed,
      count: (before?.count ?? 0) + 1,
    }));
    const good =
      last !== null &&
      chordOf(last.pressed).next_chords.some((next) => next.press === pressed);
    onPlay?.(good);
    return true;
  }

  function noteOff(source: string) {
    const sounding = voices.current.get(source);
    if (!sounding) return;
    voices.current.delete(source);
    if (sustainPedal) {
      // The preset's pedal is always down: the notes ring out by themselves.
    } else if (pedal.current > 0) {
      // Held by the piano's pedal: all the way down, the notes ring until it
      // comes up; partly down, they fade, more slowly than a release.
      waitingForPedal.current.push(sounding);
      if (pedal.current < 1) releaseChord(sounding, pedal.current);
    } else {
      releaseChord(sounding);
    }
    setHeld((before) => {
      const after = { ...before };
      delete after[source];
      return after;
    });
  }

  function toggleArpeggio() {
    if (!strummed) {
      setArpeggioSaid("Strum is at 0, so there is no arpeggio.");
      return;
    }
    const on = !arpeggio;
    setArpeggio(on);
    write(ARPEGGIO_STORE, on ? "on" : "off");
    setArpeggioSaid(on ? "Arpeggio on" : "Arpeggio off");
  }

  function toggleFretNoise() {
    setFretNoise(!fretNoise);
    write(FRET_NOISE_STORE, fretNoise ? "off" : "on");
  }

  /** The pedal moved to `depth`, 0 (up) to 1 (down). Lifting it lets the notes it
   * holds fade sooner; all the way up, they fade as from a released key. */
  function movePedal(depth: number) {
    pedal.current = depth;
    if (depth === 1) return; // all the way down: they ring on
    for (const group of waitingForPedal.current) releaseChord(group, depth);
    if (depth === 0) waitingForPedal.current = [];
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
      if (event.code === ARPEGGIO_KEY) {
        event.preventDefault();
        toggleArpeggio();
      } else if (event.code in NEXT_CHORD_KEYS) {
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
      movePedal(0);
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
        movePedal(pedalDepth(value)); // controller 64 is the sustain pedal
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
      movePedal(0);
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
      <div className="kb-say" data-tour="readout">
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
        data-tour="keys"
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
              data-tour={note === lowestLetterNote ? "first-key" : undefined}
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
              {nextNumber && (
                <span className="next-number" data-tour={`next-${nextNumber}`}>
                  {nextNumber}
                </span>
              )}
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

      <div className="kb-tools">
        <SoundMenu
          value={settings.instrument}
          onChange={(instrument) => onChoice({ instrument })}
        />
        <LayerMenu choice={settings} onChange={onChoice} />

        <div className="arp">
          <button
            type="button"
            aria-pressed={arpeggio}
            aria-keyshortcuts="B"
            aria-describedby="arp-hint"
            disabled={!strummed}
            onClick={toggleArpeggio}
          >
            Arpeggio
          </button>
          {/* Just the word and its "?": a 1280 by 720 laptop shows the whole tools
              row on one line, under the keys, without scrolling. */}
          <Hint id="arp-hint" label="Arpeggio">
            Strums up the chord and back down, as far apart as Strum sets, so
            none at Strum 0. B turns it on and off too.
          </Hint>
          <span className="sr-only" role="status">
            {arpeggioSaid}
          </span>
        </div>

        {guitar && (
          <div className="fret-noise">
            <button
              type="button"
              aria-pressed={fretNoise}
              aria-describedby="fret-noise-hint"
              onClick={toggleFretNoise}
            >
              Fret noise
            </button>
            <Hint id="fret-noise-hint" label="Fret noise">
              The sounds of a guitarist's fingers: sliding to the next chord and
              letting the strings go.
            </Hint>
          </div>
        )}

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
            {nameOf(lowestLetterNote + 16)}. The number keys 1, 2 and 3 play the
            good next chords, and B turns the arpeggio on and off.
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

        <RecordControl onTake={onTake} onSaved={onTakeSaved} />
      </div>
    </div>
  );
}

export default Keyboard;
