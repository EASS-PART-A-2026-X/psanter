import { useEffect, useRef, useState, type RefObject } from "react";
import { arrowOf, type Box, type Spot } from "./arrows.ts";
import { useMedia } from "./pianoKeys.ts";
import TourArt from "./TourArt.tsx";
import { STEPS, markTourSeen, stopAt } from "./tour.ts";
import type { Stop, TakeStage } from "./tour.ts";

type Props = {
  /** The step, from 0; STEPS is the closing card; null while the tour is off. */
  step: number | null;
  /** The player has just done this step: a check, then the next one. */
  done: boolean;
  /** A chord was played already, so the next chords' numbers are on the keys. */
  played: boolean;
  /** Where the player's recording is. */
  take: TakeStage;
  onNext: () => void;
  onStop: () => void;
};

const TOUCH = "(hover: none)"; // no letter keys to press (as in Keyboard.tsx)
const SHEET = "(max-width: 980px)"; // the card is a sheet at the window's bottom
const STILL = "(prefers-reduced-motion: reduce)";
const ROOM = 8; // px of paper left bright around the parts
const NEAR = 60; // px: a part this close to the card needs no arrow
const ARROW = { land: 0.5, bow: 0.16, weight: 2.4, loop: true, delay: 0 };

/** The box around every part that is on the page, in px from the page's top-left
 * corner, with some room around it; null when none is. */
function boxAround(parts: string[], room: number): Box | null {
  const boxes = parts
    .flatMap((part) => [...document.querySelectorAll(`[data-tour="${part}"]`)])
    .map((element) => element.getBoundingClientRect());
  if (boxes.length === 0) return null;
  const left = Math.min(...boxes.map((box) => box.left)) - room;
  const top = Math.min(...boxes.map((box) => box.top)) - room;
  const right = Math.max(...boxes.map((box) => box.right)) + room;
  const bottom = Math.max(...boxes.map((box) => box.bottom)) + room;
  // Never wider than the page, or the page would scroll sideways.
  const pageWidth = document.documentElement.clientWidth;
  const x = Math.max(0, left);
  return {
    x: x + window.scrollX,
    y: top + window.scrollY,
    width: Math.min(pageWidth, right) - x,
    height: bottom - top,
  };
}

type Places = { of: Stop; bright: Box; point: Box | null; from: Spot };

/** Where the arrow leaves the card: its edge that faces the part to press. */
function leaving(card: DOMRect, point: Box): Spot {
  const left = card.left + window.scrollX;
  const top = card.top + window.scrollY;
  const above = point.y + point.height < top;
  if (!above && point.x + point.width < left) return { x: left, y: top + 110 };
  const middle = point.x + point.width / 2;
  return {
    x: Math.min(Math.max(middle, left + 40), left + card.width - 40),
    y: above ? top : top + card.height,
  };
}

/** How far a point is from a box, in px: 0 inside it. */
function distance({ x, y }: Spot, box: Box): number {
  return Math.hypot(
    Math.max(box.x - x, 0, x - box.x - box.width),
    Math.max(box.y - y, 0, y - box.y - box.height),
  );
}

/** Where the stop's parts are, looked up before every frame: a menu opens, the page
 * scrolls, the window changes, and the light follows. */
function usePlaces(stop: Stop | null, card: RefObject<HTMLElement | null>) {
  const [places, setPlaces] = useState<Places | null>(null);
  useEffect(() => {
    if (!stop) return;
    let frame = requestAnimationFrame(function look() {
      const bright = boxAround(stop.bright, ROOM);
      const point = boxAround([stop.point], 3);
      if (bright && card.current) {
        const from = point
          ? leaving(card.current.getBoundingClientRect(), point)
          : { x: 0, y: 0 };
        const next = { of: stop, bright, point, from };
        // The same places again: keep the old object, so nothing is drawn again.
        setPlaces((before) =>
          JSON.stringify(before) === JSON.stringify(next) ? before : next,
        );
      }
      frame = requestAnimationFrame(look);
    });
    return () => cancelAnimationFrame(frame);
  }, [stop, card]);
  // The places of the stop before are no use to this one.
  return places && places.of === stop ? places : null;
}

/** The tour's card, and the light on the part of the page it is about. The page
 * stays in use the whole time: the light only paints over it, and every key,
 * button and menu works. The card is named in a region of its own, and a status
 * line reads each step out, so the focus never moves by itself. */
