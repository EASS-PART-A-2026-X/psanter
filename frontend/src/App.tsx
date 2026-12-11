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
import ExpressiveSwitch from "./ExpressiveSwitch.tsx";
import { chooseExpressive, storedExpressive } from "./expressive.ts";
import Logo from "./Logo.tsx";
import RetryAlert from "./RetryAlert.tsx";
import SavePanel from "./SavePanel.tsx";
import Scene from "./Scene.tsx";
import ShapePanel from "./ShapePanel.tsx";
import ThemeSwitch from "./ThemeSwitch.tsx";
import Tour from "./Tour.tsx";
import { useTour, type TakeStage } from "./tour.ts";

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

/** A button in a message, such as the Undo of a save. */
type NoticeAction = { label: string; run: () => Promise<void> };

/** A message about a failed call, ready to show. */
const problemText = (problem: unknown) =>
  problem instanceof ApiError
    ? problem.message
    : "Something went wrong on this page. Try again.";

/** True while the player types in a text field, where Ctrl+Z undoes the typing. */
function isTyping(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  if (target.isContentEditable || target instanceof HTMLTextAreaElement) {
    return true;
  }
  return (
    target instanceof HTMLInputElement &&
    !["range", "radio", "checkbox", "button"].includes(target.type)
  );
}

