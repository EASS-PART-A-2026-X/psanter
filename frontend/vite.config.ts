import { fileURLToPath } from "node:url";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  // Two pages: the landing page at / and the app at /play/.
  build: {
    rolldownOptions: {
      input: {
        landing: fileURLToPath(new URL("index.html", import.meta.url)),
        play: fileURLToPath(new URL("play/index.html", import.meta.url)),
      },
    },
  },
  server: {
    // The backend allows exactly http://localhost:5173 (FRONTEND_ORIGIN), so fail
    // if the port is taken instead of moving to 5174, where every call would be
    // blocked. The default host, localhost, keeps the page off the network.
    port: 5173,
    strictPort: true,
    // The Python tests' virtual environment holds thousands of files that are no
    // part of the page: don't watch them for changes.
    watch: { ignored: ["**/.venv/**", "**/test-results/**"] },
  },
});
