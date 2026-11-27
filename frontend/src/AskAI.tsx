import { useRef, useState, type SubmitEvent } from "react";
import { ApiError, suggestPreset } from "./api.ts";
import type { PresetInput } from "./api.ts";

type Props = {
  /** The AI's preset arrived: put it in the add form and on the keyboard. */
  onSuggestion: (preset: PresetInput) => void;
};

/** A feeling in words in, a preset out. The preset is not saved: it fills the add
 * form, and the user keeps it with Add preset. */
function AskAI({ onSuggestion }: Props) {
  const [error, setError] = useState<string | null>(null);
  const [asking, setAsking] = useState(false);
  // The same fact, readable at once: two clicks in the same instant send one request.
  const sending = useRef(false);

  async function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault(); // stay on the page: the browser would reload it
    const data = new FormData(event.currentTarget);
    const description = String(data.get("description"));
    // The browser's "required" lets only spaces through, and the backend would
    // answer them with a 422.
    if (!description.trim()) {
      setError(
        'Describe a feeling first, for example "rainy night, a bit sad".',
      );
      return;
    }
    if (sending.current) return;
    sending.current = true;
    setError(null);
    setAsking(true);
    try {
      onSuggestion(await suggestPreset(description));
    } catch (problem) {
      if (!(problem instanceof ApiError)) console.error(problem);
      setError(
        problem instanceof ApiError
          ? problem.message
          : "Something went wrong in the page. Reload it and try again.",
      );
    } finally {
      sending.current = false;
      setAsking(false);
    }
  }

  return (
    <form className="ask-ai" onSubmit={handleSubmit}>
      <label htmlFor="ask-ai-description">Describe a feeling</label>
      <div className="ask-ai-row">
        <input
          id="ask-ai-description"
          name="description"
          type="text"
          maxLength={300}
          required
          placeholder="rainy night, a bit sad"
          aria-describedby="ask-ai-hint"
        />
        <button type="submit" disabled={asking}>
          {asking && <span className="spinner" aria-hidden="true" />}
          {asking ? "Asking the AI…" : "Ask AI"}
        </button>
      </div>
      <small id="ask-ai-hint">
        The AI fills in the form below and puts it on the keyboard. Nothing is
        saved until you click Add preset.
      </small>
      {error && <p role="alert">{error}</p>}
    </form>
  );
}

export default AskAI;
