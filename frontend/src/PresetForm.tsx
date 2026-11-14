import { useRef, useState, type SubmitEvent } from "react";
import { ApiError, KEYS, MODES } from "./api.ts";
import type { Key, Mode, PresetInput } from "./api.ts";

// The number inputs, in the order they are drawn. min, max and step repeat the
// backend's limits so the browser can warn early; the backend still decides.
const NUMBER_FIELDS = [
  {
    name: "density",
    label: "Density",
    hint: "notes per key press",
    min: 1,
    max: 6,
    step: 1,
  },
  {
    name: "spread",
    label: "Spread",
    hint: "octaves above the pressed key",
    min: 1,
    max: 3,
    step: 1,
  },
  {
    name: "velocity",
    label: "Velocity",
    hint: "soft to loud",
    min: 1,
    max: 127,
    step: 1,
  },
  {
    name: "tone",
    label: "Tone",
    hint: "warm to bright",
    min: 0,
    max: 100,
    step: 1,
  },
  {
    name: "space",
    label: "Space",
    hint: "small room to hall",
    min: 0,
    max: 100,
    step: 1,
  },
  {
    name: "strum_ms",
    label: "Strum (ms)",
    hint: "together to rolled upward",
    min: 0,
    max: 200,
    step: 1,
  },
  {
    name: "attack_ms",
    label: "Attack (ms)",
    hint: "hammer hit to slow swell",
    min: 0,
    max: 2000,
    step: 1,
  },
  {
    name: "ring_s",
    label: "Ring (s)",
    hint: "how long a held note sounds",
    min: 0.5,
    max: 10,
    step: 0.1,
  },
] as const;

/** What a number field should hold after the cursor leaves it: the nearest allowed
 * value. An empty field goes back to `fallback`. Returns a reason when it changed. */
function tidy(
  typed: string,
  field: (typeof NUMBER_FIELDS)[number],
  fallback: number,
): { value: string; reason: string | null } {
  if (typed === "") {
    return { value: String(fallback), reason: "It can't be empty: put back." };
  }
  const number = Number(typed);
  const inside = Math.min(field.max, Math.max(field.min, number));
  // Whole numbers, or one decimal place for Ring: step is 1 or 0.1.
  const value = String(Number(inside.toFixed(field.step < 1 ? 1 : 0)));
  if (number > field.max) {
    return { value, reason: `${typed} is too high: set to ${value}.` };
  }
  if (number < field.min) {
    return { value, reason: `${typed} is too low: set to ${value}.` };
  }
  if (Number(value) !== number) {
    return { value, reason: `${typed} was rounded to ${value}.` };
  }
  return { value: typed, reason: null };
}

/** Read what the browser holds in the form's inputs and build a request body. */
function readForm(form: HTMLFormElement): PresetInput {
  const data = new FormData(form);
  const number = (field: string) => Number(data.get(field));
  return {
    name: String(data.get("name")),
    mode: data.get("mode") as Mode,
    key: data.get("key") as Key,
    density: number("density"),
    spread: number("spread"),
    velocity: number("velocity"),
    tone: number("tone"),
    space: number("space"),
    strum_ms: number("strum_ms"),
    attack_ms: number("attack_ms"),
    ring_s: number("ring_s"),
    sustain_pedal: data.get("sustain_pedal") === "on", // a ticked checkbox sends "on"
  };
}

type Props = {
  /** "add" or "edit-3": makes every input id on the page unique. */
  idPrefix: string;
  /** The values the inputs start with. */
  initial: PresetInput;
  submitLabel: string;
  onSubmit: (values: PresetInput) => Promise<void>;
  /** Only the edit forms have a Delete button. */
  onDelete?: () => Promise<void>;
  /** Is the keyboard playing this form's values right now? */
  isPlaying: boolean;
  /** Put this form's values on the keyboard. They need not be saved. */
  onPlay: (values: PresetInput) => void;
};

