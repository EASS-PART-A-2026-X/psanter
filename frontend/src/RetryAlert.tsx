import { useState } from "react";

type Props = {
  /** What went wrong, as a sentence ready to show. */
  message: string;
  /** Ask the backend again. The alert goes when the answer is good. */
  onRetry: () => Promise<unknown>;
};

/** A problem the player can fix by asking again, without reloading the page (which
 * would lose the sound on the table). */
function RetryAlert({ message, onRetry }: Props) {
  const [trying, setTrying] = useState(false);

  async function retry() {
    if (trying) return; // one request at a time
    setTrying(true);
    try {
      await onRetry();
    } finally {
      setTrying(false);
    }
  }

  return (
    <div role="alert" className="alert">
      <span>{message}</span>
      {/* aria-disabled, not disabled: the button keeps the keyboard's focus. */}
      <button
        type="button"
        className="secondary"
        aria-disabled={trying}
        onClick={retry}
      >
        {trying ? "Trying again…" : "Try again"}
      </button>
    </div>
  );
}

export default RetryAlert;
