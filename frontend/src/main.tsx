import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./fonts/fonts.css";
import "./fonts/moods.css";
import "./index.css";
import "./expressive.css";
import "./tour.css";
import App from "./App.tsx";
import ErrorBoundary from "./ErrorBoundary.tsx";
import { applyExpressive, storedExpressive } from "./expressive.ts";
import { applyTheme, storedTheme } from "./theme.ts";

// The saved colour theme (and expressive mode) first, so the page never flashes
// the other look.
applyTheme(storedTheme());
applyExpressive(storedExpressive());

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <ErrorBoundary>
      <App />
    </ErrorBoundary>
  </StrictMode>,
);
