import { useEffect, useSyncExternalStore } from "react";
import {
  LAYER_LEVEL,
  SOUNDS,
  SOUND_NAMES,
  SOUND_NOUNS,
  chooseLayer,
  chooseLayerLevel,
  chosenLayer,
  chosenLayerLevel,
  chosenSound,
  loadInstrument,
  loadState,
  onSoundChange,
} from "./instruments.ts";
import type { Layer } from "./instruments.ts";

/** A second sound under the first, such as strings under the piano, and how loud it
 * is beside it. Both play every chord, shaped by the same settings. The choice is
 * kept in this browser, like the Sound menu's. */
function LayerMenu() {
  const sound = useSyncExternalStore(onSoundChange, chosenSound);
  const layer = useSyncExternalStore(onSoundChange, chosenLayer);
  const level = useSyncExternalStore(onSoundChange, chosenLayerLevel);
  const state = useSyncExternalStore(onSoundChange, () => {
    const now = chosenLayer();
    return now === "none" ? "ready" : loadState(now);
  });

  // The layer's recordings start loading as soon as it is chosen.
  useEffect(() => {
    if (layer !== "none") void loadInstrument(layer);
  }, [layer]);

  let note = "";
  if (layer !== "none" && layer === sound) {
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
          if (picked) chooseLayer(picked);
        }}
      >
        <option value="none">None</option>
        {SOUNDS.map((s) => (
          // The sound itself can't be its own layer.
          <option key={s} value={s} disabled={s === sound}>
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
            onChange={(event) => chooseLayerLevel(Number(event.target.value))}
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
