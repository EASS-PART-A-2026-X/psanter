import { useEffect, useRef, useState } from "react";
import type { CSSProperties } from "react";
import { KEYS } from "../api.ts";
import type { Chord, ChordMap } from "../api.ts";
import NextChordNotes from "../NextChordNotes.tsx";
import {
  COMPUTER_KEYS,
  FIRST_KEY,
  ageOf,
  isBlack,
  layoutOf,
  noteName,
  plainName,
  useMedia,
} from "../pianoKeys.ts";
import { EFFECTS, draw, step } from "./effects.ts";
import type { MoodEffect, Particle } from "./effects.ts";

const PHONE = "(max-width: 640px)";
const STILL = "(prefers-reduced-motion: reduce)";
const LOW = 60; // C4: the keys shown start here
const HEAD = 160; // px of room above the keys, where the effects rise
const MOST_SPECKS = 400; // a cap, so a slow computer never falls behind

type Props = {
  chordMap: ChordMap;
  /** False while the visitor has paused it, or while it is out of sight. */
  playing: boolean;
  /** A visitor tried to play it: a press on the keys, or one of the app's
   * letter keys. `at` is where, in the window's px (clientX and clientY). */
  onTry: (at: { x: number; y: number }) => void;
  /** False while the account window is open: its fields are the page's only
   * ones, so typing there is only typing. */
  listening: boolean;
};

/** A speck on the canvas, with the mood it came from: after a change of mood
 * the last mood's specks finish as they started, in their own colour. */
type Live = { speck: Particle; effect: MoodEffect; ink: number[] };

/** The chord on the keys: whether its keys are still down, and how many chords
 * so far (a new count is a new chord, even when it is the same one again). */
type Now = { chord: Chord; down: boolean; count: number };

const pick = <T,>(list: T[]) => list[Math.floor(Math.random() * list.length)];
const rand = ([low, high]: [number, number]) =>
  low + Math.random() * (high - low);

/** The same note on the keys shown, an octave up or down if need be. */
function shown(note: number, first: number, last: number): number {
  let key = note;
  while (key < first) key += 12;
  while (key > last) key -= 12;
  return key;
}

/** The mood's ink as [red, green, blue], from the canvas's own CSS colour. */
function inkOf(element: HTMLElement): number[] {
  const numbers = getComputedStyle(element).color.match(/[\d.]+/g) ?? [];
  return numbers.slice(0, 3).map(Number);
}

/** The landing page's keyboard. It plays the mood's chords by itself, without a
 * sound: first the home chord, then, again and again, one of the three good next
 * chords that are marked on the keys. Each mood shows its chords with its own
 * effect (effects.ts). Visitors don't play it: the app is for that, and a try
 * at its keys draws arrows to Start playing (Landing.tsx). */
