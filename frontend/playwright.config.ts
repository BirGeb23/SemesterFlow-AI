import { defineConfig } from "@playwright/test";
import { apiBase, apiPort, health, webOrigin, webPort } from "./e2e/servers";

export default defineConfig({
  testDir: "e2e",
  workers: 1,
  use: {
    browserName: "chromium",
    baseURL: webOrigin,
    screenshot: "only-on-failure",
  },
  webServer: [
    {
      command: `uv run --frozen uvicorn --no-access-log tests.browser_server:create_browser_app --factory --host 127.0.0.1 --port ${apiPort}`,
      cwd: "../backend",
      url: health,
      env: {
        APP_ENV: "test",
        AUTH_MODE: "emulator",
        DB_TARGET: "e2e",
        FIREBASE_AUTH_EMULATOR_HOST: "127.0.0.1:9099",
        CORS_ALLOWED_ORIGINS: JSON.stringify([webOrigin]),
      },
      reuseExistingServer: false,
      gracefulShutdown: { signal: "SIGTERM", timeout: 5000 },
    },
    {
      command: `npm run build && npx --no-install next start -H localhost -p ${webPort}`,
      url: webOrigin,
      env: { NEXT_PUBLIC_API_BASE_URL: apiBase, SEMESTERFLOW_E2E: "1" },
      timeout: 120_000,
      reuseExistingServer: false,
      gracefulShutdown: { signal: "SIGTERM", timeout: 5000 },
    },
  ],
});
