import type { CSSProperties } from "react";
import { MOODS } from "./moods.ts";
import type { TakeStage } from "./tour.ts";

// The tour's small moving pictures: what the player's hand does at each step, and
// what it brings. Each plays a few times, for under five seconds in all, then rests
// on its last frame; with less motion it is that frame from the start (tour.css).

type Props = {
  step: number;
  take: TakeStage;
  touch: boolean;
  /** The step was just done: a check is stamped over the picture. */
  done: boolean;
};

/** When a part of a picture moves: after this many ms. */
const after = (ms: number) => ({ "--after": `${ms}ms` }) as CSSProperties;

// The small piano: 8 white keys, 28 wide, from x = 8; a black key after these.
const WHITES = [0, 1, 2, 3, 4, 5, 6, 7];
const BLACKS = [0, 1, 3, 4, 5];
const whiteX = (key: number) => 8 + key * 28;

/** A small piano. Each group of keys in `lit` lights up together, one group after
 * the other; `numbers` writes 1, 2 and 3 on three of its keys. */
function Piano({ lit, numbers }: { lit: number[][]; numbers?: number[] }) {
  return (
    <g>
      <rect className="art-ink" x={4} y={8} width={232} height={90} />
      {WHITES.map((key) => (
        <rect
          key={key}
          className="art-white"
          x={whiteX(key)}
          y={12}
          width={26}
          height={80}
        />
      ))}
      {lit.map((keys, group) =>
        keys.map((key) => (
          <rect
            key={`${group} ${key}`}
            className={group === 0 ? "art-lit first" : "art-lit"}
            style={after(500 + group * 600)}
            x={whiteX(key)}
            y={12}
            width={26}
            height={80}
          />
        )),
      )}
      {BLACKS.map((key) => (
        <rect
          key={key}
          className="art-ink"
          x={whiteX(key) + 19}
          y={12}
          width={16}
          height={46}
        />
      ))}
      {numbers?.map((key, i) => (
        <g key={key}>
          <rect
            className="art-ink"
            x={whiteX(key) + 5}
            y={68}
            width={16}
            height={16}
          />
          <text className="art-number" x={whiteX(key) + 13} y={80.5}>
            {i + 1}
          </text>
        </g>
      ))}
    </g>
  );
}

/** A computer key that goes down, then up. */
function Cap({ x, letter, ms }: { x: number; letter: string; ms: number }) {
  return (
    <g className="art-cap" style={after(ms)}>
      <rect className="art-ink" x={x} y={114} width={42} height={44} />
      <rect className="art-paper" x={x + 2} y={116} width={38} height={35} />
      <text className="art-letter" x={x + 21} y={142}>
        {letter}
      </text>
    </g>
  );
}

/** The mood menu, with the pointer going down it to one of the moods. */
function MoodMenu() {
  const some = MOODS.filter((mood) =>
    ["dreamy", "bright", "jazzy", "dark"].includes(mood.id),
  );
  return (
    <g>
      <rect className="art-sheet" x={22} y={8} width={170} height={152} />
      <rect
        className="art-chosen"
        x={28}
        y={15 + 2 * 35}
        width={158}
        height={33}
      />
      {some.map((mood, i) => (
        <g
          key={mood.id}
          className="art-mood"
          style={
            {
              "--tl": mood.ink.light,
              "--td": mood.ink.dark,
              fontFamily: mood.lettering.family,
              fontStyle: mood.lettering.style,
              fontWeight: mood.lettering.weight,
              textTransform: mood.lettering.letterCase,
            } as CSSProperties
          }
        >
          <path
            d={`M44 ${26 + i * 35}l5.500 5.500l-5.500 5.500l-5.500 -5.500z`}
          />
          <text x={62} y={38 + i * 35}>
            {mood.label}
          </text>
        </g>
      ))}
      <path
        className="art-pointer"
        d="M170 102l0 26 6.500 -6 4.500 10 5 -2.200 -4.500 -9.800 9 -0.600z"
      />
    </g>
  );
}

// The notes of four chords, as a music program draws a MIDI file: where each one
// starts (a place from left to right) and how high it is.
const ROLL = [
  [0, 1, 3, 5],
  [1, 2, 4, 6],
  [2, 0, 3, 4],
  [3, 1, 3, 5],
];

/** The notes being recorded; once the take is in, the same notes as a MIDI file. */
function Roll({ file }: { file: boolean }) {
  return (
    <g>
      <path
        className="art-sheet"
        d={file ? "M22 8H192L218 34V160H22Z M192 8V34H218" : "M6 8H234V160H6Z"}
      />
      {[0, 1, 2, 3, 4, 5, 6].map((line) => (
        <path
          key={line}
          className="art-line"
          d={`M${file ? 34 : 18} ${46 + line * 14}H${file ? 206 : 222}`}
        />
      ))}
      <g className={file ? undefined : "art-roll"}>
        {ROLL.flatMap(([place, ...heights]) =>
          heights.map((height) => (
            <rect
              key={`${place} ${height}`}
              className="art-note"
              x={(file ? 36 : 20) + place * (file ? 43 : 51)}
              y={132 - height * 14 - 5}
              width={file ? 37 : 45}
              height={10}
            />
          )),
        )}
      </g>
      {file ? (
        <text className="art-file" x={34} y={31}>
          my-track.mid
        </text>
      ) : (
        <>
          <circle className="art-red" cx={24} cy={25} r={6} />
          <path className="art-head" d="M222 38V144" />
        </>
      )}
    </g>
  );
}

/** The picture for a step. It only shows what the words beside it say, so screen
 * readers skip it. */
function TourArt({ step, take, touch, done }: Props) {
  return (
    <svg className="tour-art" viewBox="0 0 240 168" aria-hidden="true">
      {step === 0 && <MoodMenu />}
      {step === 1 && (
        <>
          <Piano lit={[[1, 3, 5, 7]]} />
          {touch ? (
            <circle className="art-tap" cx={whiteX(1) + 13} cy={76} r={13} />
          ) : (
            <Cap x={28} letter="A" ms={400} />
          )}
        </>
      )}
      {step === 2 && (
        <>
          <Piano
            lit={[
              [0, 2, 4],
              [2, 4, 6],
              [3, 5, 7],
            ]}
            numbers={[0, 4, 7]}
          />
          {!touch &&
            ["1", "2", "3"].map((letter, i) => (
              <Cap
                key={letter}
                x={43 + i * 56}
                letter={letter}
                ms={400 + i * 600}
              />
            ))}
        </>
      )}
      {step === 3 && <Roll file={take === "ready"} />}
      {done && (
        <g className="art-check">
          <rect x={84} y={46} width={72} height={72} />
          <path d="M101 83l13 14 26 -30" pathLength={1} />
        </g>
      )}
    </svg>
  );
}

export default TourArt;
