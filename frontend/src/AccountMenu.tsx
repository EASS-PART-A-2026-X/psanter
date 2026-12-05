import { useEffect, useRef, useState, type SubmitEvent } from "react";
import { ApiError, deleteAccount, signIn, signOut, signUp } from "./api.ts";
import type { Account } from "./api.ts";

type Props = {
  /** Who is signed in; null for a guest, undefined while the page is still asking. */
  account: Account | null | undefined;
  /** Someone signed in, signed out or deleted the account: say so, reload the list. */
  onChange: (account: Account | null, message: string) => Promise<void>;
  /** Goes up by one when another part of the page asks the menu to open. */
  openRequest?: number;
};

// The backend's own rules, checked here first so a mistake costs no request.
const USERNAME = /^[A-Za-z0-9_-]{3,30}$/;

/** The account menu at the top right: a button that opens a small panel with the
 * sign-in form, or with who is signed in. The password goes to the backend once
 * and is never kept. */
function AccountMenu({ account, onChange, openRequest = 0 }: Props) {
  const [open, setOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null); // what the button says
  const [confirming, setConfirming] = useState(false);
  // Read at once, unlike state: two clicks in the same instant send one request.
  const sending = useRef(false);
  const menu = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const deleteButton = useRef<HTMLButtonElement>(null);
  const wasConfirming = useRef(false);

  // "Keep it" takes the confirmation away: put the focus back on Delete account,
  // not on the page.
  useEffect(() => {
    if (wasConfirming.current && !confirming) deleteButton.current?.focus();
    wasConfirming.current = confirming;
  }, [confirming]);

  // Another part of the page asked for the menu: a guest's "Sign in". (Adjusted
  // while drawing, as React suggests for a prop that changes.)
  const [seenRequest, setSeenRequest] = useState(openRequest);
  if (openRequest !== seenRequest) {
    setSeenRequest(openRequest);
    setOpen(true);
  }

  // A press anywhere outside the menu closes it, as close(false) would.
  useEffect(() => {
    if (!open) return;
    function onPointerDown(event: PointerEvent) {
      if (menu.current?.contains(event.target as Node)) return;
      setOpen(false);
      setError(null);
      setConfirming(false);
    }
    document.addEventListener("pointerdown", onPointerDown);
    return () => document.removeEventListener("pointerdown", onPointerDown);
  }, [open]);

  function close(refocus: boolean) {
    setOpen(false);
    setError(null);
    setConfirming(false);
    if (refocus) trigger.current?.focus();
  }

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

  /** Done: close the panel, put the focus back on its button, and let the page
   * say what happened. */
  async function finish(next: Account | null, message: string) {
    close(true);
    await onChange(next, message);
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
        await finish(
          created,
          `Welcome, ${created.username}. Your account starts with its own copies of the demo presets.`,
        );
      });
    } else {
      run("Signing in…", async () => {
        const signedIn = await signIn(username, password);
        await finish(signedIn, `Signed in as ${signedIn.username}.`);
      });
    }
  }

  if (account === undefined) return null; // still asking: show nothing yet

  return (
    <div
      className="account-menu"
      ref={menu}
      onKeyDown={(event) => {
        if (event.key === "Escape" && open) {
          event.stopPropagation();
          close(true);
        }
      }}
    >
      <button
        ref={trigger}
        type="button"
        className="account-trigger"
        aria-expanded={open}
        aria-controls="account-panel"
        aria-label={
          account
            ? `Account: ${account.username}`
            : "Sign in or create an account"
        }
        onClick={() => (open ? close(false) : setOpen(true))}
      >
        <svg viewBox="0 0 16 16" aria-hidden="true">
          <circle
            cx="8"
            cy="5.5"
            r="2.8"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.6"
          />
          <path
            d="M2.6 14.2c.9-2.7 2.9-4 5.4-4s4.5 1.3 5.4 4"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.6"
            strokeLinecap="round"
          />
        </svg>
        {account ? account.username : "Sign in"}
      </button>

      {open && (
        <section
          id="account-panel"
          aria-label="Account"
          className="account-panel"
        >
          {account === null ? (
            <form onSubmit={handleSubmit} className="account-form">
              <div className="field">
                <label htmlFor="account-username">Username</label>
                <input
                  id="account-username"
                  name="username"
                  autoComplete="username"
                  maxLength={30}
                  required
                  autoFocus // the panel opened to sign in: start there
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
                <button
                  type="submit"
                  value="create"
                  className="secondary"
                  disabled={busy !== null}
                >
                  {busy === "Creating…" ? busy : "Create account"}
                </button>
              </div>
              <small>
                Sign in to save your own presets and to ask the AI. A username
                and a password are all it takes: no email.
              </small>
            </form>
          ) : (
            <div className="account-in">
              <p>
                Signed in as <strong>{account.username}</strong>.
              </p>
              <div className="buttons">
                <button
                  type="button"
                  disabled={busy !== null}
                  autoFocus
                  onClick={() =>
                    run("Signing out…", async () => {
                      await signOut();
                      await finish(null, "Signed out.");
                    })
                  }
                >
                  {busy === "Signing out…" ? busy : "Sign out"}
                </button>
                {!confirming && (
                  <button
                    ref={deleteButton}
                    type="button"
                    disabled={busy !== null}
                    onClick={() => setConfirming(true)}
                  >
                    Delete account
                  </button>
                )}
              </div>
              {confirming && (
                <div
                  className="confirm"
                  role="group"
                  aria-label="Delete account"
                >
                  <p>
                    Delete {account.username} and all its presets? This can't be
                    undone.
                  </p>
                  <div className="buttons">
                    <button
                      type="button"
                      className="danger"
                      disabled={busy !== null}
                      onClick={() =>
                        run("Deleting…", async () => {
                          await deleteAccount();
                          await finish(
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
                      autoFocus // the safe choice gets the focus
                      onClick={() => setConfirming(false)}
                    >
                      Keep it
                    </button>
                  </div>
                </div>
              )}
            </div>
          )}
          {error && <p role="alert">{error}</p>}
        </section>
      )}
    </div>
  );
}

export default AccountMenu;
