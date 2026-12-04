import { useRef, useState, type SubmitEvent } from "react";
import { ApiError, deleteAccount, signIn, signOut, signUp } from "./api.ts";
import type { Account } from "./api.ts";

type Props = {
  /** Who is signed in; null for a guest, undefined while the page is still asking. */
  account: Account | null | undefined;
  /** Someone signed in, signed out or deleted the account: say so, reload the list. */
  onChange: (account: Account | null, message: string) => Promise<void>;
};

// The backend's own rules, checked here first so a mistake costs no request.
const USERNAME = /^[A-Za-z0-9_-]{3,30}$/;

/** Signing in and out. The password goes to the backend once and is never kept. */
function AccountBar({ account, onChange }: Props) {
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null); // what the button says
  const [confirming, setConfirming] = useState(false);
  // Read at once, unlike state: two clicks in the same instant send one request.
  const sending = useRef(false);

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
          : "Something went wrong in the page. Reload it and try again.",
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
        await onChange(
          created,
          `Welcome, ${created.username}. Your account starts with its own copies of the demo presets.`,
        );
      });
    } else {
      run("Signing in…", async () => {
        const signedIn = await signIn(username, password);
        await onChange(signedIn, `Signed in as ${signedIn.username}.`);
      });
    }
  }

  if (account === undefined) return null; // still asking: show nothing yet

  if (account === null) {
    return (
      <section aria-label="Account" className="account">
        <form onSubmit={handleSubmit} className="account-form">
          <div className="field">
            <label htmlFor="account-username">Username</label>
            <input
              id="account-username"
              name="username"
              autoComplete="username"
              maxLength={30}
              required
            />
          </div>
          <div className="field">
            <label htmlFor="account-password">Password</label>
            <input
              id="account-password"
              name="password"
              type="password"
              autoComplete="current-password"
              maxLength={128}
              required
            />
          </div>
          <div className="buttons">
            <button type="submit" value="sign-in" disabled={busy !== null}>
              {busy === "Signing in…" ? busy : "Sign in"}
            </button>
            <button type="submit" value="create" disabled={busy !== null}>
              {busy === "Creating…" ? busy : "Create account"}
            </button>
          </div>
        </form>
        <small>
          Sign in to save your own presets and to ask the AI. A username and a
          password are all it takes: no email.
        </small>
        {error && <p role="alert">{error}</p>}
      </section>
    );
  }

  return (
    <section aria-label="Account" className="account">
      <p>
        Signed in as <strong>{account.username}</strong>.
      </p>
      <div className="buttons">
        <button
          type="button"
          disabled={busy !== null}
          onClick={() =>
            run("Signing out…", async () => {
              await signOut();
              await onChange(null, "Signed out.");
            })
          }
        >
          {busy === "Signing out…" ? busy : "Sign out"}
        </button>
        {!confirming && (
          <button
            type="button"
            disabled={busy !== null}
            onClick={() => setConfirming(true)}
          >
            Delete account
          </button>
        )}
      </div>
      {confirming && (
        <div className="confirm" role="group" aria-label="Delete account">
          <p>
            Delete {account.username} and all its presets? This can't be undone.
          </p>
          <div className="buttons">
            <button
              type="button"
              disabled={busy !== null}
              onClick={() =>
                run("Deleting…", async () => {
                  await deleteAccount();
                  setConfirming(false);
                  await onChange(
                    null,
                    `Deleted the account ${account.username} and its presets.`,
                  );
                })
              }
            >
              {busy === "Deleting…" ? busy : "Yes, delete it"}
            </button>
            <button
              type="button"
              disabled={busy !== null}
              onClick={() => setConfirming(false)}
            >
              Keep it
            </button>
          </div>
        </div>
      )}
      {error && <p role="alert">{error}</p>}
    </section>
  );
}

export default AccountBar;
