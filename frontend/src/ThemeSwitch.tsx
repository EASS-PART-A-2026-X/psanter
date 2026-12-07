import { useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { THEMES, chooseTheme, storedTheme, type Theme } from "./theme.ts";

const NAMES: Record<Theme, string> = {
  auto: "Match system",
  light: "Light",
  dark: "Dark",
};

const ICONS: Record<Theme, ReactNode> = {
  auto: (
    <svg viewBox="0 0 16 16" aria-hidden="true">
      <circle
        cx="8"
        cy="8"
        r="6"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.6"
      />
      <path d="M8 2a6 6 0 0 1 0 12z" fill="currentColor" />
    </svg>
  ),
  light: (
    <svg viewBox="0 0 16 16" aria-hidden="true">
      <circle
        cx="8"
        cy="8"
        r="3"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.6"
      />
      <path
        d="M8 1v2M8 13v2M1 8h2M13 8h2M3 3l1.4 1.4M11.6 11.6L13 13M3 13l1.4-1.4M11.6 4.4L13 3"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinecap="round"
      />
    </svg>
  ),
  dark: (
    <svg viewBox="0 0 16 16" aria-hidden="true">
      <path
        d="M13.5 9.6A5.6 5.6 0 1 1 6.4 2.5a4.6 4.6 0 0 0 7.1 7.1z"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinejoin="round"
      />
    </svg>
  ),
};

// The arrow keys move the choice, as in any group of radio buttons.
const MOVES: Record<string, number> = {
  ArrowRight: 1,
  ArrowDown: 1,
  ArrowLeft: -1,
  ArrowUp: -1,
};

/** Three radio buttons: match the system, light or dark. Only the chosen one is
 * reached with Tab; the arrow keys move between them. `locked` while expressive
 * mode sets the page's colours: the choice waits until it is off. */
function ThemeSwitch({ locked = false }: { locked?: boolean }) {
  const [theme, setTheme] = useState<Theme>(storedTheme);
  const buttons = useRef<(HTMLButtonElement | null)[]>([]);

  function choose(next: Theme) {
    setTheme(next);
    chooseTheme(next);
  }

  function onKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (!(event.key in MOVES)) return;
    event.preventDefault(); // the page must not scroll
    const at = THEMES.indexOf(theme);
    const next = (at + MOVES[event.key] + THEMES.length) % THEMES.length;
    choose(THEMES[next]);
    buttons.current[next]?.focus();
  }

  return (
    <div
      className="theme-switch"
      role="radiogroup"
      aria-label="Colour theme"
      aria-disabled={locked || undefined}
      title={locked ? "Expressive mode sets the colours" : undefined}
      onKeyDown={onKeyDown}
    >
      {THEMES.map((option, i) => (
        <button
          key={option}
          ref={(element) => {
            buttons.current[i] = element;
          }}
          type="button"
          role="radio"
          aria-checked={theme === option}
          tabIndex={theme === option ? 0 : -1}
          aria-label={NAMES[option]}
          title={locked ? undefined : NAMES[option]}
          disabled={locked}
          onClick={() => choose(option)}
        >
          {ICONS[option]}
        </button>
      ))}
    </div>
  );
}

export default ThemeSwitch;
