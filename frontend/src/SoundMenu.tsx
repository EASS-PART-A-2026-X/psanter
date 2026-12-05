import { useEffect, useSyncExternalStore } from "react";
import {
  SOUNDS,
  chooseSound,
  chosenSound,
  loadPiano,
  onSoundChange,
  pianoState,
} from "./piano.ts";
import type { Sound } from "./piano.ts";

const NAMES: Record<Sound, string> = {
  piano: "Classical piano",
  synth: "Synth",
};

/** Which sound the keys play: recordings of a real piano, or the synth. The choice
 * is kept in this browser, like the theme. The recordings are credited in the
 * README and in public/piano/, beside the files. */
function SoundMenu() {
  const sound = useSyncExternalStore(onSoundChange, chosenSound);
  const state = useSyncExternalStore(onSoundChange, pianoState);

  // The recordings start loading as soon as the piano is the choice, so they are
  // ready by the time the first key is pressed.
  useEffect(() => {
    if (sound === "piano") void loadPiano();
  }, [sound]);

  let note = "";
  if (sound === "piano" && state === "loading") note = "Loading the piano…";
  if (sound === "piano" && state === "failed") {
    note =
      "The piano didn't load, so the synth plays. Reload the page to try again.";
  }

  return (
    // data-piano says how far the recordings have got, for the styles below.
    <div className="sound-menu" data-piano={state}>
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
            {NAMES[s]}
          </option>
        ))}
      </select>
      <span role="status">{note}</span>
    </div>
  );
}

export default SoundMenu;
