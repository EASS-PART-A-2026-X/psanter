import {
  useEffect,
  useRef,
  useState,
  type PointerEvent as ReactPointerEvent,
  type ReactNode,
} from "react";

type Props = {
  /** The description's id: the field points at it with aria-describedby. */
  id: string;
  /** What the "?" is about, for its accessible name: "About Density". */
  label: string;
  children: ReactNode;
};

/** A small "?" that shows a short description on hover, on keyboard focus or on a
 * tap, instead of a line of text under every field. The description stays in the
 * page while hidden, so the field's aria-describedby still reads it to a screen
 * reader. It stays open while the pointer is over it, and Escape closes it. */
function Hint({ id, label, children }: Props) {
  const [open, setOpen] = useState(false);
  const hint = useRef<HTMLSpanElement>(null);

  // A tap anywhere else closes it. Blur isn't enough: Safari on an iPhone
  // doesn't move the focus to a tapped button, so it would never lose it.
  useEffect(() => {
    if (!open) return;
    function elsewhere(event: PointerEvent) {
      if (!hint.current?.contains(event.target as Node)) setOpen(false);
    }
    document.addEventListener("pointerdown", elsewhere);
    return () => document.removeEventListener("pointerdown", elsewhere);
  }, [open]);

  // Hover is for a mouse. A finger enters the "?" and leaves it again in the
  // same tap, which would close the description the moment the tap opens it.
  function hover(on: boolean) {
    return (event: ReactPointerEvent) => {
      if (event.pointerType === "mouse") setOpen(on);
    };
  }

  return (
    <span
      ref={hint}
      className="hint"
      onPointerEnter={hover(true)}
      onPointerLeave={hover(false)}
    >
      <button
        type="button"
        className="hint-button"
        aria-label={`About ${label}`}
        aria-describedby={id}
        aria-expanded={open}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        onClick={() => setOpen(true)}
        onKeyDown={(event) => {
          if (event.key === "Escape" && open) {
            event.stopPropagation(); // close the hint, not a menu around it
            setOpen(false);
          }
        }}
      >
        ?
      </button>
      <span id={id} role="tooltip" className="hint-tip" hidden={!open}>
        {children}
      </span>
    </span>
  );
}

export default Hint;
