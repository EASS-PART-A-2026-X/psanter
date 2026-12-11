import { useEffect, useRef, useState } from "react";
import type { CSSProperties } from "react";
import { getAccount, getChordMap } from "../api.ts";
import type { Account, ChordMap, Key, Mode } from "../api.ts";
import Logo from "../Logo.tsx";
import MoodTitle from "../MoodTitle.tsx";
import { inkThePage, MOODS, moodOf } from "../moods.ts";
import RetryAlert from "../RetryAlert.tsx";
import ThemeSwitch from "../ThemeSwitch.tsx";
import AccountDialog from "./AccountDialog.tsx";
import { ARRIVE_MS, SHOWN_MS } from "../arrows.ts";
import type { Try } from "../arrows.ts";
import ArrowsToStart from "./ArrowsToStart.tsx";
import Examples from "./Examples.tsx";
import PauseButton from "./PauseButton.tsx";
import ShowKeys from "./ShowKeys.tsx";

// Every mood plays in D here, the key of the first demo preset, The classic.
const KEY: Key = "D";
const APP = "/play/";
const MOST_TRIES = 3; // sets of arrows on the page at once
const CALLED_MS = 700; // how long Start playing answers the arrows

/** The small drawn arrow in Start playing, which shoots through on hover. */
function GoArrow() {
  return (
    <span className="l-go" aria-hidden="true">
      <svg viewBox="0 0 20 12" width="20" height="12">
        <path d="M1 6h17M12.5 1 18 6l-5.5 5" />
      </svg>
    </span>
  );
}

/** The landing page: the offer, a keyboard that plays the chosen mood's chords
 * by itself, then what else Psanter does and how it's built. It asks the backend
 * for the chord map, and whether someone is signed in. */
