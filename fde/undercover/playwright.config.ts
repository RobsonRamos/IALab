import { defineConfig } from "@playwright/test";

// Its own ports and database, so the tests never touch a running copy.
// One worker, because starting a run ends any other run in the database.
const BACKEND_PORT = "8100";
const DASHBOARD_PORT = "5273";

export default defineConfig({
  testDir: "e2e",
  outputDir: "e2e/test-results",
  reporter: "list",
  workers: 1,
  use: { baseURL: `http://localhost:${DASHBOARD_PORT}` },
  webServer: [
    {
      command: `uv run -m backend.seed && uv run -m uvicorn backend.main:app --port ${BACKEND_PORT}`,
      url: `http://127.0.0.1:${BACKEND_PORT}/api/health`,
      env: { UNDERCOVER_DB: "e2e/e2e.db" },
    },
    {
      command: `npx vite dashboard --port ${DASHBOARD_PORT} --strictPort`,
      url: `http://localhost:${DASHBOARD_PORT}`,
      env: { BACKEND_PORT },
    },
  ],
});
