import { useEffect, useId, useState } from "react";
import { markOffered, wasOffered } from "./expressive.ts";

const OFFER_AFTER_MS = 20_000; // after the visitor's first click or key press

type Props = {
  on: boolean;
  onChange: (on: boolean) => void;
  /** The tour is on: the note waits until it is over. */
  hold: boolean;
};

/** Expressive mode's button, an icon in the header beside the colour theme, and
 * the note that points to it: 20 seconds after the visitor first clicks or
 * presses a key, once ever, while the mode is off and the guided tour isn't
 * running. The note doesn't take the focus, so the letter keys go on playing the piano. */
function ExpressiveSwitch({ on, onChange, hold }: Props) {
  const [offering, setOffering] = useState(false);
  const title = useId();

  useEffect(() => {
    if (on || hold || wasOffered()) return;
    let timer = 0;
    function start() {
      stopListening();
      timer = window.setTimeout(() => {
        markOffered(); // shown is enough: it doesn't come back after a reload
        setOffering(true);
      }, OFFER_AFTER_MS);
    }
    function stopListening() {
      window.removeEventListener("pointerdown", start);
      window.removeEventListener("keydown", start);
    }
    window.addEventListener("pointerdown", start);
    window.addEventListener("keydown", start);
    return () => {
      stopListening();
      clearTimeout(timer);
    };
  }, [on, hold]);

  function toggle() {
    markOffered(); // found it without the note
    setOffering(false);
    onChange(!on);
  }

  const shown = offering && !on && !hold;

  return (
    <div className="expressive">
      <button
        type="button"
        className="expressive-btn"
        aria-pressed={on}
        aria-label="Expressive mode"
        title={on ? "Expressive mode: on" : "Expressive mode: off"}
        onClick={toggle}
      >
        {/* A brush stroke, ending in a drop of paint. */}
        <svg viewBox="0 0 16 16" aria-hidden="true">
          <path
            d="M2.5 11.5c2-.2 3.2-1.2 4-2.6l4.6-6.1a1.3 1.3 0 0 1 2 1.6L8.3 10c-1 1.3-2.4 2.6-5.8 1.5z"
            fill={on ? "currentColor" : "none"}
            stroke="currentColor"
            strokeWidth="1.4"
            strokeLinejoin="round"
          />
          <circle cx="11.5" cy="12.5" r="1.6" fill="currentColor" />
        </svg>
      </button>
      {/* Read out when the note appears; screen readers can't see it point. */}
      <p className="sr-only" role="status">
        {shown
          ? "Expressive mode gives each mood a scene of its own. Its button is at the top, beside the colour theme."
          : ""}
      </p>
      {shown && (
        <div className="x-offer" role="dialog" aria-labelledby={title}>
          <p className="x-offer-title" id={title}>
            Try expressive mode
          </p>
          <p>
            Each mood gets a scene of its own, and the whole page takes its
            colours. This button turns it on and off.
          </p>
          <div className="x-offer-actions">
            <button
              type="button"
              onClick={() => {
                setOffering(false);
                onChange(true);
              }}
            >
              Turn it on
            </button>
            <button
              type="button"
              className="secondary"
              onClick={() => setOffering(false)}
            >
              No thanks
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

export default ExpressiveSwitch;
