import { useEffect, useRef, useState } from "react";
import type { CSSProperties } from "react";
import { getChordMap } from "../api.ts";
import type { ChordMap, Key, Mode } from "../api.ts";
import { LAYER_LEVEL, loadInstrument } from "../instruments.ts";
import Keyboard from "../Keyboard.tsx";
import Logo from "../Logo.tsx";
import MoodTitle from "../MoodTitle.tsx";
import { inkThePage, MOODS, moodOf } from "../moods.ts";
import RetryAlert from "../RetryAlert.tsx";
import type { SoundSettings } from "../sound.ts";
import ThemeSwitch from "../ThemeSwitch.tsx";

// Every mood plays in D here, the key of the first demo preset, Soft rain.
const KEY: Key = "D";
const APP = "/play/";
// The app opens its account menu when its address ends in #account.
const ACCOUNT = "/play/#account";

/** The landing page: the offer, a keyboard that plays the chosen mood's chords,
 * then what else Psanter does and how it's built. Playing here needs nothing but
 * the chord map, which a guest may ask for. */
function Landing() {
  const [mode, setMode] = useState<Mode>("dreamy");
  const [chordMap, setChordMap] = useState<ChordMap | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  // Counts the requests for a chord map: only the newest one's reply is used.
  const asked = useRef(0);
  const mood = moodOf(mode);
  const { start } = mood;

  // The mood's own starting sound, on the Classical piano, as in the app.
  const settings: SoundSettings = {
    velocity: start.velocity,
    tone: start.tone,
    space: start.space,
    strum_ms: start.strum_ms,
    attack_ms: start.attack_ms,
    ring_s: start.ring_s,
    instrument: "piano",
    layer: "none",
    layer_level: LAYER_LEVEL.first,
  };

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

  // The piano's recordings start loading at once, as the app's Sound menu does,
  // so they are ready by the first key; until then the synth plays.
  useEffect(() => {
    void loadInstrument("piano");
  }, []);

  // A new mood: its ink on the page, and its chords from the backend. The old
  // chords stay on the keys until the new ones arrive.
  useEffect(() => {
    inkThePage(mode);
    void askChords();
    // askChords reads only the mood and refs.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mode]);

  // The scale's name, such as "D Lydian", once the mood's own chords are here.
  const scale = chordMap?.mode === mode ? chordMap.scale : null;

  return (
    <div className="wrap landing">
      <header className="top">
        <a className="brand" href="/">
          <Logo />
          Psanter
        </a>
        <div className="top-right">
          <a className="l-btn l-quiet" href={ACCOUNT}>
            Sign in
          </a>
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
              <a className="l-btn l-primary" href={APP}>
                Start playing
              </a>
              <a className="l-btn" href={ACCOUNT}>
                Create an account
              </a>
            </div>
            <p className="l-small">
              It's free, and you can play without an account.
            </p>
          </div>

          <div className="l-play">
            <h2 className="tag">
              <span>Play</span>
            </h2>
            {chordMap ? (
              <Keyboard
                chordMap={chordMap}
                settings={settings}
                sustainPedal={start.sustain_pedal}
                problem={problem}
                onRetry={askChords}
                octaves={2}
              />
            ) : problem ? (
              <RetryAlert message={problem} onRetry={askChords} />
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
            <figure className="plate l-slip">
              <div className="in">
                <figcaption>An example</figcaption>
                <p className="l-said">“Rain on the window, late at night”</p>
                <div className="rule" />
                <dl className="l-answer">
                  <div>
                    <dt>Name</dt>
                    <dd>Window rain</dd>
                  </div>
                  <div>
                    <dt>Mood</dt>
                    <dd>Dreamy</dd>
                  </div>
                  <div>
                    <dt>Key</dt>
                    <dd>D</dd>
                  </div>
                  <div>
                    <dt>Shape</dt>
                    <dd>soft, warm, a large hall, long ring</dd>
                  </div>
                </dl>
              </div>
            </figure>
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
                and plays the same chords. There are three demo presets to start
                with: Soft rain, Late study session and Storm warning.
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
            </a>
            <a className="l-btn" href={ACCOUNT}>
              Create an account
            </a>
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
    </div>
  );
}

export default Landing;
