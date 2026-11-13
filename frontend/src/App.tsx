import { useEffect, useState } from "react";
import {
  ApiError,
  createPreset,
  deletePreset,
  listPresets,
  updatePreset,
} from "./api.ts";
import type { Preset, PresetInput } from "./api.ts";
import PresetForm from "./PresetForm.tsx";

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
  const [loadError, setLoadError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [addFormVersion, setAddFormVersion] = useState(0);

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
  }, []);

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
    setAddFormVersion((version) => version + 1); // a new key: a fresh, empty form
    await finish(`Added ${created.name}.`);
  }

  async function save(id: number, values: PresetInput) {
    setNotice(null);
    const saved = await updatePreset(id, values);
    await finish(`Saved ${saved.name}.`);
  }

  async function remove(preset: Preset) {
    setNotice(null);
    await deletePreset(preset.id);
    await finish(`Deleted ${preset.name}.`);
  }

  // React shows every {value} below as plain text, so a preset name is never run
  // as HTML or turned into a link, whatever the user typed.
  return (
    <main>
      <h1>Psanter</h1>
      <p>
        Press one key and hear a whole chord that fits the feeling you picked.
      </p>
      <p role="status" className="notice">
        {notice}
      </p>

      <section aria-labelledby="presets-heading">
        <h2 id="presets-heading">Presets</h2>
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
                  onSubmit={(values) => save(preset.id, values)}
                  onDelete={() => remove(preset)}
                />
              </details>
            </li>
          ))}
        </ul>
      </section>

      <section aria-labelledby="add-heading">
        <h2 id="add-heading">Add a preset</h2>
        <PresetForm
          key={addFormVersion}
          idPrefix="add"
          initial={NEW_PRESET}
          submitLabel="Add preset"
          onSubmit={add}
        />
      </section>
    </main>
  );
}

export default App;
