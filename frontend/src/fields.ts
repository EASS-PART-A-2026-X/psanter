import type { PresetInput } from "./api.ts";

/** Everything that makes a preset sound the way it does: each field but its name.
 * A change to any of them is a change to the preset, which Update saves. */
export const SOUND_FIELDS: (keyof PresetInput)[] = [
  "mode",
  "key",
  "density",
  "spread",
  "velocity",
  "tone",
  "space",
  "strum_ms",
  "attack_ms",
  "ring_s",
  "sustain_pedal",
  "instrument",
  "layer",
  "layer_level",
];

/** The preset's number fields. min, max and step repeat the backend's limits, so
 * the form and the radar can keep a value inside them; the backend still decides.
 * `low` and `high` say in words what each end of the range sounds like.
 * `nudge` is one step on the radar: a drag snaps to it, an arrow key moves by it. */
export const NUMBER_FIELDS = [
  {
    name: "density",
    label: "Density",
    hint: "notes per key press",
    min: 1,
    max: 6,
    step: 1,
    low: "thin",
    high: "full",
    nudge: 1,
    shown: (value: number) => `${value} ${value === 1 ? "note" : "notes"}`,
  },
  {
    name: "spread",
    label: "Spread",
    hint: "octaves above the pressed key",
    min: 1,
    max: 3,
    step: 1,
    low: "close",
    high: "wide",
    nudge: 1,
    shown: (value: number) => `${value} ${value === 1 ? "octave" : "octaves"}`,
  },
  {
    name: "velocity",
    label: "Loudness", // the field is "velocity", as in MIDI; the page says it plainly
    hint: "soft to loud",
    min: 1,
    max: 127,
    step: 1,
    low: "soft",
    high: "loud",
    nudge: 1,
    shown: (value: number) => `${value} of 127`,
  },
  {
    name: "tone",
    label: "Tone",
    hint: "warm to bright",
    min: 0,
    max: 100,
    step: 1,
    low: "warm",
    high: "bright",
    nudge: 1,
    shown: (value: number) => `${value} of 100`,
  },
  {
    name: "space",
    label: "Space",
    hint: "small room to hall",
    min: 0,
    max: 100,
    step: 1,
    low: "room",
    high: "hall",
    nudge: 1,
    shown: (value: number) => `${value} of 100`,
  },
  {
    name: "strum_ms",
    label: "Strum (ms)",
    hint: "together to rolled upward",
    min: 0,
    max: 200,
    step: 1,
    low: "together",
    high: "rolled",
    nudge: 5,
    shown: (value: number) => `${value} ms`,
  },
  {
    name: "attack_ms",
    label: "Attack (ms)",
    hint: "hammer hit to slow swell",
    min: 0,
    max: 2000,
    step: 1,
    low: "hit",
    high: "swell",
    nudge: 10,
    shown: (value: number) => `${value} ms`,
  },
  {
    name: "ring_s",
    label: "Ring (s)",
    hint: "how long a held note sounds",
    min: 0.5,
    max: 10,
    step: 0.1,
    low: "short",
    high: "long",
    nudge: 0.5,
    shown: (value: number) => `${value} s`,
  },
] as const;

export type NumberField = (typeof NUMBER_FIELDS)[number];
export type NumberName = NumberField["name"];
/** The eight numbers of a sound: what the radar draws. */
export type Shape = Pick<PresetInput, NumberName>;

/** A value written the way its field holds it: whole numbers, or one decimal
 * place for Ring. Also clears the tiny errors of adding decimals (0.1 + 0.2). */
export function rounded(value: number, field: NumberField): number {
  return Number(value.toFixed(field.step < 1 ? 1 : 0));
}

/** The same preset with every number written the way its field holds it. A model
 * may suggest Ring 2.37; the field steps by 0.1, and the browser would refuse to
 * save it until someone changed it. */
export function onSteps(values: PresetInput): PresetInput {
  const tidied = NUMBER_FIELDS.map((field) => [
    field.name,
    rounded(values[field.name], field),
  ]);
  return { ...values, ...Object.fromEntries(tidied) };
}

export function shapeOf(values: PresetInput): Shape {
  return Object.fromEntries(
    NUMBER_FIELDS.map((field) => [field.name, values[field.name]]),
  ) as Shape;
}
