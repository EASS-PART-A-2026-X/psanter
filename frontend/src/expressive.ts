// Expressive mode: each mood gets a scene of its own, and the whole page takes its
// colours (expressive.css, under html[data-expressive]). It starts off. Like the
// colour theme, the choice is kept in this browser only (localStorage), and the
// page works without it.

import { read, write } from "./storage.ts";

const STORAGE_KEY = "psanter-expressive";
// Set once the page has offered expressive mode, so it never offers it again.
const OFFERED_KEY = "psanter-expressive-offered";

export function storedExpressive(): boolean {
  return read(STORAGE_KEY) === "on";
}

/** Is expressive mode on, on the page as it is now? */
export function isExpressive(): boolean {
  return "expressive" in document.documentElement.dataset;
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
