import { useEffect, useEffectEvent } from "react";

/** Calls `then` once, `ms` after the visitor's first click or key press. For the
 * small notes that wait until someone is really using the page. It waits only
 * while `waiting` is true, and starts over when that becomes true again. */
export function useAfterFirstAction(
  waiting: boolean,
  ms: number,
  then: () => void,
): void {
  const onTime = useEffectEvent(then);
  useEffect(() => {
    if (!waiting) return;
    let timer = 0;
    function start() {
      stopListening();
      timer = window.setTimeout(() => onTime(), ms);
    }
    function stopListening() {
      window.removeEventListener("pointerdown", start);
      window.removeEventListener("keydown", start);
    }
    window.addEventListener("pointerdown", start);
    window.addEventListener("keydown", start);
    return () => {
      stopListening();
      clearTimeout(timer);
    };
  }, [waiting, ms]);
}
