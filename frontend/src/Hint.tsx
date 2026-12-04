import { useState, type ReactNode } from "react";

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
  return (
    <span
      className="hint"
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
    >
      <button
        type="button"
        className="hint-button"
        aria-label={`About ${label}`}
        aria-describedby={id}
        aria-expanded={open}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        // A tap opens it (a tap elsewhere closes it again, through blur).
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
