import { useEffect, useSyncExternalStore } from "react";
import {
  SOUNDS,
  SOUND_NAMES,
  SOUND_NOUNS,
  chooseSound,
  chosenSound,
  loadInstrument,
  loadState,
  onSoundChange,
} from "./instruments.ts";

/** Which sound the keys play: recordings of a real piano, harp or strings, or the
 * synth. The choice is kept in this browser, like the theme. The recordings are
 * credited in the README and beside the files, in public/. */
function SoundMenu() {
  const sound = useSyncExternalStore(onSoundChange, chosenSound);
  const state = useSyncExternalStore(onSoundChange, () =>
    loadState(chosenSound()),
  );

  // The recordings start loading as soon as their sound is the choice, so they are
  // ready by the time the first key is pressed.
  useEffect(() => {
    void loadInstrument(sound);
  }, [sound]);

  let note = "";
  if (sound !== "synth" && state === "loading") {
    note = `Loading the ${SOUND_NOUNS[sound]}…`;
  }
  if (sound !== "synth" && state === "failed") {
    note = `The ${SOUND_NOUNS[sound]} didn't load, so the synth plays. Reload the page to try again.`;
  }

  return (
    // data-state says how far the recordings have got, for the styles.
    <div className="sound-menu" data-state={state}>
      <label className="mini-label" htmlFor="sound">
        Sound
      </label>
      <select
        id="sound"
        value={sound}
        onChange={(event) => {
          const picked = SOUNDS.find((s) => s === event.target.value);
          if (picked) chooseSound(picked);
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