/** The preset inputs, used by both the add form and every edit form. */
function PresetForm({
  idPrefix,
  initial,
  submitLabel,
  onSubmit,
  onDelete,
  isPlaying,
  onPlay,
}: Props) {
  const [error, setError] = useState<string | null>(null);
  // Why a number field was just corrected, by field name. Shown under the field.
  const [corrections, setCorrections] = useState<Record<string, string>>({});
  // Which request is on its way, if any: it greys the buttons and names itself on
  // its button, so the user sees that something is happening.
  const [busy, setBusy] = useState<"saving" | "deleting" | null>(null);
  // The same fact, readable at once. State only changes on the next draw, so two
  // clicks in the same instant would both see busy === false and send two copies.
  const sending = useRef(false);

  async function run(action: () => Promise<void>, kind: "saving" | "deleting") {
    if (sending.current) return;
    sending.current = true;
    setError(null);
    setBusy(kind);
    try {
      await action();
    } catch (problem) {
      if (!(problem instanceof ApiError)) console.error(problem);
      setError(
        problem instanceof ApiError
          ? problem.message
          : "Something went wrong in the page. Reload it and try again.",
      );
    } finally {
      sending.current = false;
      setBusy(null);
    }
  }

  function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault(); // stay on the page: the browser would reload it
    const values = readForm(event.currentTarget);
    // The frontend's own check, before any request. The browser's "required" lets a
    // name of only spaces through, and the backend would answer it with a 422.
    if (!values.name.trim()) {
      setError("Give the preset a name before saving.");
      return;
    }
    run(() => onSubmit(values), "saving");
  }

  return (
    <form
      onSubmit={handleSubmit}
      // While the keyboard plays this form, every change is heard at once.
      onChange={(event) => {
        if (isPlaying) onPlay(readForm(event.currentTarget));
      }}
      // When the cursor leaves a number field, bring its value inside the limits.
      // The browser only checks them on Save, and would let 12312 sit there.
      onBlur={(event) => {
        const input = event.target;
        const field = NUMBER_FIELDS.find((one) => one.name === input.name);
        if (!field || !(input instanceof HTMLInputElement)) return;
        const { value, reason } = tidy(input.value, field, initial[field.name]);
        input.value = value;
        setCorrections((before) => ({ ...before, [field.name]: reason ?? "" }));
        if (reason && isPlaying) onPlay(readForm(event.currentTarget));
      }}
      className="preset-form"
    >
      {/* Each label names only its own input: the hint is linked separately. */}
      <div className="fields">
        <div className="field">
          <label htmlFor={`${idPrefix}-name`}>Name</label>
          <input
            id={`${idPrefix}-name`}
            name="name"
            type="text"
            defaultValue={initial.name}
            maxLength={60}
            required
          />
        </div>
        <div className="field">
          <label htmlFor={`${idPrefix}-mode`}>Mode</label>
          <select
            id={`${idPrefix}-mode`}
            name="mode"
            defaultValue={initial.mode}
          >
            {MODES.map((mode) => (
              <option key={mode}>{mode}</option>
            ))}
          </select>
        </div>
        <div className="field">
          <label htmlFor={`${idPrefix}-key`}>Key</label>
          <select id={`${idPrefix}-key`} name="key" defaultValue={initial.key}>
            {KEYS.map((key) => (
              <option key={key}>{key}</option>
            ))}
          </select>
        </div>
        {NUMBER_FIELDS.map((field) => (
          <div className="field" key={field.name}>
            <label htmlFor={`${idPrefix}-${field.name}`}>{field.label}</label>
            <input
              id={`${idPrefix}-${field.name}`}
              name={field.name}
              type="number"
              defaultValue={initial[field.name]}
              min={field.min}
              max={field.max}
              step={field.step}
              required
              aria-describedby={`${idPrefix}-${field.name}-hint`}
            />
            <small id={`${idPrefix}-${field.name}-hint`}>
              {field.min} to {field.max}, {field.hint}
            </small>
            {corrections[field.name] && (
              <small className="corrected" role="status">
                {corrections[field.name]}
              </small>
            )}
          </div>
        ))}
        <div className="field checkbox">
          <input
            id={`${idPrefix}-sustain_pedal`}
            name="sustain_pedal"
            type="checkbox"
            defaultChecked={initial.sustain_pedal}
          />
          <label htmlFor={`${idPrefix}-sustain_pedal`}>Sustain pedal</label>
        </div>
      </div>
      {error && <p role="alert">{error}</p>}
      <div className="buttons">
        <button
          type="button"
          aria-pressed={isPlaying}
          onClick={(event) => onPlay(readForm(event.currentTarget.form!))}
        >
          {isPlaying ? "On the keyboard now" : "Play on the keyboard"}
        </button>
        <button type="submit" disabled={busy !== null}>
          {busy === "saving" ? "Saving…" : submitLabel}
        </button>
        {onDelete && (
          <button
            type="button"
            disabled={busy !== null}
            onClick={() => run(onDelete, "deleting")}
          >
            {busy === "deleting" ? "Deleting…" : "Delete"}
          </button>
        )}
      </div>
    </form>
  );
}

export default PresetForm;
