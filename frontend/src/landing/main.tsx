import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "../fonts/fonts.css";
import "../fonts/moods.css";
import "../index.css";
import "./landing.css";
import ErrorBoundary from "../ErrorBoundary.tsx";
import { applyTheme, storedTheme } from "../theme.ts";
import Landing from "./Landing.tsx";

// The saved colour theme first, so the page never flashes the other one.
applyTheme(storedTheme());

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <ErrorBoundary>
      <Landing />
    </ErrorBoundary>
  </StrictMode>,
);
