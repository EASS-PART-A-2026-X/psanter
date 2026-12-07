// Expressive mode: each mood gets a scene of its own, and the whole page takes its
// colours (index.css, under html[data-expressive]). It starts off. Like the
// colour theme, the choice is kept in this browser only (localStorage), and the
// page works without it.

const STORAGE_KEY = "psanter-expressive";
// Set once the page has offered expressive mode, so it never offers it again.
const OFFERED_KEY = "psanter-expressive-offered";

function read(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null; // a private window or blocked site data
  }
}

function write(key: string, value: string): void {
  try {
    localStorage.setItem(key, value);
  } catch {
    // Storage is blocked: the choice still holds until the page is reloaded.
  }
}

export function storedExpressive(): boolean {
  return read(STORAGE_KEY) === "on";
}

export function applyExpressive(on: boolean): void {
  if (on) document.documentElement.dataset.expressive = "";
  else delete document.documentElement.dataset.expressive;
}

export function chooseExpressive(on: boolean): void {
  applyExpressive(on);
  write(STORAGE_KEY, on ? "on" : "off");
}

export function wasOffered(): boolean {
  return read(OFFERED_KEY) === "yes";
}

export function markOffered(): void {
  write(OFFERED_KEY, "yes");
}
