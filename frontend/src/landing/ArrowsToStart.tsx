import type { CSSProperties } from "react";
import { ARROWS, arrowOf } from "../arrows.ts";
import type { Try } from "../arrows.ts";

/** Thin ink arrows from each try at the landing keyboard to Start playing: the
 * keyboard plays by itself, and the app is where a visitor plays. They are drawn
 * in, stay a moment and fade (landing.css); with less motion they just appear. */
function ArrowsToStart({ tries }: { tries: Try[] }) {
  return (
    <svg className="l-arrows" aria-hidden="true">
      {tries.map(({ id, from, to }) => (
        <g key={id} className="l-try">
          <circle className="l-touch-ring" cx={from.x} cy={from.y} r={12} />
          <circle className="l-touch" cx={from.x} cy={from.y} r={2.5} />
          {ARROWS.map((arrow) => {
            const { line, head } = arrowOf(from, to, arrow);
            const style = {
              "--delay": `${arrow.delay}ms`,
              strokeWidth: arrow.weight,
            } as CSSProperties;
            return (
              <g key={arrow.land} style={style}>
                <path className="l-arrow" d={line} pathLength={1} />
                <path className="l-arrow-head" d={head} pathLength={1} />
              </g>
            );
          })}
        </g>
      ))}
    </svg>
  );
}

export default ArrowsToStart;
