import { useEffect, useRef } from "react";
import AccountForm from "../AccountForm.tsx";

type Props = {
  /** Which way the dialog opened, or null while it is closed. */
  as: "sign-in" | "create" | null;
  onClose: () => void;
  /** Signed in or the account was made: where to go next. */
  onDone: () => void;
};

/** The landing page's account dialog: the same form as the app's account menu,
 * in a window over the page. The browser keeps the focus inside it while it is
 * open, and Escape closes it. */
function AccountDialog({ as, onClose, onDone }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const element = dialog.current;
    if (!element) return;
    if (as && !element.open) {
      element.showModal();
      // Straight to the username: it is what the visitor came to type.
      element.querySelector("input")?.focus();
    }
    if (!as && element.open) element.close();
  }, [as]);

  return (
    <dialog
      ref={dialog}
      className="l-dialog"
      aria-labelledby="dialog-heading"
      onClose={onClose}
      // A click on the dimmed page around the window closes it too.
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <div className="l-dialog-in">
        <div className="l-dialog-head">
          <h2 id="dialog-heading">
            {as === "create" ? "Create an account" : "Sign in"}
          </h2>
          <button
            type="button"
            className="icon-btn"
            aria-label="Close"
            onClick={onClose}
          >
            <svg viewBox="0 0 16 16" aria-hidden="true">
              <path
                d="M3.5 3.5l9 9M12.5 3.5l-9 9"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
              />
            </svg>
          </button>
        </div>
        {as && (
          <AccountForm
            key={as}
            first={as}
            onDone={async () => {
              onDone();
            }}
          />
        )}
      </div>
    </dialog>
  );
}

export default AccountDialog;
