import { useLayoutEffect, useRef, useState } from "react";
import type { NextChord } from "./api.ts";

const NOTE_WIDTH = 190; // px, at most; narrower keyboards get narrower notes
const GAP = 8; // px between two notes
const DROP = 12; // px: each line falls straight from its key this far, then bends
const TOP = 28; // px: where the notes start, under the keys

type Props = {
  /** The good next chords, best first, as the backend's chord map gives them. */
  next: NextChord[];
  /** Where a key's middle is, in percent of the keyboard's width: below 0 or
   * above 100 for a key to one side of the keys shown. */
  centerOf: (note: number) => number;
  /** A note's name ("F4"), said to screen readers, which can't follow the lines. */
  nameOf: (note: number) => string;
};

/** Where each note's middle goes, in px: right under its key when there is room;
 * otherwise pushed aside just enough, keeping the keys' left-to-right order, so
 * two notes never overlap and two lines never cross. */
function placeNotes(
  keys: number[],
  width: number,
  noteWidth: number,
): number[] {
  const order = keys.map((x, i) => ({ x, i })).sort((a, b) => a.x - b.x);
  const half = noteWidth / 2;
  const step = noteWidth + GAP;
  const middles = order.map(({ x }) => x);
  // Left to right: each note at least one step right of the one before.
  for (let k = 0; k < middles.length; k++) {
    const after = k > 0 ? middles[k - 1] + step : half;
    middles[k] = Math.max(middles[k], half, after);
  }
  // Right to left: none past the right edge, still a step apart.
  for (let k = middles.length - 1; k >= 0; k--) {
    const before =
      k < middles.length - 1 ? middles[k + 1] - step : width - half;
    middles[k] = Math.min(middles[k], width - half, before);
  }
  const placed = new Array<number>(keys.length);
  order.forEach(({ i }, k) => {
    placed[i] = middles[k];
  });
  return placed;
}

/** The good next chords, written under their own keys like pencil notes on a
 * score: the number that plays it (the key 1, 2 or 3) and what it does. */
function NextChordNotes({ next, centerOf, nameOf }: Props) {
  const list = useRef<HTMLOListElement>(null);
  const [width, setWidth] = useState(0);
  const [tallest, setTallest] = useState(0);

  // The notes are placed in px, so they follow the keyboard's width as it changes.
  useLayoutEffect(() => {
    const element = list.current;
    if (!element) return;
    const watch = new ResizeObserver(([entry]) =>
      setWidth(entry.contentRect.width),
    );
    watch.observe(element);
    return () => watch.disconnect();
  }, []);

  // The notes are placed absolutely, so the list takes the height of the tallest
  // one itself: a long reason wraps, and nothing below gets covered.
  useLayoutEffect(() => {
    const items = list.current?.querySelectorAll("li") ?? [];
    setTallest(Math.max(0, ...[...items].map((item) => item.offsetHeight)));
  }, [next, width]);

  // Three notes and two gaps always fit across the keyboard.
  const noteWidth = Math.min(NOTE_WIDTH, (width - 2 * GAP) / 3);
  // A phone or a tablet shows part of the keyboard: a next chord's key may be off
  // the keys shown, to one side. Its note then goes to that side, with no line,
  // and names the key.
  const places = next.map((chord) => centerOf(chord.press));
  const away = places.map((place) => place < 0 || place > 100);
  const keys = places.map(
    (place) => (Math.min(100, Math.max(0, place)) / 100) * width,
  );
  const middles = width > 0 ? placeNotes(keys, width, noteWidth) : keys;

  return (
    <div className="next-notes" data-tour="next">
      <svg className="next-lines" aria-hidden="true" width={width} height={TOP}>
        {next.map(
          (chord, i) =>
            !away[i] && (
              <polyline
                key={chord.press}
                points={`${keys[i]},0 ${keys[i]},${DROP} ${middles[i]},${TOP}`}
              />
            ),
        )}
      </svg>
      <ol
        ref={list}
        aria-label="Good chords to play next"
        style={{ height: TOP + tallest }}
      >
        {next.map((chord, i) => (
          <li
            key={chord.press}
            style={{ left: middles[i] - noteWidth / 2, width: noteWidth }}
          >
            <span className="note-number">{i + 1}</span>{" "}
            {away[i] ? (
              <span className="note-away">
                {nameOf(chord.press)}, {places[i] < 0 ? "lower" : "higher"}
                :{" "}
              </span>
            ) : (
              <span className="sr-only">{nameOf(chord.press)}: </span>
            )}
            <span className="note-reason">{chord.reason}</span>{" "}
            <span className="note-numeral">{chord.numeral}</span>
          </li>
        ))}
      </ol>
    </div>
  );
}

export default NextChordNotes;
