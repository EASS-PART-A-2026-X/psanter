import {
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
} from "react";
import type { Mode } from "./api.ts";
import { isExpressive } from "./expressive.ts";
import { moodOf } from "./moods.ts";

// How tall each lettering sits in its box, as a share of the box's height.
const SIZE: Record<Mode, number> = {
  dreamy: 0.84,
  bright: 0.62,
  hopeful: 0.66,
  lofi: 0.5,
  jazzy: 0.56,
  dark: 0.6,
  mysterious: 0.6,
  tense: 0.68,
  cinematic: 0.4,
};

/** Where each letter goes: y and s in em, r in degrees, d a delay in ms. */
type Place = { y?: number; r?: number; s?: number; d?: number };
const PLACE: Record<Mode, (i: number, random: () => number) => Place> = {
  dreamy: (i) => ({ y: Math.sin(i * 1.1) * 0.07 }), // a soft wave
  bright: (i) => ({ r: i % 2 ? 3 : -3, y: i % 2 ? -0.02 : 0.02 }), // stickers
  hopeful: (i) => ({ y: -i * 0.045, s: 1 + i * 0.012 }), // climbing
  lofi: (_, random) => ({ y: (random() - 0.5) * 0.05 }), // typed on tape
  jazzy: (i) => ({ r: i % 2 ? 5 : -5, s: i === 0 ? 1.2 : 1 }), // swinging
  dark: (i) => ({ y: i * 0.025 }), // sinking
  mysterious: (i, random) => ({
    y: i % 2 ? 0.05 : -0.05,
    d: Math.round(random() * 900),
  }),
  tense: (_, random) => ({
    r: (random() * 2 - 1) * 6,
    y: (random() * 2 - 1) * 0.05,
    s: 0.9 + random() * 0.16,
  }), // cut-out letters
  cinematic: () => ({}),
};

