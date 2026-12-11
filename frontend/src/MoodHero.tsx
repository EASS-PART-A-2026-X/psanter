import {
  useEffect,
  useRef,
  useState,
  type CSSProperties,
  type KeyboardEvent,
  type SubmitEvent,
} from "react";
import { ApiError, isSignedOut, suggestPreset } from "./api.ts";
import type { Account, Mode, PresetInput, Suggestion } from "./api.ts";
import MoodTitle from "./MoodTitle.tsx";
import { MOODS, moodOf, prettyKey, type Mood } from "./moods.ts";

type Props = {
  sound: PresetInput;
  account: Account | null | undefined;
  /** The scale's name from the chord map ("D Lydian"), shown small, or null. */
  scale: string | null;
  /** Where the sound came from: a preset's name (maybe edited), or "not saved". */
  origin: { label: string; edited: boolean };
  onMood: (mode: Mode) => void;
  /** The menu closed, and the player picked a mood in it. The arrow keys pick one
   * after another with the menu open, so this is when they have chosen. */
  onChosen: () => void;
  onSuggestion: (preset: Suggestion) => void;
  /** Say something in the page's message line. */
  onNotice: (message: string) => void;
  /** A guest's "Sign in" in the menu: open the account menu, then come back. */
  onSignIn: () => void;
  /** The sign-in ended while asking: the page shows the guest's view again. */
  onSignedOut: () => void;
  /** Goes up by one when the menu should open at Ask AI (after signing in). */
  askRequest: number;
  /** Bring back the sound from before a load, a mood or a suggestion replaced
   * it; undefined when there is nothing to bring back. */
  onBack?: () => void;
};

const EXAMPLES = [
  "rainy night, a bit sad",
  "happy morning, dancing in the kitchen",
  "lonely winter walk, soft and close",
  "ancient desert temple at night",
  "epic movie ending",
  "cozy study session, warm and dusty",
];

const MOVES: Record<string, number> = {
  ArrowDown: 1,
  ArrowRight: 1,
  ArrowUp: -1,
  ArrowLeft: -1,
};

/** The name of a mood in its own lettering, for the menu and its button. */
const lettered = (mood: Mood): CSSProperties => ({
  fontFamily: mood.lettering.family,
  fontStyle: mood.lettering.style,
  fontWeight: mood.lettering.weight,
  textTransform: mood.lettering.letterCase,
});

/** The Mood hero: the mood menu (with Ask AI as its last row), the mood's name
 * lettered large, and a plain line saying what the mood is and where the sound
 * came from. */
