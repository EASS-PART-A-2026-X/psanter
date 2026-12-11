// Hand-drawn ink arrows: where each one goes, worked out as SVG path data. On the
// landing page, a try at the keyboard draws three to Start playing
// (ArrowsToStart.tsx); in the app, the tour's card draws one to the part it is
// about (Tour.tsx).

/** A point or a box on a page, in px from the page's top-left corner. */
export type Spot = { x: number; y: number };
export type Box = Spot & { width: number; height: number };

/** One try at the landing keyboard: where it was pressed, and where Start
 * playing was at that moment. Each try gets its own three arrows. */
export type Try = { id: number; from: Spot; to: Box };

// The three arrows of a try, drawn by hand from the press to the button: `land`
// is where along the button's near edge each points (0 is one end, 1 the
// other), `bow` how far it curves out (a share of its length; the outer two
// curve away from each other, like a bundle of strokes opening, so they never
// cross), `weight` its line in px, and the middle one has a pen's loop in it.
// Each starts `delay` ms after the press, a few px beside the others.
export const ARROWS = [
  { land: 0.2, bow: 0.28, weight: 1.1, loop: false, delay: 0 },
  { land: 0.5, bow: 0.06, weight: 1.8, loop: true, delay: 70 },
  { land: 0.8, bow: 0.28, weight: 1.1, loop: false, delay: 140 },
];
const SPREAD = 9; // px between the arrows' starts
const GAP = 6; // px between an arrow's point and the button
const HEAD = 10; // px, each side of an arrowhead
const HEAD_ANGLE = 0.47; // radians, about 27° either side of the line
const LOOP = 14; // px, about the size of the pen's loop

/** How long a try's arrows take to reach the button, and how long they stay
 * (they fade out at the end; landing.css has the same times). */
export const ARRIVE_MS = 700;
export const SHOWN_MS = 2300;

const plus = (a: Spot, b: Spot, k = 1): Spot => ({
  x: a.x + b.x * k,
  y: a.y + b.y * k,
});
const minus = (a: Spot, b: Spot): Spot => ({ x: a.x - b.x, y: a.y - b.y });
const lengthOf = (v: Spot) => Math.hypot(v.x, v.y);
const unit = (v: Spot): Spot => {
  const length = lengthOf(v) || 1;
  return { x: v.x / length, y: v.y / length };
};
const turned = (v: Spot): Spot => ({ x: -v.y, y: v.x }); // a quarter turn
const dot = (a: Spot, b: Spot) => a.x * b.x + a.y * b.y;
const at = (p: Spot) => `${p.x.toFixed(1)} ${p.y.toFixed(1)}`;

/** Where an arrow lands, GAP px off the side of the button that faces the press,
 * and the way into the button from there. */
function landing(to: Box, from: Spot, share: number) {
  if (from.y > to.y + to.height)
    return {
      point: { x: to.x + to.width * share, y: to.y + to.height + GAP },
      into: { x: 0, y: -1 },
    };
  if (from.y < to.y)
    return {
      point: { x: to.x + to.width * share, y: to.y - GAP },
      into: { x: 0, y: 1 },
    };
  const left = from.x < to.x;
  return {
    point: {
      x: left ? to.x - GAP : to.x + to.width + GAP,
      y: to.y + to.height * share,
    },
    into: { x: left ? 1 : -1, y: 0 },
  };
}

/** A cubic Bézier curve split at `t` (de Casteljau): the two halves' points. */
function split(p: Spot[], t: number): [Spot[], Spot[]] {
  const mix = (a: Spot, b: Spot) => plus(a, minus(b, a), t);
  const [a, b, c] = [mix(p[0], p[1]), mix(p[1], p[2]), mix(p[2], p[3])];
  const [d, e] = [mix(a, b), mix(b, c)];
  const f = mix(d, e);
  return [
    [p[0], a, d, f],
    [f, e, c, p[3]],
  ];
}

/** One arrow's line and head, as SVG path data. */
export function arrowOf(
  from: Spot,
  to: Box,
  arrow: (typeof ARROWS)[number],
): { line: string; head: string } {
  const { point: end, into } = landing(to, from, arrow.land);
  // Across the way to the button's middle: an outer arrow starts, and bows, on
  // the side its own end is on; the middle one bows a little one way.
  const middle = landing(to, from, 0.5).point;
  const across = turned(unit(minus(middle, from)));
  const away = Math.sign(dot(minus(end, middle), across)) || 1;
  const start = plus(from, across, arrow.land === 0.5 ? 0 : SPREAD * away);
  const span = minus(end, start);
  const length = lengthOf(span);
  const bow = away * arrow.bow * length;
  // It leaves the press heading for the button, bows out, and comes into the
  // button straight, the way a hand draws an arrow.
  const curve = [
    start,
    plus(plus(plus(start, span, 0.3), across, bow), into, length * 0.12),
    plus(plus(end, into, -length * 0.3), across, bow * 0.35),
    end,
  ];
  let line: string;
  if (arrow.loop) {
    // A pen's loop a third of the way: forward, up and back over, and on.
    const [before, after] = split(curve, 0.36);
    const p = before[3];
    const ahead = unit(minus(after[1], p));
    const up = turned(ahead);
    const top = plus(plus(p, up, -LOOP * 2), ahead, LOOP * 0.7);
    line =
      `M${at(before[0])}C${at(before[1])} ${at(before[2])} ${at(p)}` +
      `C${at(plus(p, ahead, LOOP * 1.4))} ${at(plus(top, ahead, LOOP))} ${at(top)}` +
      `C${at(plus(top, ahead, -LOOP))} ${at(plus(p, ahead, -LOOP * 1.4))} ${at(p)}` +
      `C${at(after[1])} ${at(after[2])} ${at(after[3])}`;
  } else {
    line = `M${at(curve[0])}C${at(curve[1])} ${at(curve[2])} ${at(curve[3])}`;
  }
  // The head's two strokes, folded back from the point along the line's end.
  const back = unit(minus(curve[2], end));
  const wing = (angle: number) =>
    plus(end, {
      x: (back.x * Math.cos(angle) - back.y * Math.sin(angle)) * HEAD,
      y: (back.x * Math.sin(angle) + back.y * Math.cos(angle)) * HEAD,
    });
  const head = `M${at(wing(HEAD_ANGLE))}L${at(end)}L${at(wing(-HEAD_ANGLE))}`;
  return { line, head };
}
