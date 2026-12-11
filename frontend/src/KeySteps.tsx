import { useEffect, useEffectEvent, useState } from "react";
import { KEYS } from "./api.ts";
import type { Key } from "./api.ts";
import { useAfterFirstAction } from "./firstAction.ts";
import { prettyKey } from "./moods.ts";
import { useMedia } from "./pianoKeys.ts";
import { read, write } from "./storage.ts";

// Set once the page has shown the tip, or the player found the arrow keys.
const TIP_KEY = "psanter-key-tip";
// Well before expressive mode's note (20 s), so the two never show together.
const TIP_AFTER_MS = 8_000; // after the visitor's first click or key press
const TIP_MS = 3_000;
const MOUSE = "(hover: hover) and (pointer: fine)"; // so most likely a keyboard too

type Step = -1 | 1;

const Arrow = ({ by }: { by: Step }) => (
  <svg viewBox="0 0 12 12" aria-hidden="true">
    <path
      d={
        by < 0
          ? "M10.5 6H2M5.5 2.5 2 6l3.5 3.5"
          : "M1.5 6H10M6.5 2.5 10 6 6.5 9.5"
      }
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
    />
  </svg>
);

type Props = {
  value: Key;
  onChange: (key: Key) => void;
  /** The tour is on: the tip waits until it is over. */
  hold: boolean;
};

/** The key, one step down or up: two small boxes drawn like the arrow keys of a
 * computer keyboard, which do the same from anywhere on the page. A tip above them
 * says so once, for three seconds. */
function KeySteps({ value, onChange, hold }: Props) {
  const [down, setDown] = useState<Step | null>(null); // the arrow key held down
  const [said, setSaid] = useState(""); // for screen readers: the focus stays put
  const [tip, setTip] = useState(false);
  const mouse = useMedia(MOUSE);

  function step(by: Step) {
    const next = KEYS[(KEYS.indexOf(value) + by + KEYS.length) % KEYS.length];
    onChange(next);
    setSaid(`Key: ${prettyKey(next)}`);
  }

  const onKeyDown = useEffectEvent((event: KeyboardEvent) => {
    const by =
      event.key === "ArrowLeft" ? -1 : event.key === "ArrowRight" ? 1 : null;
    // A control that uses the arrow keys itself (the radar, the mood menu, the
    // small piano) has them first, and Alt+Left is the browser's Back.
    if (!by || event.defaultPrevented || event.repeat) return;
    if (event.ctrlKey || event.metaKey || event.altKey || event.shiftKey)
      return;
    if ((event.target as HTMLElement).closest?.("input, select, textarea"))
      return;
    event.preventDefault(); // the page must not scroll sideways
    setDown(by);
    step(by);
    write(TIP_KEY, "seen"); // found them without the tip
    setTip(false);
  });

  useEffect(() => {
    const letGo = () => setDown(null);
    const press = (event: KeyboardEvent) => onKeyDown(event);
    window.addEventListener("keydown", press);
    window.addEventListener("keyup", letGo);
    window.addEventListener("blur", letGo);
    return () => {
      window.removeEventListener("keydown", press);
      window.removeEventListener("keyup", letGo);
      window.removeEventListener("blur", letGo);
    };
  }, []);

  const unseen = read(TIP_KEY) !== "seen";
  useAfterFirstAction(mouse && !hold && unseen, TIP_AFTER_MS, () => {
    write(TIP_KEY, "seen"); // shown is enough: it doesn't come back
    setTip(true);
  });
  useEffect(() => {
    if (!tip) return;
    const timer = setTimeout(() => setTip(false), TIP_MS);
    return () => clearTimeout(timer);
  }, [tip]);

  return (
    <span className="key-steps">
      {([-1, 1] as const).map((by) => (
        <button
          key={by}
          type="button"
          className={down === by ? "key-step down" : "key-step"}
          aria-label={by < 0 ? "Key down" : "Key up"}
          title={by < 0 ? "Key down (left arrow)" : "Key up (right arrow)"}
          onClick={() => step(by)}
        >
          <Arrow by={by} />
        </button>
      ))}
      <span className="sr-only" role="status">
        {tip ? "The left and right arrow keys change the key." : said}
      </span>
      {tip && (
        <span className="key-tip" aria-hidden="true">
          Change the key with
          <kbd>
            <Arrow by={-1} />
          </kbd>
          <kbd>
            <Arrow by={1} />
          </kbd>
        </span>
      )}
    </span>
  );
}

export default KeySteps;
