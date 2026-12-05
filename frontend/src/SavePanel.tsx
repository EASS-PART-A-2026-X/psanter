import {
  useRef,
  useState,
  type CSSProperties,
  type RefObject,
  type SubmitEvent,
} from "react";
import { ApiError } from "./api.ts";
import type { Account, Preset, PresetInput } from "./api.ts";
import { moodOf, prettyKey } from "./moods.ts";
import { outline, ring } from "./radarGeometry.ts";

type Props = {
  /** null until the first list arrives. */
  presets: Preset[] | null;
  /** Why the list could not be loaded, or null. */
  loadError: string | null;
  /** null for a guest, undefined while the page is still asking. */
  account: Account | null | undefined;
  /** The preset on the table, if the sound came from one. */
  loadedId: number | null;
  /** The sound on the table; its name is the name field. */
  sound: PresetInput;
  onName: (name: string) => void;
  onLoad: (preset: Preset) => void;
  onSaveNew: () => Promise<void>;
  onUpdate: () => Promise<void>;
  onDelete: (preset: Preset) => Promise<void>;
  onReload: () => void;
  /** The guest's "Sign in": opens the account menu. */
  onSignIn: () => void;
  /** The preset whose save the backend just confirmed: its ticket is stamped. */
  stampId: number | null;
  /** The name field, so the page can put the cursor there after signing in. */
  nameInput: RefObject<HTMLInputElement | null>;
  /** Saving is the player's next step: the plate takes the mood's ink. */
  lit?: boolean;
};

// Each ticket gets an angular outline, picked from its id, so it never changes.
const OUTLINES = [
  "hex",
  "slant",
  "arrow",
  "octa",
  "trap",
  "tab",
  "stub",
  "bow",
];
const FIELDS: (keyof PresetInput)[] = [
  "mode",
  "key",
  "density",
  "spread",
  "velocity",
  "tone",
  "space",
  "strum_ms",
  "attack_ms",
  "ring_s",
  "sustain_pedal",
];

function outlineOf(id: number): string {
  let hash = 2166136261;
  for (const c of `preset-${id}`) {
    hash = Math.imul(hash ^ c.charCodeAt(0), 16777619) >>> 0;
  }
  return OUTLINES[hash % OUTLINES.length];
}

/** A preset's emblem is its own sound: the radar's eight settings, drawn small
 * in its mood's ink. Two presets look different exactly when they sound different. */
function ShapeMark({ preset }: { preset: Preset }) {
  return (
    <svg className="p-emb" viewBox="-12 -12 24 24" aria-hidden="true">
      <polygon className="p-ring" points={ring(11, 0, 0, 2)} />
      <polygon className="p-fill" points={outline(preset, 2.5, 11, 0, 0, 2)} />
    </svg>
  );
}

/** The Save panel: the name and the buttons that keep the sound on the table,
 * then the presets as tickets. A ticket loads its preset onto the table. */
