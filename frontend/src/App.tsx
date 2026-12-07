import { useEffect, useRef, useState } from "react";
import {
  ApiError,
  createPreset,
  deletePreset,
  getAccount,
  getChordMap,
  isSignedOut,
  listPresets,
  updatePreset,
} from "./api.ts";
import type {
  Account,
  ChordMap,
  Key,
  Mode,
  Preset,
  PresetInput,
  Suggestion,
} from "./api.ts";
import AccountMenu from "./AccountMenu.tsx";
import { SOUND_FIELDS, onSteps, type NumberName } from "./fields.ts";
import Keyboard from "./Keyboard.tsx";
import MoodHero from "./MoodHero.tsx";
import { LAYER_LEVEL } from "./instruments.ts";
import { inkThePage, moodOf, prettyKey } from "./moods.ts";
import SavePanel from "./SavePanel.tsx";
import ShapePanel from "./ShapePanel.tsx";
import ThemeSwitch from "./ThemeSwitch.tsx";

// The sound on the table before any preset is loaded: dreamy's starting sound, on
// the Classical piano, with the pedal up like the first demo preset.
const FIRST_SOUND: PresetInput = {
  name: "",
  mode: "dreamy",
  key: "C",
  ...moodOf("dreamy").start,
  sustain_pedal: false,
  instrument: "piano",
  layer: "none",
  layer_level: LAYER_LEVEL.first,
};

// Everything a preset holds but its id: its sound, and its name.
const FIELDS: (keyof PresetInput)[] = ["name", ...SOUND_FIELDS];

/** A preset's sound and name, without its id: what goes on the table. */
function soundOf(preset: PresetInput): PresetInput {
  return Object.fromEntries(
    FIELDS.map((field) => [field, preset[field]]),
  ) as PresetInput;
}

const sameSound = (a: PresetInput, b: PresetInput) =>
  FIELDS.every((field) => a[field] === b[field]);

/** Ask the backend for the list. A failure comes back as a value, not a throw. */
async function loadPresets(): Promise<Preset[] | ApiError> {
  try {
    return await listPresets();
  } catch (problem) {
    if (problem instanceof ApiError) return problem;
    throw problem;
  }
}

/** What "Back to my sound" restores. */
type Snapshot = {
  sound: PresetInput;
  loadedId: number | null;
  shaped: boolean;
};

