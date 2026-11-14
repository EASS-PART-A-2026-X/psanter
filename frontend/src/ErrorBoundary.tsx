import { Component, type ErrorInfo, type ReactNode } from "react";

type Props = { children: ReactNode };
type State = { crashed: boolean };

/** The last safety net. If a bug in the page throws while drawing it, React would
 * leave a blank page; this shows a sentence with a next step instead. The details
 * go to the browser's console, for whoever fixes it. */
class ErrorBoundary extends Component<Props, State> {
  state: State = { crashed: false };

  static getDerivedStateFromError(): State {
    return { crashed: true };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("The page crashed:", error, info.componentStack);
  }

  render() {
    if (this.state.crashed) {
      return (
        <main>
          <h1>Psanter</h1>
          <p role="alert">
            Something went wrong in the page. Reload it to start again. Your
            saved presets are safe in the backend.
          </p>
        </main>
      );
    }
    return this.props.children;
  }
}

export default ErrorBoundary;
