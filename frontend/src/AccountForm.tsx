import { useRef, useState, type SubmitEvent } from "react";
import { ApiError, signIn, signUp } from "./api.ts";
import type { Account } from "./api.ts";

type Props = {
  /** The button that comes first, which Enter presses: the app's menu signs in;
   * the landing page's "Create an account" creates one. */
  first?: "sign-in" | "create";
  /** Signed in, or the account was made: who it is, and a sentence that says so. */
  onDone: (account: Account, message: string) => Promise<void>;
};

// The backend's own rules, checked here first so a mistake costs no request.
const USERNAME = /^[A-Za-z0-9_-]{3,30}$/;

/** The sign-in form: a username, a password, and Sign in or Create account. The
 * password goes to the backend once and is never kept. The app's account menu
 * and the landing page's dialog both show it. */
function AccountForm({ first = "sign-in", onDone }: Props) {
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null); // what the button says
  // Read at once, unlike state: two clicks in the same instant send one request.
  const sending = useRef(false);
  const creatingFirst = first === "create";

  async function run(label: string, action: () => Promise<void>) {
    if (sending.current) return;
    sending.current = true;
    setError(null);
    setBusy(label);
    try {
      await action();
    } catch (problem) {
      if (!(problem instanceof ApiError)) console.error(problem);
      setError(
        problem instanceof ApiError
          ? problem.message
          : "Something went wrong on this page. Try again.",
      );
    } finally {
      sending.current = false;
      setBusy(null);
    }
  }

  function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const username = String(data.get("username")).trim();
    const password = String(data.get("password")); // spaces count in a password
    // Which of the two buttons sent the form.
    const creating =
      (event.nativeEvent.submitter as HTMLButtonElement | null)?.value ===
      "create";
    if (!USERNAME.test(username)) {
      setError(
        "A username has 3 to 30 letters, digits, _ or -, with no spaces.",
      );
      return;
    }
    if (password.length < 8 || password.length > 128) {
      setError(
        creating
          ? "Choose a password of at least 8 characters."
          : "Wrong username or password.",
      );
      return;
    }
    if (creating) {
      run("Creating…", async () => {
        const created = await signUp(username, password);
        await onDone(
          created,
          `Welcome, ${created.username}. Your account starts with its own copies of the demo presets.`,
        );
      });
    } else {
      run("Signing in…", async () => {
        const signedIn = await signIn(username, password);
        await onDone(signedIn, `Signed in as ${signedIn.username}.`);
      });
    }
  }

  const signInButton = (
    <button
      key="sign-in"
      type="submit"
      value="sign-in"
      className={creatingFirst ? "secondary" : undefined}
      disabled={busy !== null}
    >
      {busy === "Signing in…" ? busy : "Sign in"}
    </button>
  );
  const createButton = (
    <button
      key="create"
      type="submit"
      value="create"
      className={creatingFirst ? undefined : "secondary"}
      disabled={busy !== null}
    >
      {busy === "Creating…" ? busy : "Create account"}
    </button>
  );

  return (
    <form onSubmit={handleSubmit} className="account-form">
      <div className="field">
        <label htmlFor="account-username">Username</label>
        <input
          id="account-username"
          name="username"
          autoComplete="username"
          maxLength={30}
          required
          autoFocus // the form opened to sign in: start there
        />
      </div>
      <div className="field">
        <label htmlFor="account-password">Password</label>
        <input
          id="account-password"
          name="password"
          type="password"
          autoComplete={creatingFirst ? "new-password" : "current-password"}
          maxLength={128}
          required
        />
      </div>
      <div className="buttons">
        {creatingFirst
          ? [createButton, signInButton]
          : [signInButton, createButton]}
      </div>
      <small>
        Sign in to save your own presets and to ask the AI. A username and a
        password are all it takes: no email.
      </small>
      {error && <p role="alert">{error}</p>}
    </form>
  );
}

export default AccountForm;