function MoodHero({
  sound,
  account,
  scale,
  origin,
  onMood,
  onChosen,
  onSuggestion,
  onNotice,
  onSignIn,
  onSignedOut,
  askRequest,
  onBack,
}: Props) {
  const mood = moodOf(sound.mode);
  const [open, setOpen] = useState(false);
  // Where the focus goes once the menu is drawn open; n makes each request new.
  const [focusAt, setFocusAt] = useState<{
    to: "mood" | "ask";
    n: number;
  } | null>(null);
  const [seenAskRequest, setSeenAskRequest] = useState(askRequest);
  const [text, setText] = useState("");
  const [asking, setAsking] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const [aiError, setAiError] = useState<string | null>(null);
  const runs = useRef(0); // which request is the current one; "Stop waiting" moves it on
  // Read at once, unlike state: three clicks in the same instant send one request.
  const waiting = useRef(false);
  const picked = useRef(false); // a mood was picked since the menu opened
  const example = useRef(0);
  const menu = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const input = useRef<HTMLInputElement>(null);
  const guestSignIn = useRef<HTMLButtonElement>(null);
  const items = useRef<(HTMLButtonElement | null)[]>([]);

  // Signed in from the menu's prompt: back to Ask AI, ready to type. (Adjusted
  // while drawing, as React suggests for a prop that changes.)
  if (askRequest !== seenAskRequest) {
    setSeenAskRequest(askRequest);
    setOpen(true);
    setFocusAt({ to: "ask", n: askRequest });
  }

  function openAt(to: "mood" | "ask") {
    setOpen(true);
    setFocusAt((before) => ({ to, n: (before?.n ?? 0) + 1 }));
  }

  // Once the menu is drawn open, put the focus where the player meant to go.
  const moodIndex = MOODS.findIndex((m) => m.id === sound.mode);
  useEffect(() => {
    if (focusAt === null) return;
    if (focusAt.to === "ask") (input.current ?? guestSignIn.current)?.focus();
    else items.current[moodIndex]?.focus();
    // Only when a new request comes in, not when the mood changes meanwhile.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [focusAt]);

  // While the AI is asked, count the seconds, so the wait is never a mystery.
  useEffect(() => {
    if (!asking) return;
    const start = performance.now();
    const tick = setInterval(
      () => setSeconds(Math.floor((performance.now() - start) / 1000)),
      1000,
    );
    return () => clearInterval(tick);
  }, [asking]);

  // A press anywhere outside the menu closes it, unless the AI is being asked.
  useEffect(() => {
    if (!open) return;
    function onPointerDown(event: PointerEvent) {
      if (!menu.current?.contains(event.target as Node) && !asking)
        setOpen(false);
    }
    document.addEventListener("pointerdown", onPointerDown);
    return () => document.removeEventListener("pointerdown", onPointerDown);
  }, [open, asking]);

  // Every way the menu closes ends up here: a click on a mood, Escape, a press
  // outside, Tab past its end.
  useEffect(() => {
    if (open || !picked.current) return;
    picked.current = false;
    onChosen();
    // Only when the menu opens or closes, not for each new function from the page.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  function close(refocus: boolean) {
    setOpen(false);
    if (refocus) trigger.current?.focus();
  }

  function pick(next: Mode, andClose: boolean) {
    picked.current = true;
    onMood(next);
    if (andClose) close(true);
  }

  function onListKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (!(event.key in MOVES)) return;
    event.preventDefault();
    event.stopPropagation();
    const at = MOODS.findIndex((m) => m.id === sound.mode);
    const next = (at + MOVES[event.key] + MOODS.length) % MOODS.length;
    pick(MOODS[next].id, false);
    items.current[next]?.focus();
  }

  async function ask(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault(); // stay on the page: the browser would reload it
    if (waiting.current) return;
    const description = text.trim();
    // The backend would answer only spaces with a 422.
    if (!description) {
      setAiError(
        'Describe a feeling first, for example "rainy night, a bit sad".',
      );
      input.current?.focus();
      return;
    }
    const run = ++runs.current;
    waiting.current = true;
    setAiError(null);
    setSeconds(0);
    setAsking(true);
    try {
      const preset = await suggestPreset(description);
      if (run !== runs.current) return; // the player stopped waiting
      onSuggestion(preset);
      close(true); // show the new mood's name, not the menu over it
    } catch (problem) {
      if (run !== runs.current) return;
      if (!(problem instanceof ApiError)) console.error(problem);
      if (isSignedOut(problem)) onSignedOut();
      setAiError(
        problem instanceof ApiError
          ? problem.message
          : "Something went wrong on this page. Try again.",
      );
    } finally {
      if (run === runs.current) {
        waiting.current = false;
        setAsking(false);
      }
    }
  }

  // Stop waiting does not stop the AI: the server may still finish. The page
  // ignores the late answer, and nothing is saved either way.
  function stopWaiting() {
    runs.current += 1;
    waiting.current = false;
    setAsking(false);
    onNotice(
      "Stopped waiting. The AI may still finish on the server, but your sound stays as it was.",
    );
    input.current?.focus();
  }

  const keyName = prettyKey(sound.key);
  return (
    <section aria-labelledby="mood-heading" className="hero">
      <div className="hero-bar">
        <h2 id="mood-heading" className="tag">
          <span>Mood</span>
        </h2>
        <span className="rule" aria-hidden="true" />
        <button
          type="button"
          className="ask-link"
          aria-controls="mood-panel"
          onClick={() => openAt("ask")}
        >
          <svg viewBox="0 0 16 16" aria-hidden="true">
            <path
              d="M8 1.5l1.6 4.9 4.9 1.6-4.9 1.6L8 14.5l-1.6-4.9L1.5 8l4.9-1.6z"
              fill="currentColor"
            />
          </svg>
          or describe a feeling
        </button>
        <div
          className={open ? "mm open" : "mm"}
          ref={menu}
          onKeyDown={(event) => {
            if (event.key === "Escape" && open) {
              event.stopPropagation();
              close(true);
            }
          }}
          onBlur={(event) => {
            // The focus left the menu (Tab past its end): close it, unless asking.
            if (
              open &&
              !asking &&
              !menu.current?.contains(event.relatedTarget)
            ) {
              setOpen(false);
            }
          }}
        >
          <button
            ref={trigger}
            type="button"
            className="mm-trigger"
            data-tour="mood"
            aria-expanded={open}
            aria-controls="mood-panel"
            aria-label={`Mood: ${mood.label}`}
            onClick={() => {
              if (open) close(false);
              else openAt("mood");
            }}
          >
            <i className="mm-dia" aria-hidden="true" />
            <span className="mm-name" style={lettered(mood)}>
              {mood.label}
            </span>
            <i className="chev" aria-hidden="true" />
          </button>

          {open && (
            <div className="mm-panel" id="mood-panel" data-tour="mood-menu">
              <div
                className="mm-list"
                role="radiogroup"
                aria-labelledby="mood-heading"
                onKeyDown={onListKeyDown}
              >
                {MOODS.map((option, i) => (
                  <button
                    key={option.id}
                    ref={(element) => {
                      items.current[i] = element;
                    }}
                    type="button"
                    role="radio"
                    className="mm-item"
                    aria-checked={option.id === sound.mode}
                    tabIndex={option.id === sound.mode ? 0 : -1}
                    title={option.description}
                    style={
                      {
                        "--tl": option.ink.light,
                        "--td": option.ink.dark,
                      } as CSSProperties
                    }
                    onClick={() => pick(option.id, true)}
                  >
                    <i className="t-dia" aria-hidden="true" />
                    <span className="nm" style={lettered(option)}>
                      {option.label}
                    </span>
                  </button>
                ))}
              </div>

              {aiError && (
                <p className="err" role="alert">
                  {aiError}
                </p>
              )}
              {account && (
                <form className="ask" onSubmit={ask}>
                  <label htmlFor="ask-ai-description" className="sr-only">
                    Describe a feeling
                  </label>
                  <input
                    id="ask-ai-description"
                    ref={input}
                    value={text}
                    onChange={(event) => setText(event.target.value)}
                    maxLength={300}
                    placeholder="describe a feeling…"
                    autoComplete="off"
                  />
                  <button
                    type="button"
                    className="icon-btn"
                    aria-label="Try an example"
                    title="Try an example"
                    onClick={() => {
                      setText(EXAMPLES[example.current % EXAMPLES.length]);
                      example.current += 1;
                      input.current?.focus();
                    }}
                  >
                    <svg viewBox="0 0 18 18" aria-hidden="true">
                      <rect
                        x="2"
                        y="2"
                        width="14"
                        height="14"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth="1.6"
                      />
                      <circle cx="6" cy="6" r="1.3" fill="currentColor" />
                      <circle cx="12" cy="12" r="1.3" fill="currentColor" />
                      <circle cx="12" cy="6" r="1.3" fill="currentColor" />
                      <circle cx="6" cy="12" r="1.3" fill="currentColor" />
                      <circle cx="9" cy="9" r="1.3" fill="currentColor" />
                    </svg>
                  </button>
                  {/* aria-disabled, not disabled: a disabled button would drop the
                      keyboard focus to the page while the AI is asked. */}
                  <button type="submit" aria-disabled={asking}>
                    {asking && <span className="spinner" aria-hidden="true" />}
                    {asking ? "Asking…" : "Ask AI"}
                  </button>
                </form>
              )}
              {account === null && (
                <div className="ask-guest">
                  <span>
                    Sign in to ask the AI for a preset that fits a feeling.
                  </span>
                  <button
                    ref={guestSignIn}
                    type="button"
                    className="secondary"
                    onClick={() => {
                      close(false);
                      onSignIn();
                    }}
                  >
                    Sign in
                  </button>
                </div>
              )}
              {asking && (
                <div className="ai-wait" role="status">
                  <span>
                    Asking the AI… <b>{seconds} s</b>. This can take up to a
                    minute.
                  </span>
                  <button
                    type="button"
                    className="secondary"
                    onClick={stopWaiting}
                  >
                    Stop waiting
                  </button>
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      <MoodTitle mode={sound.mode} />

      <p className="scale">
        <span>
          {mood.description} · in {keyName}
        </span>
        {scale && (
          <span className="theory">{scale.replace(sound.key, keyName)}</span>
        )}
        <span className="preset-tag">
          {origin.label}
          {origin.edited && (
            <i className="edited" title="Edited">
              <span className="sr-only">, edited</span>
            </i>
          )}
        </span>
        {/* Stays as long as it can undo, unlike the message that offers it too. */}
        {onBack && (
          <button type="button" className="ask-link back-link" onClick={onBack}>
            Back to my sound
          </button>
        )}
      </p>
      {/* An AI failure stays in sight after the menu closes. */}
      {!open && aiError && (
        <p className="hero-msg" role="alert">
          {aiError}
        </p>
      )}
    </section>
  );
}

export default MoodHero;
