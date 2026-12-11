import { MOODS } from "./moods.ts";
import type { Mode } from "./api.ts";

/** Expressive mode's background: three soft lights, and one pattern for each mood
 * (expressive.css draws them). All of them stay on the page, so on a mood change
 * the lights travel to their new places while one pattern fades into the next. */
function Scene({ mode }: { mode: Mode }) {
  return (
    <div className="scene" aria-hidden="true">
      {MOODS.map(({ id }) => (
        <i
          key={id}
          className={`pattern pattern-${id}${id === mode ? " on" : ""}`}
        />
      ))}
      <i className="light light-1" />
      <i className="light light-2" />
      <i className="light light-3" />
    </div>
  );
}

export default Scene;