/** Small seeded random numbers: a mood's lettering always comes out the same. */
function seeded(text: string): () => number {
  let state = 0;
  for (const c of text) state = (state * 31 + c.charCodeAt(0)) >>> 0;
  return () => {
    state = (state + 0x6d2b79f5) >>> 0;
    let t = state;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const reducedMotion = () =>
  window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;

/** One mood's name, lettered in its own face, filling its box. */
function Name({
  mode,
  entering,
  leaving,
}: {
  mode: Mode;
  entering: boolean;
  leaving: boolean;
}) {
  const mood = moodOf(mode);
  const box = useRef<HTMLDivElement>(null);
  const title = useRef<HTMLParagraphElement>(null);

  const letters = useMemo(() => {
    const random = seeded(mode);
    let previous = -1;
    return [...mood.label].map((char, i) => {
      const place = PLACE[mode](i, random);
      // Tense: four kinds of cut-out, never the same kind twice in a row.
      let cut = -1;
      if (mode === "tense") {
        cut = i === 0 ? 0 : Math.floor(random() * 4);
        if (cut === previous) cut = (cut + 1 + Math.floor(random() * 3)) % 4;
        previous = cut;
      }
      return { char, place, cut };
    });
  }, [mode, mood.label]);

  /** Hovering the name with a mouse: the letters near the pointer rise and grow
   * a little, like a wave following it. Not for people who asked for less motion. */
  function flowAt(x: number | null) {
    const letters = title.current?.querySelectorAll<HTMLElement>(".ch") ?? [];
    for (const letter of letters) {
      let near = 0; // 1 right under the pointer, fading to 0 a few letters away
      if (x !== null) {
        const box = letter.getBoundingClientRect();
        const away = (x - (box.left + box.width / 2)) / (box.height || 1);
        near = Math.exp(-away * away * 1.6);
      }
      letter.style.translate = near ? `0 ${(-near * 0.08).toFixed(3)}em` : "";
      letter.style.scale = near ? (1 + near * 0.05).toFixed(3) : "";
    }
  }

  // As large as the box allows: the mood's share of its height, narrowed to fit
  // its width. Again when the box changes size, and when the face has loaded.
  useLayoutEffect(() => {
    function fit() {
      const outer = box.current;
      const inner = title.current;
      if (!outer || !inner) return;
      const width = outer.clientWidth - 8;
      const height = outer.clientHeight;
      if (width <= 0 || height <= 0) return;
      let size = height * SIZE[mode];
      inner.style.fontSize = `${size}px`;
      if (inner.offsetWidth > width) size = (size * width) / inner.offsetWidth;
      inner.style.fontSize = `${Math.floor(size * 0.97)}px`;
    }
    fit();
    const watch = new ResizeObserver(fit);
    if (box.current) watch.observe(box.current);
    const { lettering } = mood;
    document.fonts
      ?.load(`${lettering.style} ${lettering.weight} 100px ${lettering.family}`)
      .then(fit, () => {});
    return () => watch.disconnect();
  }, [mode, mood]);

  return (
    <div
      className={leaving ? "title-box leaving" : "title-box"}
      ref={box}
      onPointerMove={(event) => {
        if (event.pointerType === "mouse" && !reducedMotion())
          flowAt(event.clientX);
      }}
      onPointerLeave={() => flowAt(null)}
    >
      <p
        ref={title}
        className={`title t-${mode}${entering ? " enter" : ""}`}
        aria-hidden="true"
        style={
          {
            "--word-font": mood.lettering.family,
            "--word-style": mood.lettering.style,
            "--word-wght": mood.lettering.weight,
            "--word-case": mood.lettering.letterCase,
          } as CSSProperties
        }
      >
        {letters.map(({ char, place, cut }, i) => (
          <span
            key={`${mode}-${i}`}
            className={cut >= 0 ? `ch r${"ABCD"[cut]}` : "ch"}
            style={
              {
                "--i": i,
                "--y": place.y ? `${place.y.toFixed(3)}em` : undefined,
                "--r": place.r ? `${place.r.toFixed(1)}deg` : undefined,
                "--s": place.s ? place.s.toFixed(3) : undefined,
                "--d": place.d ? `${place.d}ms` : undefined,
              } as CSSProperties
            }
          >
            {char}
          </span>
        ))}
      </p>
    </div>
  );
}

/** The playing mood's name. When the mood changes, the new name makes its entrance
 * (not for people who asked for less motion), and in expressive mode the old one
 * melts away under it. Shown, not read out: the mood menu's button says the mood's
 * name. */
function MoodTitle({ mode }: { mode: Mode }) {
  // The entrance plays when the mood changes, never on the first draw. (Adjusted
  // while drawing, as React suggests for a prop that changes.)
  const [shownMode, setShownMode] = useState(mode);
  const [entering, setEntering] = useState(false);
  const [leaving, setLeaving] = useState<Mode | null>(null);
  if (mode !== shownMode) {
    const moving = !reducedMotion();
    setShownMode(mode);
    setEntering(moving);
    setLeaving(moving && isExpressive() ? shownMode : null);
  }

  // The entrance class comes off once the letters have landed, and the old name
  // once it has melted.
  useEffect(() => {
    if (!entering) return;
    const gone = setTimeout(() => setLeaving(null), 500);
    const done = setTimeout(() => setEntering(false), 2600);
    return () => {
      clearTimeout(gone);
      clearTimeout(done);
    };
  }, [entering, mode]);

  return (
    <div className="hero-art">
      {/* Tense arrives with a slash of its ink across the poster. */}
      {entering && mode === "tense" && (
        <div className="wipe" aria-hidden="true" />
      )}
      {leaving && leaving !== mode && (
        <Name key={leaving} mode={leaving} entering={false} leaving />
      )}
      <Name key={mode} mode={mode} entering={entering} leaving={false} />
    </div>
  );
}

export default MoodTitle;