function App() {
  // null means the first reply has not arrived yet.
  const [presets, setPresets] = useState<Preset[] | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  // Who is signed in: null for a guest, undefined until the backend has said.
  const [account, setAccount] = useState<Account | null | undefined>();
  // The one sound on the table: the Mood, Shape, Play and Save panels all show it.
  const [sound, setSound] = useState<PresetInput>(FIRST_SOUND);
  // The preset the sound came from, if any: Update writes to it.
  const [loadedId, setLoadedId] = useState<number | null>(null);
  // Has the player shaped this sound since it was loaded? A new mood then keeps it.
  const [shaped, setShaped] = useState(false);
  // Has the player done anything yet? Until then the first preset may be loaded.
  const touched = useRef(false);
  const [undo, setUndo] = useState<Snapshot | null>(null);
  // A run of mood picks keeps the sound from before the first one.
  const moodRun = useRef(false);
  const [notice, setNotice] = useState<{
    text: string;
    canUndo: boolean;
    at: number;
  } | null>(null);
  const [toastShown, setToastShown] = useState(false);
  const toast = useRef<HTMLDivElement>(null);
  const [stampId, setStampId] = useState<number | null>(null);
  const [chordMap, setChordMap] = useState<ChordMap | null>(null);
  const [chordMapError, setChordMapError] = useState<string | null>(null);
  const [accountRequest, setAccountRequest] = useState(0);
  const [askRequest, setAskRequest] = useState(0);
  // Where a guest's "Sign in" came from, so signing in goes back there.
  const signInFrom = useRef<"save" | "ask" | null>(null);
  const nameInput = useRef<HTMLInputElement>(null);

  const listLoaded = presets !== null;
  const loaded = presets?.find((preset) => preset.id === loadedId);
  const edited = loaded !== undefined && !sameSound(soundOf(loaded), sound);
  // The player's next step lights its plate: play a chord first, then shape the
  // sound, then keep it. A sound that is not saved as it is waits for Save.
  const [played, setPlayed] = useState(false);
  const nextStep = !played
    ? "play"
    : loadedId === null || edited
      ? "save"
      : "shape";
  const { mode, key, density, spread } = sound;

  // The page's accent is the ink of the mood that is playing.
  useEffect(() => inkThePage(mode), [mode]);

  // The notes depend on these four values only. Ask the backend again when one
  // changes, and keep the old map on screen until the new one arrives.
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

  /** Show a new list. A preset that is gone is no longer the loaded one. */
  function showList(result: Preset[] | ApiError): Preset[] | null {
    if (result instanceof ApiError) {
      setLoadError(result.message);
      return null;
    }
    setPresets(result);
    setLoadError(null);
    setLoadedId((id) =>
      result.some((preset) => preset.id === id) ? id : null,
    );
    return result;
  }

  useEffect(() => {
    loadPresets().then((result) => {
      const list = showList(result);
      // The first preset goes on the table, unless the player has already begun.
      if (list && list.length > 0 && !touched.current) {
        setSound(soundOf(list[0]));
        setLoadedId(list[0].id);
      }
    });
    // A failure here also fails the list, which says why: treat it as a guest.
    getAccount().then(setAccount, () => setAccount(null));
  }, []);

  // A message: read out at once, and shown for a while at the bottom of the page.
  function say(text: string, canUndo = false) {
    setNotice({ text, canUndo, at: Date.now() });
    setToastShown(true);
  }

  useEffect(() => {
    if (!notice) return;
    const wait = notice.canUndo ? 10_000 : 2600 + notice.text.length * 45;
    let timer = setTimeout(function hide() {
      // Stays while the pointer or the keyboard is on it.
      if (toast.current?.matches(":hover, :focus-within")) {
        timer = setTimeout(hide, 1500);
        return;
      }
      setToastShown(false);
    }, wait);
    return () => clearTimeout(timer);
  }, [notice]);

  /** Something replaces the sound on the table: keep what was there, so "Back to
   * my sound" can bring it back. */
  function replace(
    message: string,
    next: PresetInput,
    nextLoadedId: number | null,
    fromMood = false,
  ) {
    if (!(fromMood && moodRun.current && undo)) {
      setUndo({ sound, loadedId, shaped });
    }
    moodRun.current = fromMood;
    touched.current = true;
    setSound(next);
    setLoadedId(nextLoadedId);
    setShaped(false);
    say(message, true);
  }

  function backToMySound() {
    if (!undo) return;
    setSound(undo.sound);
    setLoadedId(undo.loadedId);
    setShaped(undo.shaped);
    setUndo(null);
    moodRun.current = false;
    say("Back to your sound.");
  }

  /** The player shaped the sound themselves. */
  function shape(change: Partial<PresetInput>, isShape = true) {
    touched.current = true;
    moodRun.current = false;
    setSound((before) => ({ ...before, ...change }));
    if (isShape) setShaped(true);
  }

  function chooseMood(next: Mode) {
    if (next === sound.mode) return;
    const mood = moodOf(next);
    if (shaped) {
      shape({ mode: next }, false); // their own shape stays; only the chords change
      return;
    }
    // Not shaped yet: the new mood brings its own starting sound. The key stays.
    replace(
      `${mood.label} brings its own starting sound.`,
      { ...sound, mode: next, ...mood.start },
      loadedId,
      true,
    );
  }

  function resetToMood() {
    const mood = moodOf(sound.mode);
    replace(
      `Back to ${mood.label}'s starting sound.`,
      { ...sound, ...mood.start },
      loadedId,
    );
  }

  function suggested(suggestion: Suggestion) {
    // The AI shapes the chords and how they are played; the instrument stays.
    const preset = onSteps({ ...sound, ...suggestion });
    replace(
      `Suggested ${preset.name} (${moodOf(preset.mode).label}, ${prettyKey(preset.key)}). It's on the keyboard; press Save to keep it.`,
      preset,
      null,
    );
  }

  // After a write: fetch the list again so the page shows what the backend really
  // holds, and say that it worked. Without both, a user who sees no change tries
  // again and saves a duplicate. The message waits for the list, so the two appear
  // together, never "Added" over a list that does not have the preset yet.
  async function finish(message: string) {
    showList(await loadPresets());
    say(message);
  }

  /** The sign-in ended elsewhere: the guest's view again, with the sound kept. */
  async function signedOutElsewhere() {
    setAccount(null);
    showList(await loadPresets());
  }

  /** A write that may find the sign-in gone: show the guest's view, then say why. */
  async function write<T>(action: () => Promise<T>): Promise<T> {
    try {
      return await action();
    } catch (problem) {
      if (isSignedOut(problem)) await signedOutElsewhere();
      throw problem;
    }
  }

  function stamp(id: number) {
    setStampId(id);
    setTimeout(() => setStampId((now) => (now === id ? null : now)), 900);
  }

  async function saveNew() {
    const created = await write(() => createPreset(sound));
    setSound(soundOf(created)); // what the backend stored, its tidied name included
    setLoadedId(created.id);
    setShaped(false);
    stamp(created.id);
    await finish(`Added ${created.name}.`);
  }

  async function update() {
    if (loadedId === null) return;
    const stored = await write(() => updatePreset(loadedId, sound));
    setSound(soundOf(stored));
    setShaped(false);
    stamp(stored.id);
    await finish(`Saved changes to ${stored.name}.`);
  }

  async function remove(preset: Preset) {
    await write(() => deletePreset(preset.id));
    if (loadedId === preset.id) setLoadedId(null); // the sound stays on the table
    await finish(`Deleted ${preset.name}.`);
  }

  /** Signed in, out, or deleted: the list is another one now; the sound stays. */
  async function accountChanged(next: Account | null, message: string) {
    setAccount(next);
    const list = showList(await loadPresets());
    // The sound on the table may be one of the new list's presets: then it is that one.
    const same = list?.find((preset) => sameSound(soundOf(preset), sound));
    setLoadedId(same ? same.id : null);
    say(message);
    const from = signInFrom.current;
    signInFrom.current = null;
    if (next && from === "save") nameInput.current?.focus();
    if (next && from === "ask") setAskRequest((n) => n + 1);
  }

  // A loaded id with no ticket: the preset is saved, but the list on screen is
  // older than it (the refresh after the save failed). Still saved, so say so.
  const origin = loaded
    ? { label: loaded.name, edited }
    : loadedId !== null
      ? { label: sound.name, edited: false }
      : {
          label: sound.name.trim()
            ? `${sound.name.trim()} · not saved`
            : "Not saved",
          edited: false,
        };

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
          <AccountMenu
            account={account}
            onChange={accountChanged}
            openRequest={accountRequest}
          />
          <ThemeSwitch />
        </div>
      </header>

      <main className="main">
        {/* Every message, read out by screen readers as it changes. */}
        <p role="status" className="notice sr-only">
          {notice?.text ?? ""}
        </p>

        <div className="top-row">
          <MoodHero
            sound={sound}
            account={account}
            scale={
              chordMap?.mode === sound.mode && chordMap.key === sound.key
                ? chordMap.scale
                : null
            }
            origin={origin}
            onMood={chooseMood}
            onSuggestion={suggested}
            onNotice={(text) => say(text)}
            onSignIn={() => {
              signInFrom.current = "ask";
              setAccountRequest((n) => n + 1);
            }}
            onSignedOut={signedOutElsewhere}
            askRequest={askRequest}
          />
          <ShapePanel
            sound={sound}
            onNumber={(name: NumberName, value: number) =>
              shape({ [name]: value })
            }
            onKey={(next: Key) => shape({ key: next }, false)}
            onPedal={(on: boolean) => shape({ sustain_pedal: on })}
            onReset={resetToMood}
            lit={nextStep === "shape"}
          />
        </div>

        <section
          aria-labelledby="play-heading"
          className={nextStep === "play" ? "plate wide lit" : "plate wide"}
        >
          <div className="in">
            <div className="sec-head">
              <h2 id="play-heading" className="tag">
                <span>Play</span>
              </h2>
              <span className="rule" aria-hidden="true" />
            </div>
            {!listLoaded && !loadError && <p>Loading the chords…</p>}
            {listLoaded && chordMap === null && chordMapError && (
              <p role="alert">{chordMapError}</p>
            )}
            {listLoaded && chordMap === null && !chordMapError && (
              <p>Loading the chords…</p>
            )}
            {chordMap && (
              <Keyboard
                chordMap={chordMap}
                settings={sound}
                sustainPedal={sound.sustain_pedal}
                problem={chordMapError}
                onPlay={() => setPlayed(true)}
                onChoice={(change) => shape(change, false)}
              />
            )}
          </div>
        </section>

        <SavePanel
          presets={presets}
          loadError={loadError}
          account={account}
          loadedId={loadedId}
          sound={sound}
          onName={(name) => setSound((before) => ({ ...before, name }))}
          onLoad={(preset) =>
            replace(`Loaded ${preset.name}.`, soundOf(preset), preset.id)
          }
          onSaveNew={saveNew}
          onUpdate={update}
          onDelete={remove}
          onReload={() => loadPresets().then(showList)}
          onSignIn={() => {
            signInFrom.current = "save";
            setAccountRequest((n) => n + 1);
          }}
          stampId={stampId}
          nameInput={nameInput}
          lit={nextStep === "save"}
        />
      </main>

      {notice && toastShown && (
        <div className="toast" ref={toast} key={notice.at}>
          {/* Shown, not read out again: the status line above already said it. */}
          <span className="t-msg" aria-hidden="true">
            {notice.text}
          </span>
          {notice.canUndo && undo && (
            <button type="button" className="t-undo" onClick={backToMySound}>
              Back to my sound
            </button>
          )}
        </div>
      )}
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
