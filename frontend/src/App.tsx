import { useEffect, useState } from "react";
import {
  ApiError,
  createPreset,
  deletePreset,
  getAccount,
  getChordMap,
  listPresets,
  updatePreset,
} from "./api.ts";
import type { Account, ChordMap, Preset, PresetInput } from "./api.ts";
import AccountMenu from "./AccountMenu.tsx";
import AskAI from "./AskAI.tsx";
import { onSteps } from "./fields.ts";
import Keyboard from "./Keyboard.tsx";
import PresetForm from "./PresetForm.tsx";
import ThemeSwitch from "./ThemeSwitch.tsx";

/** What the keyboard plays: one form's values. `form` is "add" or "edit-3". */
type Playing = { form: string; values: PresetInput };

// What the add form starts with: the backend's own defaults.
const NEW_PRESET: PresetInput = {
  name: "",
  mode: "dreamy",
  key: "C",
  density: 4,
  spread: 2,
  velocity: 80,
  tone: 50,
  space: 40,
  strum_ms: 0,
  attack_ms: 0,
  ring_s: 4,
  sustain_pedal: false,
};

/** Ask the backend for the list. A failure comes back as a value, not a throw. */
async function loadPresets(): Promise<Preset[] | ApiError> {
  try {
    return await listPresets();
  } catch (problem) {
    if (problem instanceof ApiError) return problem;
    throw problem;
  }
}

