import {
  useRef,
  useState,
  type CSSProperties,
  type KeyboardEvent,
} from "react";
import { KEYS } from "./api.ts";
import type { Key, PresetInput } from "./api.ts";
import { shapeOf, type NumberName } from "./fields.ts";
import Hint from "./Hint.tsx";
import KeySteps from "./KeySteps.tsx";
import { moodOf, prettyKey } from "./moods.ts";
import Radar from "./Radar.tsx";
import { AXES, share, shortName, within } from "./radarGeometry.ts";

type Props = {
  /** The sound on the table. */
  sound: PresetInput;
  onNumber: (name: NumberName, value: number) => void;
  onKey: (key: Key) => void;
  onPedal: (on: boolean) => void;
  /** Back to the mood's starting sound (the page offers to undo it). */
  onReset: () => void;
  /** The guided tour is on: notes wait until it is over. */
  touring?: boolean;
  /** Shaping is the player's next step: the plate takes the mood's ink. */
  lit?: boolean;
};

const WHITE = [0, 2, 4, 5, 7, 9, 11]; // places of the white keys in the octave
const KEY_WIDTH = 100 / WHITE.length; // a white key, in percent

// The arrow keys move the choice, as in any group of radio buttons.
const MOVES: Record<string, number> = {
  ArrowRight: 1,
  ArrowUp: 1,
  ArrowLeft: -1,
  ArrowDown: -1,
};

/** The key as one octave of a small piano: twelve radio buttons. Only the chosen
 * key is reached with Tab; the arrow keys move through the twelve, as on a piano. */
function KeyPiano({
  value,
  onChange,
}: {
  value: Key;
  onChange: (key: Key) => void;
}) {
  const buttons = useRef<(HTMLButtonElement | null)[]>([]);

  function onKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    const at = KEYS.indexOf(value);
    let next: number | null = null;
    if (event.key in MOVES) next = (at + MOVES[event.key] + 12) % 12;
    else if (event.key === "Home") next = 0;
    else if (event.key === "End") next = 11;
    if (next === null) return;
    event.preventDefault();
    event.stopPropagation(); // not a note on the big keyboard
    onChange(KEYS[next]);
    buttons.current[next]?.focus();
  }

  return (
    <div
      className="key-piano"
      role="radiogroup"
      aria-labelledby="key-label"
      aria-describedby="key-hint"
      onKeyDown={onKeyDown}
    >
      {KEYS.map((key, place) => {
        const white = WHITE.indexOf(place);
        const style: CSSProperties =
          white >= 0
            ? { left: `${white * KEY_WIDTH}%`, width: `${KEY_WIDTH}%` }
            : {
                left: `${(WHITE.indexOf(place - 1) + 1) * KEY_WIDTH - KEY_WIDTH * 0.34}%`,
                width: `${KEY_WIDTH * 0.68}%`,
              };
        return (
          <button
            key={key}
            ref={(element) => {
              buttons.current[place] = element;
            }}
            type="button"
            role="radio"
            className={white >= 0 ? "w" : "b"}
            style={style}
            aria-checked={key === value}
            aria-label={prettyKey(key)}
            tabIndex={key === value ? 0 : -1}
            onClick={() => onChange(key)}
          >
            {white >= 0 ? key : ""}
          </button>
        );
      })}
    </div>
  );
}

/** The Shape panel: the radar of the eight numbers, the value of the point in
 * hand, the key and the pedal. */
function ShapePanel({
  sound,
  onNumber,
  onKey,
  onPedal,
  onReset,
  touring = false,
  lit = false,
}: Props) {
  const [shown, setShown] = useState<number | null>(null);
  const mood = moodOf(sound.mode);
  const field = shown === null ? null : AXES[shown];
  const value = field ? within(sound[field.name], field.min, field.max) : null;

  return (
    <section
      aria-labelledby="shape-heading"
      className={lit ? "plate shape-plate lit" : "plate shape-plate"}
    >
      <div className="in">
        <div className="sec-head">
          <h2 id="shape-heading" className="tag">
            <span>Shape</span>
          </h2>
          <span className="rule" aria-hidden="true" />
          <button
            type="button"
            className="icon-btn"
            aria-label={`Back to ${mood.label}'s starting sound`}
            title={`Back to ${mood.label}'s starting sound`}
            onClick={onReset}
          >
            <svg viewBox="0 0 18 18" aria-hidden="true">
              <path
                d="M4 9a5 5 0 1 0 1.6-3.7"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
              />
              <path
                d="M4 2.5v3.3h3.3"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
          </button>
        </div>
        <div className="shape-grid">
          <Radar
            shape={shapeOf(sound)}
            start={mood.start}
            startLabel={`${mood.label}'s starting sound`}
            onChange={onNumber}
            onShow={setShown}
          />
          <div className="shape-side">
            {/* The point in hand: its name, its value, and where it sits between
                its two ends. Screen readers hear the same from the slider. */}
            <div
              className={field ? "axis-read" : "axis-read idle"}
              aria-hidden="true"
            >
              {field && value !== null ? (
                <>
                  <span className="ar-name">{shortName(field)}</span>
                  <span className="ar-val">{field.shown(value)}</span>
                  <span className="ar-ends">
                    <span>{field.low}</span>
                    <span className="ar-bar">
                      <i
                        style={{ "--t": share(field, value) } as CSSProperties}
                      />
                    </span>
                    <span>{field.high}</span>
                  </span>
                </>
              ) : (
                <span className="ar-idle">
                  Drag a point, or press Tab to reach one and use the arrow
                  keys.
                </span>
              )}
            </div>
            <div className="side-block">
              <div className="side-head">
                <span className="mini-label" id="key-label">
                  Key
                </span>
                <Hint id="key-hint" label="Key">
                  The note the chords are built on.
                </Hint>
                <KeySteps value={sound.key} onChange={onKey} hold={touring} />
              </div>
              <KeyPiano value={sound.key} onChange={onKey} />
            </div>
            <div className="side-block">
              <div className="side-head">
                <span className="mini-label">Pedal</span>
                <Hint id="pedal-hint" label="Pedal">
                  Keeps the notes ringing after you let go of a key.
                </Hint>
              </div>
              <button
                type="button"
                className="pedal"
                aria-pressed={sound.sustain_pedal}
                aria-describedby="pedal-hint"
                onClick={() => onPedal(!sound.sustain_pedal)}
              >
                <svg viewBox="0 0 24 24" aria-hidden="true">
                  <path
                    d="M7 3h10l-1.5 13h-7z"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="1.8"
                    strokeLinejoin="round"
                  />
                  <path d="M5 19h14v2H5z" fill="currentColor" />
                </svg>
                Sustain
                <span className="st" aria-hidden="true">
                  {sound.sustain_pedal ? "On" : "Off"}
                </span>
              </button>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

export default ShapePanel;
