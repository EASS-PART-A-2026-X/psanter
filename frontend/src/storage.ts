// What this browser remembers (localStorage). Every reader works without it.

export function read(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null; // a private window or blocked site data
  }
}

export function write(key: string, value: string): void {
  try {
    localStorage.setItem(key, value);
  } catch {
    // Storage is blocked: the choice still holds until the page is reloaded.
  }
}