function App() {
  // null means the first reply has not arrived yet.
  const [presets, setPresets] = useState<Preset[] | null>(null);
  // Who is signed in: null for a guest, undefined until the backend has said.
  const [account, setAccount] = useState<Account | null | undefined>();
  const [loadError, setLoadError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [addFormVersion, setAddFormVersion] = useState(0);
  // What the add form starts with: the backend's defaults, or the AI's suggestion.
  const [addStart, setAddStart] = useState<PresetInput>(NEW_PRESET);
  // null means nobody chose yet, or the chosen preset was deleted.
  const [chosen, setChosen] = useState<Playing | null>(null);
  const [chordMap, setChordMap] = useState<ChordMap | null>(null);
  const [chordMapError, setChordMapError] = useState<string | null>(null);

  // The keyboard plays the chosen form if it still exists, else the first preset,
  // else the add form's starting values.
  const chosenExists =
    chosen !== null &&
    (chosen.form === "add" ||
      presets?.some((preset) => `edit-${preset.id}` === chosen.form));
  const firstPreset = presets?.[0];
  const playing: Playing = chosenExists
    ? chosen
    : firstPreset
      ? { form: `edit-${firstPreset.id}`, values: firstPreset }
      : { form: "add", values: addStart };
  const saved = presets?.find((preset) => `edit-${preset.id}` === playing.form);
  const sound = playing.values;
  const isSaved =
    saved !== undefined &&
    (Object.keys(sound) as (keyof PresetInput)[]).every(
      (field) => sound[field] === saved[field],
    );
  const { mode, key, density, spread } = sound;

  // The notes depend on these four values only. Ask the backend again when one
  // changes, and keep the old map on screen until the new one arrives.
  const listLoaded = presets !== null;
  useEffect(() => {
    if (!listLoaded) return;
    let outdated = false; // a newer request was sent: ignore this reply
    getChordMap(mode, key, density, spread).then(
      (map) => {
        if (outdated) return;
        setChordMap(map);
        setChordMapError(null);
      },
      (problem) => {
        if (outdated) return;
        // The old map stays, so the keyboard keeps its place; it is told why it
        // must not play, and hides its keys until a good map arrives.
        setChordMapError(
          problem instanceof ApiError
            ? problem.message
            : "Something went wrong in the page. Reload it and try again.",
        );
      },
    );
    return () => {
      outdated = true;
    };
  }, [listLoaded, mode, key, density, spread]);

  function showList(result: Preset[] | ApiError) {
    if (result instanceof ApiError) {
      setLoadError(result.message);
    } else {
      setPresets(result);
      setLoadError(null);
    }
  }

  useEffect(() => {
    loadPresets().then(showList); // once, when the page opens
    // A failure here also fails the list, which says why: treat it as a guest.
    getAccount().then(setAccount, () => setAccount(null));
  }, []);

  /** Signed in, out, or deleted: the list is another one now, so start afresh. */
  async function accountChanged(next: Account | null, message: string) {
    setNotice(null);
    setAccount(next);
    setChosen(null);
    setAddStart(NEW_PRESET);
    setAddFormVersion((version) => version + 1);
    await finish(message);
  }

  // After a write: fetch the list again so the page shows what the backend really
  // holds, and say that it worked. Without both, a user who sees no change tries
  // again and saves a duplicate. The message waits for the list, so the two appear
  // together, never "Added" over a list that does not have the preset yet.
  async function finish(message: string) {
    const result = await loadPresets();
    setNotice(message);
    showList(result);
  }

  async function add(values: PresetInput) {
    setNotice(null);
    const created = await createPreset(values);
    setAddStart(NEW_PRESET);
    setAddFormVersion((version) => version + 1); // a new key: a fresh, empty form
    setChosen({ form: `edit-${created.id}`, values: created }); // play the new one
    await finish(`Added ${created.name}.`);
  }

  /** The AI's preset fills the add form and plays. It is saved only by Add preset. */
  function suggested(suggestion: PresetInput) {
    const preset = onSteps(suggestion);
    setAddStart(preset);
    setAddFormVersion((version) => version + 1); // a new key: a form with its values
    setChosen({ form: "add", values: preset });
    setNotice(
      `Suggested ${preset.name} (${preset.mode}, ${preset.key}). It is on the keyboard; click Add preset to keep it.`,
    );
  }

  async function save(id: number, values: PresetInput) {
    setNotice(null);
    const stored = await updatePreset(id, values);
    if (playing.form === `edit-${id}`) {
      setChosen({ form: `edit-${id}`, values: stored });
    }
    await finish(`Saved ${stored.name}.`);
  }

  async function remove(preset: Preset) {
    setNotice(null);
    await deletePreset(preset.id);
    await finish(`Deleted ${preset.name}.`);
  }

  // React shows every {value} below as plain text, so a preset name is never run
  // as HTML or turned into a link, whatever the user typed.
  return (
    <div className="wrap">
      <header className="top">
        <h1 className="brand">
          <Logo />
          Psanter
        </h1>
        <div className="top-right">
          <AccountMenu account={account} onChange={accountChanged} />
          <ThemeSwitch />
        </div>
      </header>

      <main className="main">
        <p className="lead">
          Press one key and hear a whole chord that fits the feeling you picked.
        </p>
        <p role="status" className="notice">
          {notice}
        </p>

        {listLoaded && (
          <section aria-labelledby="keyboard-heading" className="plate wide">
            <div className="in">
              <h2 id="keyboard-heading" className="tag">
                <span>Keyboard</span>
              </h2>
              <p>
                Playing: {sound.name.trim() || "a new sound"} ({sound.mode},{" "}
                {sound.key}){isSaved ? "" : ", not saved yet"}
              </p>
              {chordMap === null && chordMapError && (
                <p role="alert">{chordMapError}</p>
              )}
              {chordMap === null && !chordMapError && (
                <p>Loading the chords…</p>
              )}
              {chordMap && (
                <Keyboard
                  chordMap={chordMap}
                  settings={sound}
                  sustainPedal={sound.sustain_pedal}
                  problem={chordMapError}
                />
              )}
            </div>
          </section>
        )}

        <section aria-labelledby="presets-heading" className="plate">
          <div className="in">
            <h2 id="presets-heading" className="tag">
              <span>Presets</span>
            </h2>
            {account === null && presets && (
              <p>These are the demo presets. Sign in to keep your own.</p>
            )}
            {loadError && <p role="alert">{loadError}</p>}
            {presets === null && !loadError && <p>Loading presets…</p>}
            {presets?.length === 0 && (
              <p>No presets yet. Add your first one below.</p>
            )}
            <ul className="presets">
              {presets?.map((preset) => (
                // The key is the preset's id, never its position in the list: after a
                // delete, a position would hand one preset's open form to the next.
                <li key={preset.id}>
                  <details>
                    <summary>
                      {preset.name} ({preset.mode}, {preset.key})
                    </summary>
                    <PresetForm
                      // A new key when the saved values change: React builds a fresh
                      // form, so the inputs show what the backend stored.
                      key={JSON.stringify(preset)}
                      idPrefix={`edit-${preset.id}`}
                      initial={preset}
                      submitLabel="Save changes"
                      savedLabel="Saved"
                      onSubmit={(values) => save(preset.id, values)}
                      onDelete={() => remove(preset)}
                      canSave={Boolean(account)}
                      isPlaying={playing.form === `edit-${preset.id}`}
                      onPlay={(values) =>
                        setChosen({ form: `edit-${preset.id}`, values })
                      }
                    />
                  </details>
                </li>
              ))}
            </ul>
          </div>
        </section>

        {/* With no list, nothing else can work either: only the error is shown. */}
        <section
          aria-labelledby="add-heading"
          className="plate"
          hidden={presets === null}
        >
          <div className="in">
            <h2 id="add-heading" className="tag">
              <span>Add a preset</span>
            </h2>
            {account ? (
              <AskAI onSuggestion={suggested} />
            ) : (
              <p>Sign in to ask the AI for a preset that fits a feeling.</p>
            )}
            <PresetForm
              key={addFormVersion}
              idPrefix="add"
              initial={addStart}
              submitLabel="Add preset"
              savedLabel={
                addStart === NEW_PRESET ? "Starting values" : "AI suggestion"
              }
              onSubmit={add}
              canSave={Boolean(account)}
              isPlaying={playing.form === "add"}
              onPlay={(values) => setChosen({ form: "add", values })}
            />
          </div>
        </section>
      </main>
    </div>
  );
}

/** The brand mark: a piano's keybed seen as a printed playbill, with two of its
 * keys lit, one in the mood's ink. */
function Logo() {
  return (
    <svg className="logo" viewBox="0 0 32 24" aria-hidden="true">
      <path
        d="M2 21 L9 3 H23 L30 21 Z"
        fill="none"
        stroke="currentColor"
        strokeWidth="2.2"
        strokeLinejoin="miter"
      />
      <path
        d="M4.6 18 H27.4 M5.6 15.5 H26.4 M6.6 13 H25.4 M7.5 10.5 H24.5 M8.5 8 H23.5"
        stroke="currentColor"
        strokeWidth="1"
        opacity="0.5"
      />
      <rect
        className="lit"
        x="11"
        y="11.5"
        width="4"
        height="4"
        transform="rotate(45 13 13.5)"
      />
      <rect
        x="18"
        y="8.5"
        width="4"
        height="4"
        fill="currentColor"
        transform="rotate(45 20 10.5)"
      />
    </svg>
  );
}

export default App;
