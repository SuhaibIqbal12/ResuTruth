import { defineConfig } from "@playwright/test";
const python =
  process.platform === "win32"
    ? "..\\backend\\.venv\\Scripts\\python.exe"
    : "../backend/.venv/bin/python";
export default defineConfig({
  testDir: "./tests/e2e",
  timeout: 45000,
  fullyParallel: false,
  workers: 1,
  use: {
    baseURL: "http://127.0.0.1:3001",
    browserName: "chromium",
    launchOptions: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH
      ? {
          executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH,
          args: ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
        }
      : {},
  },
  webServer: [
    {
      command: "npm run start -- --hostname 127.0.0.1 --port 3001",
      url: "http://127.0.0.1:3001/analyze",
      reuseExistingServer: false,
    },
    {
      command: `"${python}" -m uvicorn app.main:app --app-dir ../backend --host 127.0.0.1 --port 8001`,
      url: "http://127.0.0.1:8001/health",
      reuseExistingServer: false,
      env: { AI_PROVIDER: "none",
        RAZORPAY_ENABLED: "false", AUTH_REQUIRED: "false", ENVIRONMENT: "test" },
    },
  ],
});