function ShowKeys({ chordMap, playing, onTry, listening }: Props) {
  const phone = useMedia(PHONE);
  const still = useMedia(STILL);
  const layout = layoutOf(LOW, LOW + (phone ? 12 : 24), phone ? 0.72 : 0.64);
  const first = layout.keys[0];
  const last = layout.keys[layout.keys.length - 1];
  const [now, setNow] = useState<Now | null>(null);
  // Where the walk is, read by its timer at once, without waiting for a render.
  const walk = useRef<{ map: ChordMap; chord: Chord } | null>(null);
  const board = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const specks = useRef<Live[]>([]);
  const drawing = useRef(0); // the animation frame asked for, or 0
  const effect = EFFECTS[chordMap.mode];
  const nameOf = (note: number) => noteName(chordMap.note_names, note);

  // The walk. A new mood starts again from its home chord in octave 4.
  useEffect(() => {
    if (!playing) return;
    const timers: number[] = [];
    const later = (ms: number, then: () => void) =>
      timers.push(window.setTimeout(then, ms));
    function play() {
      const before = walk.current?.map === chordMap ? walk.current.chord : null;
      const press =
        before === null
          ? LOW + KEYS.indexOf(chordMap.key)
          : shown(pick(before.next_chords).press, first, last);
      const chord = chordMap.chords[press - FIRST_KEY];
      walk.current = { map: chordMap, chord };
      setNow((was) => ({ chord, down: true, count: (was?.count ?? 0) + 1 }));
      // The keys come up a little before the next chord, so each one shows.
      const wait = rand(EFFECTS[chordMap.mode].every);
      later(wait * 0.75, () => setNow((was) => was && { ...was, down: false }));
      later(wait, play);
    }
    later(walk.current ? 300 : 700, play);
    return () => timers.forEach((timer) => clearTimeout(timer));
  }, [chordMap, playing, first, last]);

  // The canvas keeps a pixel for each screen pixel (up to 2 per CSS px).
  useEffect(() => {
    const paper = canvas.current;
    if (!paper) return;
    const fit = () => {
      const ratio = Math.min(2, window.devicePixelRatio || 1);
      paper.width = paper.clientWidth * ratio;
      paper.height = paper.clientHeight * ratio;
      paper.getContext("2d")?.setTransform(ratio, 0, 0, ratio, 0, 0);
    };
    fit();
    const watch = new ResizeObserver(fit);
    watch.observe(paper);
    return () => {
      watch.disconnect();
      cancelAnimationFrame(drawing.current);
      drawing.current = 0;
    };
  }, []);

  /** Draws every speck, frame after frame, until the last one has gone. */
  function startDrawing() {
    if (drawing.current) return;
    let then = performance.now();
    const frame = (time: number) => {
      const paper = canvas.current;
      const ctx = paper?.getContext("2d");
      if (!paper || !ctx) {
        drawing.current = 0;
        return;
      }
      const dt = Math.min(0.05, (time - then) / 1000); // a slow frame moves less
      then = time;
      ctx.clearRect(0, 0, paper.width, paper.height);
      specks.current = specks.current.filter(
        ({ speck }) => speck.age < speck.life,
      );
      for (const { speck, effect, ink } of specks.current) {
        step(speck, effect, dt);
        draw(ctx, speck, ink);
      }
      drawing.current = specks.current.length
        ? requestAnimationFrame(frame)
        : 0;
    };
    drawing.current = requestAnimationFrame(frame);
  }

  // A new chord: the mood's effect, unless the visitor asked for less motion.
  useEffect(() => {
    const keys = board.current;
    const paper = canvas.current;
    if (!now?.down || still || !keys || !paper) return;
    // Where the chord's keys are, in the canvas's px. The keys sit inside the
    // keyboard's frame, and the canvas starts HEAD px above the keyboard.
    const inner = keys.clientWidth;
    const middles = now.chord.notes
      .filter((note) => note >= first && note <= last)
      .map((note) => keys.clientLeft + (layout.centerOf(note) / 100) * inner);
    const ink = inkOf(paper);
    const burst = effect.burst({
      keys: middles,
      top: HEAD + keys.clientTop,
      bottom: HEAD + keys.clientTop + keys.clientHeight,
      keyWidth: (layout.whiteWidth / 100) * inner,
      width: paper.clientWidth,
    });
    specks.current = [
      ...specks.current,
      ...burst.map((speck) => ({ speck, effect, ink })),
    ].slice(-MOST_SPECKS);
    const move = effect.move;
    if (move) {
      const targets =
        move.on === "keyboard"
          ? [keys]
          : [...keys.querySelectorAll(".key.sounding, .key.pressed")];
      for (const target of targets) {
        target.animate(move.frames, {
          duration: move.ms,
          easing: move.easing ?? "ease-out",
        });
      }
    }
    startDrawing();
    // Once for each new chord.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [now?.count]);

  // The app's letter keys, from the same key as in the app (A is C4, as here), or
  // the same note in the octave shown. This runs after every draw, so it always
  // sees the keys as they are now.
  useEffect(() => {
    if (!listening) return;
    function onKeyDown(event: KeyboardEvent) {
      if (!(event.code in COMPUTER_KEYS)) return;
      if (event.repeat || event.ctrlKey || event.metaKey || event.altKey)
        return;
      const note = shown(LOW + COMPUTER_KEYS[event.code], first, last);
      const key = board.current?.children[layout.keys.indexOf(note)];
      if (!key) return;
      const box = key.getBoundingClientRect();
      if (box.bottom < 0 || box.top > window.innerHeight) return; // out of sight
      onTry({
        x: box.left + box.width / 2,
        y: box.top + box.height * (isBlack(note) ? 0.6 : 0.72),
      });
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  });

  const down = now?.down ? now.chord : null;
  const sounding = new Set(down?.notes ?? []);
  // The good next chords, marked 1, 2 and 3 on their keys as in the app: on the
  // keys shown, where the walk will play them.
  const next = (now?.chord.next_chords ?? []).map((chord) => ({
    ...chord,
    press: shown(chord.press, first, last),
  }));
  const nextNumbers = new Map(next.map((chord, i) => [chord.press, i + 1]));

  return (
    <div className="show">
      {/* Shown for the eye; a screen reader gets the keyboard's label instead
          of a new chord every second or two. */}
      <div className="kb-say" aria-hidden="true">
        <p className="readout">
          {now && (
            <span className="now" key={now.count}>
              <span className="role">{now.chord.role}</span>
              <span className="numeral">{now.chord.numeral}</span>
              <span className="notes">
                {now.chord.notes.map(nameOf).join(" ")}
              </span>
            </span>
          )}
        </p>
      </div>
      <div className="show-stage">
        <canvas ref={canvas} className="show-canvas" aria-hidden="true" />
        <div
          ref={board}
          className="keys"
          data-mood={chordMap.mode}
          role="img"
          aria-label={`A keyboard, ${plainName(first)} to ${plainName(last)}, playing ${chordMap.scale} chords by itself, without sound`}
          // A press on the keys: they don't play, so the page points to the app.
          onPointerDown={(event) => {
            if (event.button === 0)
              onTry({ x: event.clientX, y: event.clientY });
          }}
        >
          {layout.keys.map((note) => {
            const black = isBlack(note);
            const state =
              down?.pressed === note
                ? "pressed"
                : sounding.has(note)
                  ? "sounding"
                  : "";
            const nextNumber = nextNumbers.get(note);
            return (
              <span
                key={note}
                className={`key ${black ? "black" : "white"} ${state} ${nextNumber ? "next" : ""}`}
                style={
                  {
                    left: `${layout.leftOf(note)}%`,
                    width: `${black ? layout.blackWidth : layout.whiteWidth}%`,
                    "--age": black ? undefined : ageOf(note).toFixed(2),
                  } as CSSProperties
                }
              >
                {nextNumber && (
                  <span className="next-number">{nextNumber}</span>
                )}
                <span className="key-label">
                  {note % 12 === 0 ? plainName(note) : ""}
                </span>
              </span>
            );
          })}
        </div>
      </div>
      {now && (
        <div aria-hidden="true">
          <NextChordNotes
            next={next}
            centerOf={layout.centerOf}
            nameOf={nameOf}
          />
        </div>
      )}
    </div>
  );
}

export default ShowKeys;
