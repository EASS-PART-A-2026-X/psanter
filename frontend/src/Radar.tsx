import {
  useId,
  useRef,
  useState,
  type KeyboardEvent,
  type PointerEvent,
} from "react";
import {
  rounded,
  type NumberField,
  type NumberName,
  type Shape,
} from "./fields.ts";
import {
  AXES,
  angle,
  outline,
  pointAt,
  ring,
  share,
  shortName,
  within,
} from "./radarGeometry.ts";

// Sizes in the drawing's own units (its viewBox). The lowest value sits on a
// small inner ring, not on the centre, so that every point can still be grabbed.
const CX = 200;
const CY = 180;
const INNER = 26;
const OUTER = 124;

/** Page Up and Page Down move a tenth of the range, in whole steps. */
const bigStep = (field: NumberField) =>
  Math.max(
    field.nudge,
    Math.round((field.max - field.min) / 10 / field.nudge) * field.nudge,
  );

type Props = {
  /** The sound on the table. */
  shape: Shape;
  /** The mood's starting sound, drawn as a dashed outline to compare with. */
  start: Shape;
  /** What the dashed outline is, for screen readers: "Dreamy's starting sound". */
  startLabel: string;
  /** A point was moved: the sound should now hold this value. */
  onChange: (name: NumberName, value: number) => void;
  /** Which axis the value box should show: the one hovered, dragged or focused. */
  onShow: (axis: number | null) => void;
};

/** The sound's eight numbers as one shape. Drag a point along its line, or pick it
 * with Tab and use the arrow keys, Page Up, Page Down, Home and End. */
