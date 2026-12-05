// The radar's geometry, shared by the big radar in the Shape panel and the small
// shape on each preset's ticket, so the two always draw a sound the same way.

import {
  NUMBER_FIELDS,
  type NumberField,
  type NumberName,
  type Shape,
} from "./fields.ts";

// The axes, clockwise from the top: first the chord's size, then how it sounds.
const ORDER: NumberName[] = [
  "density",
  "spread",
  "space",
  "ring_s",
  "attack_ms",
  "strum_ms",
  "velocity",
  "tone",
];

export const AXES: NumberField[] = ORDER.map((name) =>
  NUMBER_FIELDS.find((field) => field.name === name)!,
);

/** "Density" for "Density", "Strum" for "Strum (ms)". */
export const shortName = (field: NumberField) =>
  field.label.replace(/ \(.*\)$/, "");

export const within = (value: number, low: number, high: number) =>
  Math.min(high, Math.max(low, value));

/** The angle of axis i: the first points up, then every 45 degrees clockwise. */
export const angle = (i: number) => ((-90 + i * 45) * Math.PI) / 180;

/** How far along its range a value is: 0 at the lowest, 1 at the highest. */
export const share = (field: NumberField, value: number) =>
  within((value - field.min) / (field.max - field.min), 0, 1);

/** A point on axis i, `part` of the way from `inner` to `outer` around (cx, cy). */
export function pointAt(
  i: number,
  part: number,
  inner: number,
  outer: number,
  cx = 0,
  cy = 0,
): [number, number] {
  const distance = inner + part * (outer - inner);
  return [
    cx + distance * Math.cos(angle(i)),
    cy + distance * Math.sin(angle(i)),
  ];
}

/** The corners of a shape, in the form an SVG polygon wants: "x,y x,y …". */
export function outline(
  shape: Shape,
  inner: number,
  outer: number,
  cx = 0,
  cy = 0,
  digits = 1,
): string {
  return AXES.map((field, i) =>
    pointAt(i, share(field, shape[field.name]), inner, outer, cx, cy)
      .map((n) => n.toFixed(digits))
      .join(","),
  ).join(" ");
}

/** A ring through all eight axes at one distance from the centre. */
export function ring(distance: number, cx = 0, cy = 0, digits = 1): string {
  return AXES.map((_, i) =>
    [cx + distance * Math.cos(angle(i)), cy + distance * Math.sin(angle(i))]
      .map((n) => n.toFixed(digits))
      .join(","),
  ).join(" ");
}
