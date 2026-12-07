import { useEffect, useId, useState } from "react";
import type { CSSProperties } from "react";
import type { Key, Mode } from "../api.ts";
import { moodOf } from "../moods.ts";
import { useMedia } from "../pianoKeys.ts";
import PauseButton from "./PauseButton.tsx";

/** What a visitor might write, and the kind of answer Ask AI gives. Written by
 * hand for this page, in the words the app uses for a sound's shape. */
type Example = {
  said: string;
  name: string;
  mood: Mode;
  key: Key;
  shape: string;
};

const EXAMPLES: Example[] = [
  {
    said: "Rain on the window, late at night",
    name: "Window rain",
    mood: "dreamy",
    key: "D",
    shape: "soft, warm, a large hall, long ring",
  },
  {
    said: "The first morning of the summer holidays",
    name: "Summer morning",
    mood: "bright",
    key: "G",
    shape: "loud, bright, a small room, short ring",
  },
  {
    said: "Walking home after good news",
    name: "Good news",
    mood: "hopeful",
    key: "C",
    shape: "full, warm, rolled upward, long ring",
  },
  {
    said: "Studying with a cold cup of coffee",
    name: "Cold coffee",
    mood: "lofi",
    key: "F",
    shape: "soft, warm, thin, a small room",
  },
  {
    said: "A smoky bar just before closing",
    name: "Last call",
    mood: "jazzy",
    key: "Bb",
    shape: "soft, warm, rolled upward, a small room",
  },
  {
    said: "An empty street after the storm",
    name: "After the storm",
    mood: "dark",
    key: "E",
    shape: "soft, a slow swell, a large hall, long ring",
  },
  {
    said: "A locked door in an old house",
    name: "The locked door",
    mood: "mysterious",
    key: "A",
    shape: "soft, warm, a slow swell, a large hall",
  },
  {
    said: "The last minute of a close game",
    name: "Last minute",
    mood: "tense",
    key: "B",
    shape: "loud, bright, a hard hit, short ring",
  },
  {
    said: "A ship leaving the harbour at dawn",
    name: "Leaving harbour",
    mood: "cinematic",
    key: "D",
    shape: "full, wide, a large hall, a slow swell",
  },
];

const STILL = "(prefers-reduced-motion: reduce)";
const TYPE_MS = 28; // per letter of the description
const SHOW_MS = 4500; // how long a finished example stays

/** Any example but the one shown. */
function another(index: number): number {
  const other = Math.floor(Math.random() * (EXAMPLES.length - 1));
  return other >= index ? other + 1 : other;
}

/** The Ask AI example: a description is typed in, then the answer it might get
 * appears, and after a while another example takes its place. It stops while
 * paused, or while the mouse is on it. */
function Examples() {
  const still = useMedia(STILL);
  const [index, setIndex] = useState(0);
  const [typed, setTyped] = useState(0); // letters of the description shown
  const [paused, setPaused] = useState(false);
  const [held, setHeld] = useState(false);
  const example = EXAMPLES[index];
  const done = still || typed >= example.said.length;
  const mood = moodOf(example.mood);
  const caption = useId();

  // The description, a letter at a time.
  useEffect(() => {
    if (done) return;
    const timer = setTimeout(() => setTyped((n) => n + 1), TYPE_MS);
    return () => clearTimeout(timer);
  }, [typed, done]);

  // Then, after a while, another example.
  useEffect(() => {
    if (!done || paused || held) return;
    const timer = setTimeout(() => {
      setIndex(another);
      setTyped(0);
    }, SHOW_MS);
    return () => clearTimeout(timer);
  }, [done, paused, held, index]);

  return (
    <figure
      className="plate l-slip"
      // Its caption sits inside the frame, beside the Pause button, where a
      // <figcaption> can't be (it must be the figure's own first or last child).
      aria-labelledby={caption}
      // Held while the mouse is on it, so it doesn't change while being read.
      // (The keyboard has the Pause button: the only thing in it to focus.)
      onPointerEnter={() => setHeld(true)}
      onPointerLeave={() => setHeld(false)}
    >
      <div className="in">
        <div className="l-slip-head">
          <p className="l-slip-caption" id={caption}>
            An example
          </p>
          <PauseButton
            paused={paused}
            what="the examples"
            onClick={() => setPaused(!paused)}
          />
        </div>
        <p className="l-said">
          <span className="sr-only">“{example.said}”</span>
          <span aria-hidden="true">
            “{example.said.slice(0, done ? undefined : typed)}
            {done ? "”" : <span className="l-caret" />}
          </span>
        </p>
        <div className="rule" />
        <dl className={done ? "l-answer shown" : "l-answer"}>
          <div>
            <dt>Name</dt>
            <dd>{example.name}</dd>
          </div>
          <div>
            <dt>Mood</dt>
            <dd
              className="l-answer-mood"
              style={
                {
                  "--m-lt": mood.ink.light,
                  "--m-dk": mood.ink.dark,
                  "--word-font": mood.lettering.family,
                  "--word-style": mood.lettering.style,
                  "--word-wght": mood.lettering.weight,
                  "--word-case": mood.lettering.letterCase,
                } as CSSProperties
              }
            >
              {mood.label}
            </dd>
          </div>
          <div>
            <dt>Key</dt>
            <dd>{example.key}</dd>
          </div>
          <div>
            <dt>Shape</dt>
            <dd>{example.shape}</dd>
          </div>
        </dl>
      </div>
    </figure>
  );
}

export default Examples;