function SavePanel({
  presets,
  loadError,
  account,
  loadedId,
  sound,
  onName,
  onLoad,
  onSaveNew,
  onUpdate,
  onDelete,
  onReload,
  onSignIn,
  stampId,
  nameInput,
  lit = false,
}: Props) {
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<"saving" | "updating" | number | null>(null);
  const [confirming, setConfirming] = useState<number | null>(null);
  // Read at once, unlike state: two clicks in the same instant send one request.
  const sending = useRef(false);

  const loaded = presets?.find((preset) => preset.id === loadedId);
  const changed =
    loaded !== undefined &&
    (FIELDS.some((field) => loaded[field] !== sound[field]) ||
      sound.name.trim() !== loaded.name);
  // When the loaded preset keeps its name, Update is the main action: Save as new
  // would make a second preset with the same name.
  const updateLeads = changed && sound.name.trim() === loaded?.name;

  async function run(
    kind: "saving" | "updating" | number,
    action: () => Promise<void>,
  ) {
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

  function save(kind: "saving" | "updating") {
    // The frontend's own check, before any request: the browser's "required" lets
    // a name of only spaces through, and the backend would answer it with a 422.
    if (!sound.name.trim()) {
      setError("Give the preset a name before saving.");
      nameInput.current?.focus();
      return;
    }
    run(kind, kind === "saving" ? onSaveNew : onUpdate);
  }

  function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault(); // stay on the page: the browser would reload it
    save(updateLeads ? "updating" : "saving"); // Enter does the main action
  }

  return (
    <section
      aria-labelledby="save-heading"
      className={lit ? "plate lit" : "plate"}
    >
      <div className="in">
        <div className="sec-head">
          <h2 id="save-heading" className="tag">
            <span>Save</span>
          </h2>
          <span className="rule" aria-hidden="true" />
          {presets && (
            <span className="count">
              {presets.length}
              <span className="sr-only"> presets</span>
            </span>
          )}
          <button
            type="button"
            className="icon-btn"
            aria-label="Reload presets"
            title="Reload presets"
            onClick={onReload}
          >
            <svg viewBox="0 0 18 18" aria-hidden="true">
              <path
                d="M14.5 9a5.5 5.5 0 1 1-1.8-4.1"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
              />
              <path
                d="M14.8 2.8v3.4h-3.4"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
          </button>
        </div>

        {account === null && presets && (
          <p className="guest-note">
            <span>
              These are the demo presets. <b>Sign in to keep your own.</b>
            </span>
            <button type="button" className="secondary" onClick={onSignIn}>
              Sign in
            </button>
          </p>
        )}

        {account && presets && (
          <form className="save-row" onSubmit={handleSubmit}>
            <label htmlFor="preset-name" className="sr-only">
              Preset name
            </label>
            <input
              id="preset-name"
              ref={nameInput}
              value={sound.name}
              onChange={(event) => {
                setError(null);
                onName(event.target.value);
              }}
              maxLength={60}
              placeholder="Name"
              autoComplete="off"
              aria-invalid={error === "Give the preset a name before saving."}
              aria-describedby={error ? "save-error" : undefined}
            />
            <button
              type="submit"
              className={updateLeads ? "secondary" : undefined}
              disabled={busy !== null}
            >
              {busy === "saving" ? "Saving…" : loaded ? "Save as new" : "Save"}
            </button>
            {changed && (
              <button
                type="button"
                className={updateLeads ? "primary" : "secondary"}
                disabled={busy !== null}
                onClick={() => save("updating")}
              >
                {busy === "updating" ? "Saving…" : "Update"}
              </button>
            )}
          </form>
        )}
        {error && (
          <p role="alert" id="save-error">
            {error}
          </p>
        )}

        {loadError && (
          <div role="alert" className="alert">
            <span>{loadError}</span>
            <button type="button" className="secondary" onClick={onReload}>
              Reload list
            </button>
          </div>
        )}
        {presets === null && !loadError && (
          <p className="loading">Loading presets…</p>
        )}
        {presets?.length === 0 && (
          <p className="empty">
            No presets yet. Shape a sound, give it a name, and press Save.
          </p>
        )}

        {presets && presets.length > 0 && (
          <ul className="tickets" aria-label="Presets">
            {presets.map((preset) => {
              const mood = moodOf(preset.mode);
              const isLoaded = preset.id === loadedId;
              const asking = confirming === preset.id;
              const classes = ["ticket"];
              if (isLoaded) classes.push("on");
              if (preset.id === stampId) classes.push("stamped");
              if (busy === preset.id) classes.push("busy");
              return (
                <li
                  key={preset.id}
                  className={classes.join(" ")}
                  style={
                    {
                      "--pl": mood.ink.light,
                      "--pd": mood.ink.dark,
                    } as CSSProperties
                  }
                >
                  <span className="p-shape">
                    <button
                      type="button"
                      className={`preset-load sh-${outlineOf(preset.id)}`}
                      aria-current={isLoaded || undefined}
                      onClick={() => onLoad(preset)}
                    >
                      <ShapeMark preset={preset} />
                      <span className="p-name">{preset.name}</span>
                      <span className="p-meta">
                        {mood.label} · {prettyKey(preset.key)}
                      </span>
                    </button>
                  </span>
                  {account && (
                    <button
                      type="button"
                      className={asking ? "preset-del confirm" : "preset-del"}
                      aria-label={
                        asking
                          ? `Confirm: delete ${preset.name}`
                          : `Delete ${preset.name}`
                      }
                      disabled={busy !== null}
                      autoFocus={asking}
                      // No time limit: moving away or Escape takes the question back.
                      onBlur={() => asking && setConfirming(null)}
                      onKeyDown={(event) => {
                        if (event.key === "Escape" && asking) {
                          event.stopPropagation();
                          setConfirming(null);
                        }
                      }}
                      onClick={() => {
                        if (!asking) {
                          setConfirming(preset.id);
                          return;
                        }
                        setConfirming(null);
                        run(preset.id, () => onDelete(preset));
                      }}
                    >
                      {busy === preset.id ? (
                        "…"
                      ) : asking ? (
                        "Delete"
                      ) : (
                        <svg
                          viewBox="0 0 16 16"
                          width="12"
                          height="12"
                          aria-hidden="true"
                        >
                          <path
                            d="M3.5 3.5l9 9M12.5 3.5l-9 9"
                            stroke="currentColor"
                            strokeWidth="1.8"
                          />
                        </svg>
                      )}
                    </button>
                  )}
                </li>
              );
            })}
          </ul>
        )}
      </div>
    </section>
  );
}

export default SavePanel;
