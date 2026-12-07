// The nine moods as the page shows them: a name, a plain description, an ink for
// light and for dark, how the name is lettered, and the sound a mood starts with.
// The values come from the design mockup. The backend knows the moods only by
// their ids (`mode`), and still checks every value of a preset when it is saved.

import type { Mode } from "./api.ts";
import type { Shape } from "./fields.ts";

export type Mood = {
  id: Mode;
  label: string;
  /** In plain words, under the mood's name. */
  description: string;
  /** The mood's ink: accents, tags, the radar's fill, the pressed key. */
  ink: { light: string; dark: string };
  /** How the mood's name is lettered (the font files are in fonts/moods/). */
  lettering: {
    family: string;
    style: "normal" | "italic";
    weight: number;
    letterCase: "none" | "lowercase" | "uppercase";
  };
  /** The sound a mood starts with: the radar's eight numbers and the pedal. */
  start: Shape & { sustain_pedal: boolean };
};

export const MOODS: readonly Mood[] = [
  {
    id: "dreamy",
    label: "Dreamy",
    description: "Open and floating",
    ink: { light: "#5e4b9c", dark: "#a897d9" },
    lettering: {
      family: '"Instrument Serif", Georgia, serif',
      style: "italic",
      weight: 400,
      letterCase: "lowercase",
    },
    start: {
      density: 4,
      spread: 2,
      velocity: 58,
      tone: 55,
      space: 70,
      strum_ms: 60,
      attack_ms: 120,
      ring_s: 7,
      sustain_pedal: true,
    },
  },
  {
    id: "bright",
    label: "Bright",
    description: "Clear and sunny",
    ink: { light: "#96520a", dark: "#e2a04a" },
    lettering: {
      family: 'Unbounded, "Arial Black", sans-serif',
      style: "normal",
      weight: 800,
      letterCase: "lowercase",
    },
    start: {
      density: 3,
      spread: 1,
      velocity: 92,
      tone: 78,
      space: 25,
      strum_ms: 0,
      attack_ms: 0,
      ring_s: 3,
      sustain_pedal: false,
    },
  },
  {
    id: "hopeful",
    label: "Hopeful",
    description: "Rising, open road",
    ink: { light: "#2b6690", dark: "#7fb2d6" },
    lettering: {
      family: "Fraunces, Georgia, serif",
      style: "normal",
      weight: 600,
      letterCase: "none",
    },
    start: {
      density: 4,
      spread: 2,
      velocity: 80,
      tone: 65,
      space: 45,
      strum_ms: 25,
      attack_ms: 40,
      ring_s: 5,
      sustain_pedal: true,
    },
  },
  {
    id: "lofi",
    label: "Lo-fi",
    description: "Warm and dusty",
    ink: { light: "#8c4e3d", dark: "#cf9583" },
    lettering: {
      family: '"Space Mono", ui-monospace, monospace',
      style: "normal",
      weight: 700,
      letterCase: "lowercase",
    },
    start: {
      density: 4,
      spread: 1,
      velocity: 55,
      tone: 28,
      space: 30,
      strum_ms: 40,
      attack_ms: 20,
      ring_s: 2.5,
      sustain_pedal: false,
    },
  },
  {
    id: "jazzy",
    label: "Jazzy",
    description: "Smooth and smoky",
    ink: { light: "#26437a", dark: "#8da3d4" },
    lettering: {
      family: '"DM Serif Display", Georgia, serif',
      style: "italic",
      weight: 400,
      letterCase: "none",
    },
    start: {
      density: 5,
      spread: 2,
      velocity: 68,
      tone: 45,
      space: 25,
      strum_ms: 15,
      attack_ms: 0,
      ring_s: 3.5,
      sustain_pedal: false,
    },
  },
  {
    id: "dark",
    label: "Dark",
    description: "Heavy and brooding",
    ink: { light: "#7d1e2c", dark: "#c8606e" },
    lettering: {
      family: '"Bodoni Moda", Didot, Georgia, serif',
      style: "italic",
      weight: 500,
      letterCase: "none",
    },
    start: {
      density: 4,
      spread: 2,
      velocity: 60,
      tone: 35,
      space: 50,
      strum_ms: 20,
      attack_ms: 60,
      ring_s: 6,
      sustain_pedal: true,
    },
  },
  {
    id: "mysterious",
    label: "Mysterious",
    description: "Strange and veiled",
    ink: { light: "#286f60", dark: "#6fb5a2" },
    lettering: {
      family: 'Cinzel, "Trajan Pro", Georgia, serif',
      style: "normal",
      weight: 500,
      letterCase: "uppercase",
    },
    start: {
      density: 3,
      spread: 2,
      velocity: 55,
      tone: 40,
      space: 65,
      strum_ms: 70,
      attack_ms: 200,
      ring_s: 6.5,
      sustain_pedal: true,
    },
  },
  {
    id: "tense",
    label: "Tense",
    description: "Sharp, on edge",
    ink: { light: "#b8321e", dark: "#e0654d" },
    lettering: {
      family: 'Anton, Impact, "Arial Narrow", sans-serif',
      style: "normal",
      weight: 400,
      letterCase: "uppercase",
    },
    start: {
      density: 4,
      spread: 1,
      velocity: 95,
      tone: 72,
      space: 20,
      strum_ms: 0,
      attack_ms: 0,
      ring_s: 1.5,
      sustain_pedal: false,
    },
  },
  {
    id: "cinematic",
    label: "Cinematic",
    description: "Wide and sweeping",
    ink: { light: "#74581a", dark: "#cfa750" },
    lettering: {
      family: 'Syncopate, "Arial Black", sans-serif',
      style: "normal",
      weight: 700,
      letterCase: "uppercase",
    },
    start: {
      density: 5,
      spread: 3,
      velocity: 96,
      tone: 60,
      space: 78,
      strum_ms: 10,
      attack_ms: 400,
      ring_s: 8,
      sustain_pedal: true,
    },
  },
];

/** "C#" is shown as "C♯", "Eb" as "E♭". */
export const prettyKey = (key: string) =>
  key.replace("#", "♯").replace(/^([A-G])b$/, "$1♭");

export function moodOf(id: Mode): Mood {
  return MOODS.find((mood) => mood.id === id) ?? MOODS[0];
}

/** The page's accent follows the mood that is playing: set its two inks on the
 * root, and the stylesheet picks the light or the dark one. data-mood names the
 * mood, for expressive mode's scenes. */
export function inkThePage(id: Mode): void {
  const { ink } = moodOf(id);
  const root = document.documentElement;
  root.style.setProperty("--acc-lt", ink.light);
  root.style.setProperty("--acc-dk", ink.dark);
  root.dataset.mood = id;
}