function App() {
  // null means the first reply has not arrived yet.
  const [presets, setPresets] = useState<Preset[] | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  // Who is signed in: null for a guest, undefined until the backend has said.
  const [account, setAccount] = useState<Account | null | undefined>();
  // Expressive mode: each mood's own scene (expressive.ts). It starts off.
  const [expressive, setExpressive] = useState(storedExpressive);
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
  // canUndo: the message offers "Back to my sound"; action: another button.
  const [notice, setNotice] = useState<{
    text: string;
    canUndo: boolean;
    action?: NoticeAction;
    at: number;
  } | null>(null);
  const [toastShown, setToastShown] = useState(false);
  const toast = useRef<HTMLDivElement>(null);
  const [stampId, setStampId] = useState<number | null>(null);
  const [chordMap, setChordMap] = useState<ChordMap | null>(null);
  const [chordMapError, setChordMapError] = useState<string | null>(null);
  // Counts the requests for a chord map: only the newest one's reply is used.
  const chordMapAsk = useRef(0);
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
  // The guided tour (tour.ts), and where the recording is, for its last step.
  const tour = useTour();
  const [take, setTake] = useState<TakeStage>("none");
  const tourButton = useRef<HTMLButtonElement>(null);
  const { mode, key, density, spread } = sound;

  // The page's accent is the ink of the mood that is playing.
  useEffect(() => inkThePage(mode), [mode]);

  /** Ask for the chord map of the sound on the table. A reply that arrives after
   * a newer request was sent is out of date, and ignored. */
  async function askChordMap() {
    const ask = ++chordMapAsk.current;
    try {
      const map = await getChordMap(mode, key, density, spread);
      if (ask !== chordMapAsk.current) return;
      setChordMap(map);
      setChordMapError(null);
    } catch (problem) {
      if (ask !== chordMapAsk.current) return;
      // The old map stays, so the keyboard keeps its place; it is told why it
      // must not play, and hides its keys until a good map arrives.
      setChordMapError(problemText(problem));
    }
  }

  // The notes depend on these four values only. Ask the backend again when one
  // changes, and keep the old map on screen until the new one arrives.
  useEffect(() => {
    if (listLoaded) void askChordMap();
    // askChordMap reads only these values and refs.
    // eslint-disable-next-line react-hooks/exhaustive-deps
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

  /** The first list: its first preset goes on the table, unless the player has
   * already begun. The keys wait for it. */
  async function loadFirstList() {
    const list = showList(await loadPresets());
    if (list && list.length > 0 && !touched.current) {
      setSound(soundOf(list[0]));
      setLoadedId(list[0].id);
    }
  }

  /** The list again, as the backend holds it now. */
  const reloadList = () =>
    listLoaded ? loadPresets().then(showList) : loadFirstList();

  useEffect(() => {
    void loadFirstList();
    // A failure here also fails the list, which says why: treat it as a guest.
    getAccount().then(setAccount, () => setAccount(null));
    // Once, when the page opens.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // A message: read out at once, and shown for a while at the edge of the page.
  function say(text: string, canUndo = false, action?: NoticeAction) {
    setNotice({ text, canUndo, action, at: Date.now() });
    setToastShown(true);
  }

  useEffect(() => {
    if (!notice) return;
    const wait =
      notice.canUndo || notice.action ? 10_000 : 2600 + notice.text.length * 45;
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

  // Ctrl+Z (Cmd+Z on a Mac) is "Back to my sound" too, except in a text field,
  // where it undoes the typing.
  useEffect(() => {
    if (!undo) return;
    function onKeyDown(event: KeyboardEvent) {
      if (!(event.ctrlKey || event.metaKey) || event.shiftKey || event.altKey) {
        return;
      }
      if (event.key.toLowerCase() !== "z" && event.code !== "KeyZ") return;
      if (isTyping(event.target)) return;
      event.preventDefault();
      backToMySound();
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
    // backToMySound reads only undo and setters.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [undo]);

  /** The player shaped the sound themselves. What "Back to my sound" kept is
   * older than this change, so it would lose it: it goes. */
  function shape(change: Partial<PresetInput>, isShape = true) {
    touched.current = true;
    moodRun.current = false;
    setSound((before) => ({ ...before, ...change }));
    if (isShape) setShaped(true);
    setUndo(null);
    if (notice?.canUndo) setToastShown(false);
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

  /** The tour is over, or skipped. Its card goes: if the focus was on it, it moves
   * to the button that starts the tour again, without scrolling a phone up to it. */
  function stopTour() {
    if (document.activeElement?.closest(".tour-card")) {
      tourButton.current?.focus({ preventScroll: true });
    }
    tour.stop();
  }

  function suggested(suggestion: Suggestion) {
    tour.did("mood"); // a feeling in words is a mood too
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

  /** A write that fails shows the list as the backend holds it now, then says
   * why: the sign-in may have ended (the guest's view), the preset may be gone
   * (deleted in another tab), or the write may have happened without a reply. */
  async function write<T>(action: () => Promise<T>): Promise<T> {
    try {
      return await action();
    } catch (problem) {
      if (isSignedOut(problem)) await signedOutElsewhere();
      // The sentence shows at once; the list follows when it arrives.
      else void loadPresets().then(showList);
      throw problem;
    }
  }

  /** Run a message's Undo. It hides the message, so it runs once. */
  async function runAction(action: NoticeAction) {
    setToastShown(false);
    try {
      await action.run();
    } catch (problem) {
      say(problemText(problem));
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
    const before = loaded; // the preset as it was stored
    const stored = await write(() => updatePreset(loadedId, sound));
    setSound(soundOf(stored));
    setShaped(false);
    stamp(stored.id);
    showList(await loadPresets());
    // Undo puts the preset back as it was. The new sound stays on the table.
    say(
      `Saved changes to ${stored.name}.`,
      false,
      before && {
        label: "Undo",
        run: async () => {
          const back = await write(() =>
            updatePreset(before.id, soundOf(before)),
          );
          await finish(
            `${back.name} is back as it was. The new sound is still on the keyboard.`,
          );
        },
      },
    );
  }

  async function remove(preset: Preset) {
    await write(() => deletePreset(preset.id));
    const wasLoaded = loadedId === preset.id;
    if (wasLoaded) setLoadedId(null); // the sound stays on the table
    showList(await loadPresets());
    // Undo saves it again, as a new preset at the end of the list.
    say(`Deleted ${preset.name}.`, false, {
      label: "Undo",
      run: async () => {
        const again = await write(() => createPreset(soundOf(preset)));
        // Back on the table as before, if nothing else was loaded since.
        if (wasLoaded) setLoadedId((id) => id ?? again.id);
        stamp(again.id);
        await finish(`${again.name} is back.`);
      },
    });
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

  // Leaving the page would lose a signed-in player's sound that isn't saved as it
  // is: the browser asks first. A guest can't save, so there is nothing to keep.
  const unsaved =
    !!account &&
    (edited || (loadedId === null && !sameSound(sound, FIRST_SOUND)));
  useEffect(() => {
    if (!unsaved) return;
    const ask = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", ask);
    return () => window.removeEventListener("beforeunload", ask);
  }, [unsaved]);

  // The keys can be played: lighting Play before that would point at nothing.
  const playable = chordMap !== null && chordMapError === null;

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
      <Scene mode={mode} />
      <header className="top">
        {/* The name is the way back to the landing page. Leaving with a sound
            that isn't saved asks first, as any way of leaving does. */}
        <h1 className="brand">
          <a href="/">
            <Logo />
            Psanter
          </a>
        </h1>
        <button
          ref={tourButton}
          type="button"
          className="tour-button"
          title="Show me around"
          onClick={tour.start}
        >
          {/* A pen's arrow with a loop in it, as the tour draws them. */}
          <svg viewBox="0 0 20 16" aria-hidden="true">
            <path d="M1.5 13c4.5 0 8.5-1.6 8.5-5.5 0-2.8-4-2.8-3.7.2.3 2.8 5.2 2.4 11.2-3.7M13.5 3.5l4.2.3-.4 4.2" />
          </svg>
          Tour
        </button>
        <div className="top-right">
          <AccountMenu
            account={account}
            onChange={accountChanged}
            openRequest={accountRequest}
          />
          <ExpressiveSwitch
            on={expressive}
            onChange={(on) => {
              setExpressive(on);
              chooseExpressive(on);
            }}
            hold={tour.step !== null}
          />
          <ThemeSwitch locked={expressive} />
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
            onChosen={() => tour.did("mood")}
            onSuggestion={suggested}
            onNotice={(text) => say(text)}
            onSignIn={() => {
              signInFrom.current = "ask";
              setAccountRequest((n) => n + 1);
            }}
            onSignedOut={signedOutElsewhere}
            askRequest={askRequest}
            onBack={undo ? backToMySound : undefined}
          />
          {/* Not before the keys can play, nor over a problem with the chords. */}
          <Tour
            step={playable ? tour.step : null}
            done={tour.done}
            played={played}
            take={take}
            onNext={tour.next}
            onStop={stopTour}
          />
          <ShapePanel
            sound={sound}
            onNumber={(name: NumberName, value: number) =>
              shape({ [name]: value })
            }
            onKey={(next: Key) => shape({ key: next }, false)}
            onPedal={(on: boolean) => shape({ sustain_pedal: on })}
            onReset={resetToMood}
            touring={tour.step !== null}
            lit={nextStep === "shape"}
          />
        </div>

        <section
          aria-labelledby="play-heading"
          className={
            nextStep === "play" && playable
              ? "plate wide play-plate lit"
              : "plate wide play-plate"
          }
        >
          <div className="in">
            <div className="sec-head">
              <h2 id="play-heading" className="tag">
                <span>Play</span>
              </h2>
              <span className="rule" aria-hidden="true" />
            </div>
            {!listLoaded && loadError && (
              <RetryAlert message={loadError} onRetry={reloadList} />
            )}
            {!listLoaded && !loadError && <p>Loading the chords…</p>}
            {listLoaded && chordMap === null && chordMapError && (
              <RetryAlert message={chordMapError} onRetry={askChordMap} />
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
                onRetry={askChordMap}
                onPlay={(good) => {
                  setPlayed(true);
                  tour.did("chord");
                  if (good) tour.did("next chord");
                }}
                onChoice={(change) => shape(change, false)}
                onTake={setTake}
                onTakeSaved={() => tour.did("save")}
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
          onReload={reloadList}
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
          {notice.action && (
            <button
              type="button"
              className="t-undo"
              onClick={() => notice.action && runAction(notice.action)}
            >
              {notice.action.label}
            </button>
          )}
        </div>
      )}
    </div>
  );
}

export default App;