function Radar({ shape, start, startLabel, onChange, onShow }: Props) {
  const dots = useId(); // the halftone pattern's id, unique on the page
  const drawing = useRef<SVGSVGElement>(null);
  const points = useRef<(SVGGElement | null)[]>([]);
  // Which pointer (mouse, finger or pen) is dragging, and which axis. A ref, not
  // state: the next pointer move may arrive before React draws again, and it must
  // already know.
  const dragging = useRef<{
    axis: number;
    pointer: number;
    moved: boolean;
  } | null>(null);
  const [dragged, setDragged] = useState<number | null>(null);
  const [hovered, setHovered] = useState<number | null>(null);
  const [focused, setFocused] = useState<number | null>(null);
  // A point that was just let go: a thin ring ripples out from it, once.
  const [settled, setSettled] = useState<{
    axis: number;
    count: number;
  } | null>(null);
  const shown = dragged ?? hovered ?? focused;

  function show(next: {
    dragged?: number | null;
    hovered?: number | null;
    focused?: number | null;
  }) {
    const d = next.dragged !== undefined ? next.dragged : dragged;
    const h = next.hovered !== undefined ? next.hovered : hovered;
    const f = next.focused !== undefined ? next.focused : focused;
    if (next.dragged !== undefined) setDragged(d);
    if (next.hovered !== undefined) setHovered(h);
    if (next.focused !== undefined) setFocused(f);
    onShow(d ?? h ?? f);
  }

  /** Put a value in the sound, inside its limits and in the field's own format. */
  function set(field: NumberField, value: number) {
    const next = rounded(within(value, field.min, field.max), field);
    if (next === shape[field.name]) return;
    if (dragging.current) dragging.current.moved = true;
    onChange(field.name, next);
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
    const dx = at.x - CX;
    const dy = at.y - CY;
    if (Math.hypot(dx, dy) > OUTER + 36) return null;
    const degrees = (Math.atan2(dy, dx) * 180) / Math.PI + 90;
    return ((Math.round(degrees / 45) % 8) + 8) % 8;
  }

  /** Move axis i's point to where its line passes closest to `at`, snapped to a step. */
  function dragTo(i: number, at: DOMPoint) {
    const field = AXES[i];
    const along =
      (at.x - CX) * Math.cos(angle(i)) + (at.y - CY) * Math.sin(angle(i));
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
    // A finger moves a point only from its handle, so scrolling the page over the
    // radar never changes the sound. A mouse may press anywhere on the chart, but
    // not on the centre, where it would pick an axis by chance, nor on a label.
    if (!handle && event.pointerType !== "mouse") return;
    const distance = Math.hypot(at.x - CX, at.y - CY);
    if (!handle && (distance < INNER / 2 || distance > OUTER + 8)) return;
    const i = handle ? Number(handle.getAttribute("data-axis")) : axisNear(at);
    if (i === null) return;
    event.preventDefault(); // no text selection while dragging
    drawing.current?.setPointerCapture(event.pointerId);
    dragging.current = { axis: i, pointer: event.pointerId, moved: false };
    show({ dragged: i });
    points.current[i]?.focus({ preventScroll: true });
    dragTo(i, at);
  }

  function onPointerMove(event: PointerEvent<SVGSVGElement>) {
    const at = pointer(event);
    if (!at) return;
    const drag = dragging.current;
    if (drag === null) {
      if (event.pointerType === "mouse") show({ hovered: axisNear(at) });
    } else if (event.pointerId === drag.pointer) {
      // No button held any more: it was let go where the radar could not hear it,
      // outside the window for example. The drag is over.
      if (event.buttons === 0) stopDragging(event);
      else dragTo(drag.axis, at);
    }
  }

  function stopDragging(event: PointerEvent<SVGSVGElement>) {
    const drag = dragging.current;
    if (drag?.pointer !== event.pointerId) return; // another finger
    dragging.current = null;
    if (drag.moved) {
      setSettled((before) => ({
        axis: drag.axis,
        count: (before?.count ?? 0) + 1,
      }));
    }
    show({ dragged: null });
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

  return (
    <figure className={dragged === null ? "radar" : "radar dragging"}>
      <svg
        ref={drawing}
        viewBox="-16 0 432 360"
        role="group"
        aria-label={`Sound shape. Dashed outline: ${startLabel}.`}
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={stopDragging}
        onPointerCancel={stopDragging}
        onPointerLeave={() => show({ hovered: null })}
      >
        <defs>
          {/* Halftone dots in the mood's ink: the shape looks printed. */}
          <pattern id={dots} width="6" height="6" patternUnits="userSpaceOnUse">
            <circle className="dot" cx="3" cy="3" r="1.35" />
          </pattern>
        </defs>
        {[0, 1 / 3, 2 / 3, 1].map((part) => (
          <polygon
            key={part}
            className="ring"
            points={ring(INNER + part * (OUTER - INNER), CX, CY)}
          />
        ))}
        <polygon className="ring-deco" points={ring(OUTER + 7, CX, CY)} />
        {AXES.map((field, i) => {
          const [x1, y1] = pointAt(i, 0, INNER, OUTER, CX, CY);
          const [x2, y2] = pointAt(i, 1, INNER, OUTER, CX, CY);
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
        <polygon
          className="saved"
          points={outline(start, INNER, OUTER, CX, CY)}
        />
        <polygon
          key={settled ? `fill-${settled.count}` : "fill"}
          className={settled ? "shape settle" : "shape"}
          points={outline(shape, INNER, OUTER, CX, CY)}
        />
        <polygon
          className="shape-dots"
          points={outline(shape, INNER, OUTER, CX, CY)}
          fill={`url(#${dots})`}
        />
        {AXES.map((field, i) => {
          const cos = Math.cos(angle(i));
          const sin = Math.sin(angle(i));
          const distance = OUTER + 24;
          return (
            <text
              key={field.name}
              className={i === shown ? "label on" : "label"}
              x={CX + distance * cos}
              y={CY + distance * sin + (sin < -0.3 ? -2 : sin > 0.3 ? 12 : 5)}
              textAnchor={cos > 0.3 ? "start" : cos < -0.3 ? "end" : "middle"}
            >
              {shortName(field)}
            </text>
          );
        })}
        {AXES.map((field, i) => {
          const value = within(shape[field.name], field.min, field.max);
          const [x, y] = pointAt(i, share(field, value), INNER, OUTER, CX, CY);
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
              onFocus={() => show({ focused: i })}
              onBlur={() => show({ focused: null })}
            >
              {settled?.axis === i && (
                <circle key={settled.count} className="ripple" r={8} />
              )}
              <circle className="hit" r={16} />
              <circle className="knob" r={7} />
            </g>
          );
        })}
      </svg>
    </figure>
  );
}

export default Radar;
