// The colour theme: follow the system, or the visitor's own choice. The choice is
// kept in this browser only (localStorage), and the page works without it.

export const THEMES = ["auto", "light", "dark"] as const;
export type Theme = (typeof THEMES)[number];

const STORAGE_KEY = "psanter-theme";

/** The saved choice, or "auto" when there is none or storage is blocked. */
export function storedTheme(): Theme {
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    return THEMES.find((theme) => theme === saved) ?? "auto";
  } catch {
    return "auto"; // a private window or blocked site data
  }
}

/** "auto" removes the attribute, so the stylesheet follows prefers-color-scheme. */
export function applyTheme(theme: Theme): void {
  if (theme === "auto") delete document.documentElement.dataset.theme;
  else document.documentElement.dataset.theme = theme;
}

export function chooseTheme(theme: Theme): void {
  applyTheme(theme);
  try {
    localStorage.setItem(STORAGE_KEY, theme);
  } catch {
    // Storage is blocked: the choice still holds until the page is reloaded.
  }
}
