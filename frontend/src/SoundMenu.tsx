import { useEffect, useSyncExternalStore } from "react";
import {
  SOUNDS,
  SOUND_NAMES,
  SOUND_NOUNS,
  loadInstrument,
  loadState,
  onLoadChange,
} from "./instruments.ts";
import type { Sound } from "./instruments.ts";

type Props = {
  value: Sound; // the instrument of the sound on the table
  onChange: (next: Sound) => void;
};

/** Which instrument the keys play: recordings of a real piano, harp, strings
 * or guitar, or the synth. It is part of the sound on the table, so a preset saves it. The
 * recordings are credited in the README and beside the files, in public/. */
function SoundMenu({ value, onChange }: Props) {
  const state = useSyncExternalStore(onLoadChange, () => loadState(value));

  // The recordings start loading as soon as their instrument is on the table, so
  // they are ready by the time the first key is pressed.
  useEffect(() => {
    void loadInstrument(value);
  }, [value]);

  let note = "";
  if (value !== "synth" && state === "loading") {
    note = `Loading the ${SOUND_NOUNS[value]}…`;
  }
  if (value !== "synth" && state === "failed") {
    note = `The ${SOUND_NOUNS[value]} didn't load, so the synth plays. Reload the page to try again.`;
  }

  return (
    // data-state says how far the recordings have got, for the styles.
    <div className="sound-menu" data-state={state}>
      <label className="mini-label" htmlFor="sound">
        Sound
      </label>
      <select
        id="sound"
        value={value}
        onChange={(event) => {
          const picked = SOUNDS.find((s) => s === event.target.value);
          if (picked) onChange(picked);
        }}
      >
        {SOUNDS.map((s) => (
          <option key={s} value={s}>
            {SOUND_NAMES[s]}
          </option>
        ))}
      </select>
      <span role="status">{note}</span>
    </div>
  );
}

export default SoundMenu;
