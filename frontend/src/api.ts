// The only module that talks to the backend. Components call these functions and
// never call fetch themselves.

// Vite reads VITE_BACKEND_URL from frontend/.env when the dev server starts or the
// app is built. The address must be reachable from the user's browser.
export const BACKEND_URL: string =
  import.meta.env.VITE_BACKEND_URL || "http://localhost:8000";

const TIMEOUT_MS = 5000; // without a limit, a hung backend leaves the page waiting

/** Does the backend answer? False when it is stopped, slow, or at another address. */
export async function getHealth(): Promise<boolean> {
  try {
    const response = await fetch(`${BACKEND_URL}/health`, {
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
    return response.ok;
  } catch {
    // fetch throws when no reply arrives, or when the browser blocks the reply
    // because the backend did not allow this page's origin (CORS).
    return false;
  }
}
