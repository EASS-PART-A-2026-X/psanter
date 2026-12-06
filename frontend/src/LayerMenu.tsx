import { useEffect, useSyncExternalStore } from "react";
import {
  LAYER_LEVEL,
  SOUNDS,
  SOUND_NAMES,
  SOUND_NOUNS,
  loadInstrument,
  loadState,
  onLoadChange,
} from "./instruments.ts";
import type { Choice, Layer } from "./instruments.ts";

type Props = {
  choice: Choice; // the instrument, layer and level of the sound on the table
  onChange: (change: Partial<Choice>) => void;
};

/** A second instrument under the first, such as strings under the piano, and how
 * loud it is beside it. Both play every chord, shaped by the same settings. Like
 * the Sound menu, it is part of the sound on the table, so a preset saves it. */
function LayerMenu({ choice, onChange }: Props) {
  const { instrument, layer, layer_level: level } = choice;
  const state = useSyncExternalStore(onLoadChange, () =>
    layer === "none" ? "ready" : loadState(layer),
  );

  // The layer's recordings start loading as soon as it is on the table.
  useEffect(() => {
    if (layer !== "none") void loadInstrument(layer);
  }, [layer]);

  let note = "";
  if (layer !== "none" && layer === instrument) {
    note = "The layer is the same as the sound, so it adds nothing.";
  } else if (layer !== "none" && layer !== "synth" && state === "loading") {
    note = `Loading the ${SOUND_NOUNS[layer]}…`;
  } else if (layer !== "none" && layer !== "synth" && state === "failed") {
    note = `The ${SOUND_NOUNS[layer]} didn't load, so there is no layer. Reload the page to try again.`;
  }

  return (
    // data-state says how far the layer's recordings have got, for the styles.
    <div className="layer-menu" data-state={state}>
      <label className="mini-label" htmlFor="layer">
        Layer
      </label>
      <select
        id="layer"
        value={layer}
        onChange={(event) => {
          const picked: Layer | undefined =
            event.target.value === "none"
              ? "none"
              : SOUNDS.find((s) => s === event.target.value);
          if (picked) onChange({ layer: picked });
        }}
      >
        <option value="none">None</option>
        {SOUNDS.map((s) => (
          // The sound itself can't be its own layer.
          <option key={s} value={s} disabled={s === instrument}>
            {SOUND_NAMES[s]}
          </option>
        ))}
      </select>
      {layer !== "none" && (
        <span className="layer-mix">
          <input
            type="range"
            aria-label="Layer level"
            aria-valuetext={`${level}%`}
            min={LAYER_LEVEL.lowest}
            max={LAYER_LEVEL.highest}
            step={LAYER_LEVEL.step}
            value={level}
            onChange={(event) =>
              onChange({ layer_level: Number(event.target.value) })
            }
          />
          <span className="layer-level" aria-hidden="true">
            {level}%
          </span>
        </span>
      )}
      <span role="status">{note}</span>
    </div>
  );
}

export default LayerMenu;