function Landing() {
  const [mode, setMode] = useState<Mode>("dreamy");
  const [chordMap, setChordMap] = useState<ChordMap | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  // Who is signed in: null for a guest, undefined while the page is asking.
  const [account, setAccount] = useState<Account | null | undefined>();
  const [dialog, setDialog] = useState<"sign-in" | "create" | null>(null);
  const [paused, setPaused] = useState(false);
  // The keyboard plays only while it can be seen: on screen, in a shown tab.
  const [inView, setInView] = useState(true);
  const [tabShown, setTabShown] = useState(!document.hidden);
  const stage = useRef<HTMLDivElement>(null);
  const page = useRef<HTMLDivElement>(null);
  const startLink = useRef<HTMLAnchorElement>(null);
  // Each try at the keyboard's keys, with its arrows to Start playing, which
  // answers when they arrive ("called"); and the same, said for screen readers.
  const [tries, setTries] = useState<Try[]>([]);
  const [called, setCalled] = useState(false);
  const [said, setSaid] = useState("");
  const timers = useRef<number[]>([]);
  const tried = useRef(0);
  // Counts the requests for a chord map: only the newest one's reply is used.
  const asked = useRef(0);
  const mood = moodOf(mode);
  const { start } = mood;

  async function askChords() {
    const ask = ++asked.current;
    try {
      const map = await getChordMap(mode, KEY, start.density, start.spread);
      if (ask !== asked.current) return;
      setChordMap(map);
      setProblem(null);
    } catch (error) {
      if (ask !== asked.current) return;
      setProblem(
        error instanceof Error
          ? error.message
          : "Something went wrong on this page. Try again.",
      );
    }
  }

  // A signed-in visitor goes to their presets instead of signing in again.
  useEffect(() => {
    getAccount().then(setAccount, () => setAccount(null));
  }, []);

  useEffect(() => {
    const element = stage.current;
    if (!element) return;
    const watch = new IntersectionObserver(([entry]) =>
      setInView(entry.isIntersecting),
    );
    watch.observe(element);
    const tab = () => setTabShown(!document.hidden);
    document.addEventListener("visibilitychange", tab);
    return () => {
      watch.disconnect();
      document.removeEventListener("visibilitychange", tab);
    };
  }, []);

  // A new mood: its ink on the page, and its chords from the backend. The old
  // chords stay on the keys until the new ones arrive.
  useEffect(() => {
    inkThePage(mode);
    void askChords();
    // askChords reads only the mood and refs.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mode]);

  useEffect(() => {
    const pending = timers.current;
    return () => pending.forEach((timer) => clearTimeout(timer));
  }, []);

  /** A try at the keys, at `at` in the window's px: arrows from there to Start
   * playing at the top, which answers when they arrive. */
  function pointToStart(at: { x: number; y: number }) {
    const link = startLink.current?.getBoundingClientRect();
    const sheet = page.current?.getBoundingClientRect();
    if (!link || !sheet) return;
    const id = ++tried.current;
    // In the page's own px, so the arrows stay put if the page scrolls.
    const from = { x: at.x - sheet.left, y: at.y - sheet.top };
    const to = {
      x: link.left - sheet.left,
      y: link.top - sheet.top,
      width: link.width,
      height: link.height,
    };
    setTries((now) => [...now, { id, from, to }].slice(-MOST_TRIES));
    setSaid("To play the keys yourself, use Start playing.");
    const later = (ms: number, then: () => void) =>
      timers.current.push(window.setTimeout(then, ms));
    later(ARRIVE_MS, () => setCalled(true));
    later(ARRIVE_MS + CALLED_MS, () => setCalled(false));
    later(SHOWN_MS, () => {
      setTries((now) => now.filter((each) => each.id !== id));
      if (id === tried.current) setSaid("");
    });
  }

  // The scale's name, such as "D Lydian", once the mood's own chords are here.
  const scale = chordMap?.mode === mode ? chordMap.scale : null;

  return (
    <div className="wrap landing" ref={page}>
      <header className="top">
        <a className="brand" href="/">
          <Logo />
          Psanter
        </a>
        <div className="top-right">
          {account ? (
            <a className="l-btn l-quiet" href={APP}>
              My presets
            </a>
          ) : (
            <button
              type="button"
              className="l-btn l-quiet"
              onClick={() => setDialog("sign-in")}
            >
              Sign in
            </button>
          )}
          <ThemeSwitch />
        </div>
      </header>

      <main className="l-main">
        <section className="l-bill" aria-labelledby="offer">
          <div className="l-mood">
            <MoodTitle mode={mode} />
            <p className="scale">
              <span>{mood.description} · in D</span>
              {scale && <span className="theory">{scale}</span>}
            </p>
            <div className="l-moods" role="group" aria-label="Moods">
              {MOODS.map((each) => (
                <button
                  key={each.id}
                  type="button"
                  className="l-mood-name"
                  aria-pressed={each.id === mode}
                  onClick={() => setMode(each.id)}
                  style={
                    {
                      "--m-lt": each.ink.light,
                      "--m-dk": each.ink.dark,
                      "--word-font": each.lettering.family,
                      "--word-style": each.lettering.style,
                      "--word-wght": each.lettering.weight,
                      "--word-case": each.lettering.letterCase,
                    } as CSSProperties
                  }
                >
                  {each.label}
                </button>
              ))}
            </div>
          </div>

          <div className="l-offer">
            <h1 id="offer">
              Play a feeling. <em>One key,</em> a whole chord.
            </h1>
            <div className="rule" />
            <p>
              Pick a mood and press any key: Psanter plays a chord that fits the
              mood, and marks the good chords to play next on the keys. You
              don't need music theory or chord charts.
            </p>
            <div className="l-actions">
              <a
                ref={startLink}
                className={`l-btn l-primary${called ? " l-called" : ""}`}
                href={APP}
              >
                Start playing
                <GoArrow />
              </a>
              {!account && (
                <button
                  type="button"
                  className="l-btn"
                  onClick={() => setDialog("create")}
                >
                  Create an account
                </button>
              )}
            </div>
            <p className="l-small">
              It's free, and you can play without an account.
            </p>
          </div>

          <div className="l-play" ref={stage}>
            <h2 className="tag">
              <span>Now playing</span>
            </h2>
            <PauseButton
              paused={paused}
              what="the keyboard"
              onClick={() => setPaused(!paused)}
            />
            {problem ? (
              <RetryAlert message={problem} onRetry={askChords} />
            ) : chordMap ? (
              <ShowKeys
                chordMap={chordMap}
                // It waits while out of sight, and while the account window
                // is open over it.
                playing={!paused && inView && tabShown && !dialog}
                onTry={pointToStart}
                listening={!dialog}
              />
            ) : (
              <p className="l-waiting" role="status">
                Getting the chords…
              </p>
            )}
          </div>
        </section>

        <section className="l-sec l-ai" aria-labelledby="ai-heading">
          <div className="rule" />
          <div className="l-two">
            <div className="l-copy">
              <h2 id="ai-heading" className="l-say">
                Can't name the mood? <em>Describe it.</em>
              </h2>
              <p>
                Once you're signed in, open Ask AI and describe in your own
                words how the music should feel. Psanter's AI service suggests a
                whole sound for it: a mood, a key, a name and the eight numbers
                of its shape. You hear it on the keys before you decide to keep
                it.
              </p>
            </div>
            <Examples />
          </div>
        </section>

        <section className="l-sec" aria-labelledby="keep-heading">
          <div className="sec-head">
            <h2 id="keep-heading" className="tag">
              <span>Keep what you play</span>
            </h2>
            <div className="rule" />
          </div>
          <dl className="l-programme">
            <div>
              <dt>Presets</dt>
              <dd>
                Save a sound as a preset in your own account, with its mood, key
                and shape, and what plays it. Tomorrow it's still in your list
                and plays the same chords. There are four demo presets to start
                with: The classic, Soft rain, Late study session and Storm
                warning.
              </dd>
            </div>
            <div>
              <dt>Takes</dt>
              <dd>
                Record what you play, then save it as an audio file (WAV) or a
                MIDI file. The recording stays in your browser, and guests can
                record too.
              </dd>
            </div>
            <div>
              <dt>Sounds</dt>
              <dd>
                Play a classical piano, a harp or strings, all recorded from
                real instruments, or a synth made in the browser. You can layer
                a second sound under the first.
              </dd>
            </div>
            <div>
              <dt>A MIDI piano</dt>
              <dd>
                Plug one in and play the chords from its keys, in Chrome or
                Edge.
              </dd>
            </div>
          </dl>
        </section>

        <section className="l-sec" aria-labelledby="built-heading">
          <div className="sec-head">
            <h2 id="built-heading" className="tag">
              <span>How it's built</span>
            </h2>
            <div className="rule" />
          </div>
          <ol className="l-services" aria-label="The three services">
            <li>
              <span className="l-svc">Frontend</span>
              <span>This page and the app: React, served by nginx.</span>
            </li>
            <li>
              <span className="l-svc">Backend</span>
              <span>
                FastAPI. It keeps the accounts and presets, works out the
                chords, and is the only service that touches the database.
              </span>
            </li>
            <li>
              <span className="l-svc">AI service</span>
              <span>
                Pydantic AI on Gemini's free tier. It answers with a structured
                preset that Pydantic checks.
              </span>
            </li>
          </ol>
          <ul className="l-facts">
            <li>
              One command starts all three on any computer with Docker:{" "}
              <code>docker compose up --build</code>
            </li>
            <li>
              On 7 Dec 2026, Gemini passed all 30 of the evaluation's checks on
              Ask AI's answers.
            </li>
            <li>
              On every pull request, CI runs the tests of all three services,
              and the page's tests run in a real browser.
            </li>
            <li>
              The site runs over HTTPS on a free server. Psanter is a course
              project for EASS Part A (HIT, 2026–27), and its code is on GitHub,
              private to the course.
            </li>
          </ul>
        </section>

        <section className="l-close" aria-labelledby="close-heading">
          <h2 id="close-heading">Press a key.</h2>
          <div className="l-actions">
            <a className="l-btn l-primary" href={APP}>
              Start playing
              <GoArrow />
            </a>
            {!account && (
              <button
                type="button"
                className="l-btn"
                onClick={() => setDialog("create")}
              >
                Create an account
              </button>
            )}
          </div>
        </section>
      </main>

      <footer className="l-foot">
        <p>
          The piano is the Salamander Grand Piano by Alexander Holm (CC BY 3.0).
          The harp and the strings are from VSCO 2: Community Edition by
          Versilian Studios (CC0).
        </p>
      </footer>

      <ArrowsToStart tries={tries} />
      <p className="sr-only" role="status">
        {said}
      </p>

      <AccountDialog
        as={dialog}
        onClose={() => setDialog(null)}
        onDone={() => window.location.assign(APP)}
      />
    </div>
  );
}

export default Landing;
