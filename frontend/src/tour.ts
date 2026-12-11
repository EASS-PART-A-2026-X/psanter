// The guided tour: four things to do on the real page, in the order a player needs
// them. Each step waits until the player has done it (or presses Next), so nobody
// reads about a control: they use it. Tour.tsx draws it. It starts by itself on a
// first visit only, remembered in this browser (localStorage), and the Tour button
// in the header starts it again.

import { useEffect, useState } from "react";

const STORAGE_KEY = "psanter-tour";
const DONE_MS = 1100; // a finished step stays this long, so its chord can be heard

/** What the player does to finish each step, in the tour's order. */
const ACTIONS = ["mood", "chord", "next chord", "save"] as const;
export type TourAction = (typeof ACTIONS)[number];
/** How many steps there are. After the last one comes the closing card. */
export const STEPS = ACTIONS.length;

/** Where the player's recording is: the last step says what to press next. */
export type TakeStage = "none" | "recording" | "ready";

/** One thing to do: the words, the parts of the page that stay bright meanwhile,
 * and the one to press, which gets the frame and the arrow. The parts are named by
 * their data-tour attributes. If they don't all fit on the screen, the first one is
 * scrolled into view. */
export type Stop = {
  title: string;
  text: string;
  bright: string[];
  point: string;
};

const MOOD: Stop = {
  title: "Pick a feeling",
  text: "Open the menu and choose a mood.",
  bright: ["mood", "mood-menu"],
  point: "mood",
};
const PRESS: Stop = {
  title: "Press A",
  text: "One key plays a whole chord.",
  bright: ["keys", "readout"],
  point: "first-key",
};
const TAP: Stop = { ...PRESS, title: "Tap a key" };
const NUMBERS: Stop = {
  title: "Follow the numbers",
  text: "Press 1, 2 or 3. Those chords sound good next.",
  bright: ["keys", "next", "readout"],
  point: "next-1",
};
const TAP_NUMBERS: Stop = {
  ...NUMBERS,
  text: "Tap a numbered key. Those chords sound good next.",
};
// Next may have skipped the first chord, and the numbers come after a chord.
const NO_NUMBERS: Stop = {
  ...NUMBERS,
  text: "Play any key first. The numbers mark the good next chords.",
  point: "first-key",
};
const RECORD: Stop = {
  title: "Record it",
  text: "Press Record, then play some chords.",
  bright: ["recorder"],
  point: "record",
};
const RECORDING: Stop = {
  title: "Now play",
  text: "Try a few chords. Press Stop when you like what you hear.",
  bright: ["keys", "next", "readout", "recorder"],
  point: "record",
};
const KEEP: Stop = {
  title: "Keep it",
  text: "Save MIDI: the blueprint of your track, ready for any music program.",
  bright: ["recorder"],
  point: "save-midi",
};

/** What to do at a step, or null on the closing card and while the tour is off. */
export function stopAt(
  step: number | null,
  now: { touch: boolean; played: boolean; take: TakeStage },
): Stop | null {
  const action = step === null ? undefined : ACTIONS[step];
  if (action === "mood") return MOOD;
  if (action === "chord") return now.touch ? TAP : PRESS;
  if (action === "next chord") {
    if (!now.played) return NO_NUMBERS;
    return now.touch ? TAP_NUMBERS : NUMBERS;
  }
  if (action === "save") {
    if (now.take === "recording") return RECORDING;
    return now.take === "ready" ? KEEP : RECORD;
  }
  return null;
}

function tourSeen(): boolean {
  try {
    return localStorage.getItem(STORAGE_KEY) === "seen";
  } catch {
    return false; // a private window or blocked site data
  }
}

/** The tour was on the screen: it doesn't start by itself again. */
export function markTourSeen(): void {
  try {
    localStorage.setItem(STORAGE_KEY, "seen");
  } catch {
    // Storage is blocked: the next visit starts the tour again.
  }
}

/** Where the tour is. `step` counts from 0, is STEPS on the closing card, and null
 * while the tour is off; `done` is true for a moment after each finished step. */
export function useTour() {
  const [step, setStep] = useState<number | null>(() =>
    tourSeen() ? null : 0,
  );
  const [done, setDone] = useState(false);

  function next() {
    setDone(false);
    setStep((now) => (now === null ? null : now + 1));
  }

  useEffect(() => {
    if (!done) return;
    const timer = setTimeout(next, DONE_MS);
    return () => clearTimeout(timer);
  }, [done]);

  return {
    step,
    done,
    next,
    /** The player did something: if the step waits for it, the step is done. */
    did(action: TourAction) {
      if (step !== null && ACTIONS[step] === action) setDone(true);
    },
    start() {
      setDone(false);
      setStep(0);
    },
    stop() {
      setDone(false);
      setStep(null);
    },
  };
}
