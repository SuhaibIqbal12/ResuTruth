import { defineConfig } from "@playwright/test";
import base from "./playwright.config";

const servers = Array.isArray(base.webServer) ? base.webServer : [];
// Exercise the exact npm run dev command and the no-Supabase laptop setup.
export default defineConfig({
  ...base,
  testDir: "./tests/dev-e2e",
  webServer: [
    {
      ...servers[0],
      command: "npm run dev -- --hostname 127.0.0.1 --port 3001",
      timeout: 120000,
      env: {
        NEXT_PUBLIC_API_URL: "http://127.0.0.1:8001",
        NEXT_PUBLIC_SUPABASE_URL: "",
        NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY: "",
        NEXT_TELEMETRY_DISABLED: "1",
      },
    },
    servers[1],
  ],
});
