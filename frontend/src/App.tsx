import { useEffect, useState } from "react";
import { BACKEND_URL, getHealth } from "./api.ts";

type BackendStatus = "checking" | "connected" | "unreachable";

function App() {
  const [status, setStatus] = useState<BackendStatus>("checking");

  useEffect(() => {
    let ignore = false; // set when the component is removed before the reply arrives
    getHealth().then((ok) => {
      if (!ignore) setStatus(ok ? "connected" : "unreachable");
    });
    return () => {
      ignore = true;
    };
  }, []);

  return (
    <main>
      <h1>Psanter</h1>
      <p>
        Press one key and hear a whole chord that fits the feeling you picked.
      </p>
      {status === "checking" && <p role="status">Checking the backend…</p>}
      {status === "connected" && <p role="status">Backend connected.</p>}
      {status === "unreachable" && (
        <p role="alert">
          Can't reach the backend at {BACKEND_URL}. Start it (
          <code>uv run fastapi dev</code> in <code>backend/</code>) and reload
          this page.
        </p>
      )}
    </main>
  );
}

export default App;
