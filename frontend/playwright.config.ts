import { defineConfig } from "@playwright/test";

const baseURL = "http://localhost:3000";
const api = "http://127.0.0.1:8000/api/v1";
export default defineConfig({
  testDir: "e2e",
  workers: 1,
  use: { browserName: "chromium", baseURL },
  webServer: [
    {
      command:
        "uv run --frozen uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000",
      cwd: "../backend",
      url: api + "/health",
      env: { APP_ENV: "test", CORS_ALLOWED_ORIGINS: JSON.stringify([baseURL]) },
    },
    {
      command: "npm run start",
      url: baseURL,
      env: { NEXT_PUBLIC_API_BASE_URL: api },
    },
  ],
});
