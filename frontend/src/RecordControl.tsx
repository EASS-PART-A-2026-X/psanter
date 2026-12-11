import { useEffect, useRef, useState } from "react";
import { LONGEST_TAKE_S, Recorder, midiFile, wavOf } from "./recorder.ts";
import type { Take } from "./recorder.ts";
import type { TakeStage } from "./tour.ts";

type State =
  | { kind: "idle" }
  | { kind: "recording"; since: number } // performance.now() at Record
  | { kind: "stopping" }
  | { kind: "take"; take: Take; name: string; saved: boolean };

/** 0:42, or 10:00: minutes and seconds, as a recorder shows them. */
function clock(seconds: number): string {
  const whole = Math.max(0, Math.floor(seconds));
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, "0")}`;
}

/** The files' shared name, from the moment Record was pressed:
 * psanter-2026-12-06-1430. */
function fileName(started: Date): string {
  const two = (n: number) => String(n).padStart(2, "0");
  return (
    `psanter-${started.getFullYear()}-${two(started.getMonth() + 1)}-` +
    `${two(started.getDate())}-${two(started.getHours())}${two(started.getMinutes())}`
  );
}

/** Hand a file to the browser, which puts it in the downloads folder (or asks where,
 * if the player chose that in the browser's settings). */
function download(file: Blob, name: string): void {
  const address = URL.createObjectURL(file);
  const link = document.createElement("a");
  link.href = address;
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(address), 10_000); // after the browser has it
}

type Props = {
  /** Where the recording is, each time that changes. */
  onTake?: (stage: TakeStage) => void;
  /** The take was saved to a file. */
  onSaved?: () => void;
};

/** Record what is played, then save it as a sound file or a MIDI file, or discard
 * it. The take never leaves the browser: nothing is sent to the backend. */
function RecordControl({ onTake, onSaved }: Props) {
  const recorder = useRef<Recorder | null>(null);
  const [state, setState] = useState<State>({ kind: "idle" });
  const [now, setNow] = useState(0); // performance.now(), for the running time
  const [say, setSay] = useState(""); // what the status line tells the player
  const [making, setMaking] = useState(false); // the WAV file is being made
  const started = useRef(new Date());

  // Stop and forget a take still recording if the keyboard goes away.
  useEffect(() => () => recorder.current?.abandon(), []);

  async function stop(sentence?: string) {
    if (!recorder.current) return;
    setState({ kind: "stopping" });
    const take = await recorder.current.stop();
    if (take.notes.length === 0) {
      setState({ kind: "idle" });
      setSay("Nothing was played, so there is nothing to save.");
      return;
    }
    setState({
      kind: "take",
      take,
      name: fileName(started.current),
      saved: false,
    });
    const notes =
      take.notes.length === 1 ? "1 note" : `${take.notes.length} notes`;
    setSay(
      sentence ??
        `Your take: ${clock(take.seconds)}, ${notes}. Save it, or discard it.` +
          (take.audio
            ? ""
            : " This browser can't record sound, so it saves MIDI only."),
    );
  }

  function record() {
    recorder.current ??= new Recorder();
    recorder.current.start();
    started.current = new Date();
    const since = performance.now();
    setNow(since);
    setState({ kind: "recording", since });
    setSay("Recording");
  }

  // While recording: the running time, and the longest take's stop.
  const recording = state.kind === "recording";
  const busy = recording || state.kind === "stopping"; // Stop shows until the take is in
  useEffect(() => {
    if (!recording) return;
    const tick = setInterval(() => setNow(performance.now()), 250);
    const limit = setTimeout(() => {
      void stop(
        `Stopped at ${clock(LONGEST_TAKE_S)}, the longest a take can be. Save it, or discard it.`,
      );
    }, LONGEST_TAKE_S * 1000);
    return () => {
      clearInterval(tick);
      clearTimeout(limit);
    };
    // stop() only reads refs and setters, so it never needs a new timer.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [recording]);

  const stage = busy ? "recording" : state.kind === "take" ? "ready" : "none";
  useEffect(() => {
    onTake?.(stage);
    // Only when the stage changes, not each time the page hands over a new function.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [stage]);

  // Leaving the page would lose a take that is recording or not saved yet: the
  // browser asks first.
  const unsaved = recording || (state.kind === "take" && !state.saved);
  useEffect(() => {
    if (!unsaved) return;
    const ask = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", ask);
    return () => window.removeEventListener("beforeunload", ask);
  }, [unsaved]);

  function save(file: Blob, name: string) {
    download(file, name);
    // The take as it is now: a WAV file can finish after Discard was pressed.
    setState((now) => (now.kind === "take" ? { ...now, saved: true } : now));
    setSay(`Saved ${name}.`);
    onSaved?.();
  }

  // A long take's WAV file takes a few seconds to make, so the page says so and the
  // button waits.
  async function saveAudio(audio: Blob, name: string) {
    setMaking(true);
    setSay("Making the WAV file…");
    try {
      save(await wavOf(audio), `${name}.wav`);
    } catch {
      setSay("This browser couldn't make the WAV file. Save MIDI still works.");
    } finally {
      setMaking(false);
    }
  }

  return (
    <div
      className="recorder"
      role="group"
      aria-label="Record what you play"
      data-tour="recorder"
    >
      {state.kind !== "take" ? (
        <>
          <button
            type="button"
            className="rec-button"
            data-tour="record"
            data-recording={busy || undefined}
            disabled={state.kind === "stopping"}
            onClick={() => (recording ? void stop() : record())}
          >
            <span className="rec-mark" aria-hidden="true" />
            {busy ? "Stop" : "Record"}
          </button>
          {recording && (
            <span className="take-time" aria-hidden="true">
              {clock((now - state.since) / 1000)}
            </span>
          )}
        </>
      ) : (
        <>
          <span className="take-info" aria-hidden="true">
            Take {clock(state.take.seconds)}
          </span>
          {state.take.audio && (
            <button
              type="button"
              disabled={making}
              onClick={() => void saveAudio(state.take.audio!, state.name)}
            >
              Save audio
            </button>
          )}
          <button
            type="button"
            data-tour="save-midi"
            onClick={() =>
              save(
                new Blob([midiFile(state.take.notes, "Psanter take")], {
                  type: "audio/midi",
                }),
                `${state.name}.mid`,
              )
            }
          >
            Save MIDI
          </button>
          <button
            type="button"
            onClick={() => {
              setState({ kind: "idle" });
              setSay(state.saved ? "" : "Discarded the take.");
            }}
          >
            {state.saved ? "Done" : "Discard"}
          </button>
        </>
      )}
      <span role="status">{say}</span>
    </div>
  );
}

export default RecordControl;
