import { useEffect, useState } from "react";

// The piano's keys as both pages draw them: which notes are black, where each
// key goes, what a note is called, and the ivory's tint. The app's keyboard
// (Keyboard.tsx) plays them; the landing page's (landing/ShowKeys.tsx) only
// shows them.

// Notes are MIDI numbers, as in the backend: C4 is 60. The map covers C2 to C7.
export const FIRST_KEY = 36;
export const LAST_KEY = 96;
const BLACK_KEYS = [1, 3, 6, 8, 10]; // places in the octave, counted from C

// The computer keys that play in the app, as piano keys above the C of its chosen
// octave (the landing page points from the same keys to the app):
// the row A to ; is the white keys, and W E T Y U O P are the black keys between.
// They are named by their place on the keyboard (event.code), not by the letter
// they type, so they work with Caps Lock, with Shift, and in a Hebrew layout.
export const COMPUTER_KEYS: Record<string, number> = {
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

export const isBlack = (note: number) => BLACK_KEYS.includes(note % 12);

const ALL_KEYS: number[] = [];
for (let note = FIRST_KEY; note <= LAST_KEY; note++) ALL_KEYS.push(note);
const WHITE_KEYS = ALL_KEYS.filter((note) => !isBlack(note));
const whitesBelow = (note: number) =>
  WHITE_KEYS.filter((white) => white < note).length;

/** A note's name in the chord map's scale (`names` is its note_names): 68 is "G#4"
 * in D Lydian and "Ab4" in C Major. The octave number goes with the letter, as on
 * sheet music, so where the scale has B# or Cb, 60 is "B#3" and 71 is "Cb5". */
export function noteName(names: string[], note: number): string {
  const name = names[note % 12];
  const octave = Math.floor(note / 12) - 1;
  if (note % 12 === 0 && name.startsWith("B")) return `${name}${octave - 1}`;
  if (note % 12 === 11 && name.startsWith("C")) return `${name}${octave + 1}`;
  return `${name}${octave}`;
}

/** How aged a white key's ivory looks, from 0 to 1. Worked out from the note
 * itself, so each key keeps its own tint on every visit. */
export function ageOf(note: number): number {
  return (Math.imul(note + 1, 0x9e3779b1) >>> 0) / 2 ** 32;
}

/** A C's name whatever the scale, such as "C2": for the keyboard's own label. */
export const plainName = (c: number) => `C${Math.floor(c / 12) - 1}`;

/** True while the screen matches a media query, and again each time that changes. */
export function useMedia(media: string): boolean {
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
export function layoutOf(first: number, last: number, blackShare: number) {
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
