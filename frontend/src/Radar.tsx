import { useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import {
  NUMBER_FIELDS,
  rounded,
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
const AXES: NumberField[] = ORDER.map((name) =>
  NUMBER_FIELDS.find((field) => field.name === name)!,
);

// Sizes in the drawing's own units (its viewBox). The lowest value sits on a
// small inner ring, not on the centre, so that every point can still be grabbed.
const CENTER = { x: 200, y: 180 };
const INNER = 26;
const OUTER = 124;

const within = (value: number, low: number, high: number) =>
  Math.min(high, Math.max(low, value));
/** "Density" for "Density", "Strum" for "Strum (ms)". */
const shortName = (field: NumberField) => field.label.replace(/ \(.*\)$/, "");
/** The angle of axis i: the first points up, then every 45 degrees clockwise. */
const angle = (i: number) => ((-90 + i * 45) * Math.PI) / 180;
/** How far along its range a value is: 0 at the lowest, 1 at the highest. */
const share = (field: NumberField, value: number) =>
  within((value - field.min) / (field.max - field.min), 0, 1);

function pointAt(i: number, part: number): [number, number] {
  const distance = INNER + part * (OUTER - INNER);
  return [
    CENTER.x + distance * Math.cos(angle(i)),
    CENTER.y + distance * Math.sin(angle(i)),
  ];
}

/** The corners of a shape, in the form an SVG polygon wants: "x,y x,y …". */
function outline(shape: Shape): string {
  return AXES.map((field, i) =>
    pointAt(i, share(field, shape[field.name]))
      .map((n) => n.toFixed(1))
      .join(","),
  ).join(" ");
}

/** A ring through all eight axes at one distance from the centre. */
function ring(distance: number): string {
  return AXES.map((_, i) =>
    [
      CENTER.x + distance * Math.cos(angle(i)),
      CENTER.y + distance * Math.sin(angle(i)),
    ]
      .map((n) => n.toFixed(1))
      .join(","),
  ).join(" ");
}

/** Page Up and Page Down move a tenth of the range, in whole steps. */
const bigStep = (field: NumberField) =>
  Math.max(
    field.nudge,
    Math.round((field.max - field.min) / 10 / field.nudge) * field.nudge,
  );

type Props = {
  /** What the form's fields hold now. */
  shape: Shape;
  /** Drawn as a dashed outline, to compare with. */
  saved: Shape;
  /** What the dashed outline is: "Saved" or "Starting values". */
  savedLabel: string;
  /** A point was moved: the field should now hold this value. */
  onChange: (name: NumberName, value: number) => void;
};

/** The eight number fields as one shape. Drag a point along its line, or pick it
 * with Tab and use the arrow keys, Page Up, Page Down, Home and End. */
function Radar({ shape, saved, savedLabel, onChange }: Props) {
  const drawing = useRef<SVGSVGElement>(null);
  const points = useRef<(SVGGElement | null)[]>([]);
  // Which pointer (mouse, finger or pen) is dragging, and which axis. A ref, not
  // state: the next pointer move may arrive before React draws again, and it must
  // already know.
  const dragging = useRef<{ axis: number; pointer: number } | null>(null);
  const [dragged, setDragged] = useState<number | null>(null);
  const [hovered, setHovered] = useState<number | null>(null);
  const [focused, setFocused] = useState<number | null>(null);
  const shown = dragged ?? hovered ?? focused;

  /** Put a value in the field, inside its limits and in the field's own format. */
  function set(field: NumberField, value: number) {
    const next = rounded(within(value, field.min, field.max), field);
    if (next !== shape[field.name]) onChange(field.name, next);
  }

  /** Where the pointer is, in the drawing's own units. */
  function pointer(event: PointerEvent<SVGSVGElement>) {
    const matrix = drawing.current?.getScreenCTM();
    if (!matrix) return null;
    return new DOMPoint(event.clientX, event.clientY).matrixTransform(
      matrix.inverse(),
    );
  }

  /** The axis whose line is closest in direction to a point, if it is on the chart. */
  function axisNear(at: DOMPoint): number | null {
    const dx = at.x - CENTER.x;
    const dy = at.y - CENTER.y;
    if (Math.hypot(dx, dy) > OUTER + 36) return null;
    const degrees = (Math.atan2(dy, dx) * 180) / Math.PI + 90;
    return ((Math.round(degrees / 45) % 8) + 8) % 8;
  }

  /** Move axis i's point to where its line passes closest to `at`, snapped to a step. */
  function dragTo(i: number, at: DOMPoint) {
    const field = AXES[i];
    const along =
      (at.x - CENTER.x) * Math.cos(angle(i)) +
      (at.y - CENTER.y) * Math.sin(angle(i));
    const part = within((along - INNER) / (OUTER - INNER), 0, 1);
    const steps = Math.round((part * (field.max - field.min)) / field.nudge);
    set(field, field.min + steps * field.nudge);
  }

  function onPointerDown(event: PointerEvent<SVGSVGElement>) {
    if (event.button !== 0) return; // only the main button drags
    if (dragging.current) return; // a second finger must not take over the drag
    const at = pointer(event);
    if (!at) return;
    const handle = (event.target as Element).closest("[data-axis]");
    // A press that is not on a point counts only on the chart itself: not on the
    // centre, where it would pick an axis by chance, and not on a label.
    const distance = Math.hypot(at.x - CENTER.x, at.y - CENTER.y);
    if (!handle && (distance < INNER / 2 || distance > OUTER + 8)) return;
    const i = handle ? Number(handle.getAttribute("data-axis")) : axisNear(at);
    if (i === null) return;
    event.preventDefault(); // no text selection while dragging
    drawing.current?.setPointerCapture(event.pointerId);
    dragging.current = { axis: i, pointer: event.pointerId };
    setDragged(i);
    points.current[i]?.focus({ preventScroll: true });
    dragTo(i, at);
  }

  function onPointerMove(event: PointerEvent<SVGSVGElement>) {
    const at = pointer(event);
    if (!at) return;
    const drag = dragging.current;
    if (drag === null) {
      if (event.pointerType === "mouse") setHovered(axisNear(at));
    } else if (event.pointerId === drag.pointer) {
      // No button held any more: it was let go where the radar could not hear it,
      // outside the window for example. The drag is over.
      if (event.buttons === 0) stopDragging(event);
      else dragTo(drag.axis, at);
    }
  }

  function stopDragging(event: PointerEvent<SVGSVGElement>) {
    if (dragging.current?.pointer !== event.pointerId) return; // another finger
    dragging.current = null;
    setDragged(null);
  }

  function onKeyDown(event: KeyboardEvent<SVGGElement>, field: NumberField) {
    const now = within(shape[field.name], field.min, field.max);
    const moves: Record<string, number> = {
      ArrowUp: now + field.nudge,
      ArrowRight: now + field.nudge,
      ArrowDown: now - field.nudge,
      ArrowLeft: now - field.nudge,
      PageUp: now + bigStep(field),
      PageDown: now - bigStep(field),
      Home: field.min,
      End: field.max,
    };
    if (!(event.key in moves)) return;
    event.preventDefault(); // the page must not scroll
    set(field, moves[event.key]);
  }

  const shownField = shown === null ? null : AXES[shown];
  return (
    <figure className={dragged === null ? "radar" : "radar dragging"}>
      <svg
        ref={drawing}
        viewBox="-16 0 432 360"
        role="group"
        aria-label="Sound shape"
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={stopDragging}
        onPointerCancel={stopDragging}
        onPointerLeave={() => setHovered(null)}
      >
        {[0, 1 / 3, 2 / 3, 1].map((part) => (
          <polygon
            key={part}
            className="ring"
            points={ring(INNER + part * (OUTER - INNER))}
          />
        ))}
        {AXES.map((field, i) => {
          const [x1, y1] = pointAt(i, 0);
          const [x2, y2] = pointAt(i, 1);
          return (
            <line
              key={field.name}
              className={i === shown ? "spoke on" : "spoke"}
              x1={x1}
              y1={y1}
              x2={x2}
              y2={y2}
            />
          );
        })}
        <polygon className="saved" points={outline(saved)} />
        <polygon className="shape" points={outline(shape)} />
        <circle className="hub" cx={CENTER.x} cy={CENTER.y} r={3} />
        {AXES.map((field, i) => {
          const cos = Math.cos(angle(i));
          const sin = Math.sin(angle(i));
          const distance = OUTER + 24;
          return (
            <text
              key={field.name}
              className={i === shown ? "label on" : "label"}
              x={CENTER.x + distance * cos}
              y={
                CENTER.y +
                distance * sin +
                (sin < -0.3 ? -2 : sin > 0.3 ? 12 : 5)
              }
              textAnchor={cos > 0.3 ? "start" : cos < -0.3 ? "end" : "middle"}
            >
              {shortName(field)}
            </text>
          );
        })}
        {AXES.map((field, i) => {
          const value = within(shape[field.name], field.min, field.max);
          const [x, y] = pointAt(i, share(field, value));
          return (
            <g
              key={field.name}
              ref={(element) => {
                points.current[i] = element;
              }}
              data-axis={i}
              className={i === shown ? "handle on" : "handle"}
              transform={`translate(${x.toFixed(1)} ${y.toFixed(1)})`}
              tabIndex={0}
              role="slider"
              aria-label={`${shortName(field)}: ${field.low} to ${field.high}`}
              aria-valuemin={field.min}
              aria-valuemax={field.max}
              aria-valuenow={value}
              aria-valuetext={field.shown(value)}
              onKeyDown={(event) => onKeyDown(event, field)}
              onFocus={() => setFocused(i)}
              onBlur={() => setFocused(null)}
            >
              <circle className="hit" r={16} />
              <circle className="knob" r={8} />
            </g>
          );
        })}
      </svg>
      <figcaption>
        <p className="radar-readout">
          {shownField
            ? `${shortName(shownField)}: ${shownField.shown(
                within(shape[shownField.name], shownField.min, shownField.max),
              )}, ${shownField.low} to ${shownField.high}`
            : "Drag a point, or pick one with Tab and use the arrow keys."}
        </p>
        <p className="radar-legend">
          <span>
            <i className="swatch swatch-shape" /> This form
          </span>
          <span>
            <i className="swatch swatch-saved" /> {savedLabel}
          </span>
        </p>
      </figcaption>
    </figure>
  );
}

export default Radar;
