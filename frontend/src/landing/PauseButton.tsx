type Props = {
  paused: boolean;
  /** What it pauses, for its name: "the keyboard", "the examples". */
  what: string;
  onClick: () => void;
};

/** Pause or Resume, for anything on the landing page that moves by itself. A
 * page that moves for more than 5 seconds must let the visitor stop it (WCAG
 * 2.2.2). */
function PauseButton({ paused, what, onClick }: Props) {
  return (
    <button
      type="button"
      className="l-pause"
      aria-label={`${paused ? "Resume" : "Pause"} ${what}`}
      onClick={onClick}
    >
      <svg viewBox="0 0 16 16" aria-hidden="true">
        {paused ? (
          <path d="M4.5 2.8v10.4L13 8z" fill="currentColor" />
        ) : (
          <path d="M4 3h3v10H4zM9 3h3v10H9z" fill="currentColor" />
        )}
      </svg>
      {paused ? "Resume" : "Pause"}
    </button>
  );
}

export default PauseButton;