function Tour({ step, done, played, take, onNext, onStop }: Props) {
  const touch = useMedia(TOUCH);
  const sheet = useMedia(SHEET);
  const still = useMedia(STILL);
  const card = useRef<HTMLElement>(null);
  const on = step !== null;
  const stop = stopAt(step, { touch, played, take });
  const places = usePlaces(stop, card);

  // Shown is enough: after a reload the tour doesn't start by itself again.
  useEffect(() => {
    if (on) markTourSeen();
  }, [on]);

  // Escape ends the tour, unless a menu took that key to close itself.
  useEffect(() => {
    if (!on) return;
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") onStop();
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [on, onStop]);

  // A new stop: bring its parts into view, above the sheet if the card is one.
  useEffect(() => {
    if (!stop || !card.current) return;
    const room = window.innerHeight - (sheet ? card.current.offsetHeight : 0);
    let box = boxAround(stop.bright, ROOM);
    if (box && box.height > room) box = boxAround([stop.bright[0]], ROOM);
    if (!box) return;
    const top = box.y - window.scrollY;
    const below = top + box.height - room;
    if (top >= 0 && below <= 0) return; // in view already
    // Above the sheet, in the middle of the room there is. On a wide screen only as
    // far as needed: the card scrolls with the page, and it should stay in view.
    const away = sheet
      ? top - Math.max(0, (room - box.height) / 2)
      : top < 0
        ? top
        : below;
    window.scrollBy({ top: away, behavior: still ? "auto" : "smooth" });
  }, [stop, sheet, still]);

  const closing = step === STEPS;
  const arrow =
    places?.point && !done && distance(places.from, places.point) > NEAR
      ? arrowOf(places.from, places.point, ARROW)
      : null;

  return (
    <>
      <p className="sr-only" role="status">
        {stop && step !== null
          ? `Tour, step ${step + 1} of ${STEPS}. ${stop.title}. ${stop.text}`
          : closing
            ? "Tour: that's all of it. The closing card shows what to try next."
            : ""}
      </p>

      {on && (
        <section className="plate tour-card" aria-label="Tour" ref={card}>
          <div className="in">
            <div className="tour-body" key={`${step} ${take}`}>
              {stop && step !== null ? (
                <>
                  <TourArt step={step} take={take} touch={touch} done={done} />
                  <div className="tour-say">
                    <h2>{stop.title}</h2>
                    <p>{stop.text}</p>
                  </div>
                </>
              ) : (
                <Closing />
              )}
            </div>
            <div className="tour-foot">
              {/* One diamond a step: filled once it is behind you. The status line
                  above says the same in words. */}
              <span className="tour-steps" aria-hidden="true">
                {Array.from({ length: STEPS }, (_, i) => (
                  <i
                    key={i}
                    data-state={
                      i < step || (i === step && done)
                        ? "done"
                        : i === step
                          ? "now"
                          : undefined
                    }
                  />
                ))}
              </span>
              {!closing && (
                <button type="button" className="ask-link" onClick={onStop}>
                  Skip the tour
                </button>
              )}
              <button
                type="button"
                className="tour-next"
                onClick={closing ? onStop : onNext}
              >
                {closing ? "Start playing" : "Next"}
              </button>
            </div>
          </div>
        </section>
      )}

      {places && (
        <div className="tour-light" aria-hidden="true">
          <div
            className="tour-bright"
            style={{
              left: places.bright.x,
              top: places.bright.y,
              width: places.bright.width,
              height: places.bright.height,
            }}
          />
          {places.point && (
            <div
              className="tour-point"
              style={{
                left: places.point.x,
                top: places.point.y,
                width: places.point.width,
                height: places.point.height,
              }}
            />
          )}
          {arrow && (
            <svg
              className="tour-arrow"
              key={stop?.title} // a new stop's arrow is drawn in again
              strokeWidth={ARROW.weight}
            >
              <path d={arrow.line} pathLength={1} />
              <path d={arrow.head} pathLength={1} className="head" />
            </svg>
          )}
        </div>
      )}
    </>
  );
}

/** The closing card: the three parts the tour didn't use, and what each is for. */
function Closing() {
  return (
    <div className="tour-say tour-closing">
      <h2>Now make it yours</h2>
      <ul>
        <li>
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M12 2l8.7 5v10L12 22l-8.7-5V7z" />
            <path className="full" d="M12 6l6 3-2 7-4 2-6-3 1-6z" />
          </svg>
          <span>
            <strong>Shape</strong> Drag the points to change the sound.
          </span>
        </li>
        <li>
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M6 5h15l-3 7 3 7H6l-4-7z" />
            <circle className="full" cx="8" cy="12" r="2" />
          </svg>
          <span>
            <strong>Save</strong> Keep a sound as a preset in your account.
          </span>
        </li>
        <li>
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path
              className="full"
              d="M12 2l2.4 7.6L22 12l-7.6 2.4L12 22l-2.4-7.6L2 12l7.6-2.4z"
            />
          </svg>
          <span>
            <strong>Ask AI</strong> Describe a feeling, get a sound for it.
          </span>
        </li>
      </ul>
    </div>
  );
}

export default Tour;
