import { defineConfig, devices } from "@playwright/test";

/**
 * End-to-end tests drive the real UI against the real API on an isolated, throwaway test platform
 * (scripts/e2e_server.py): temporary database, fixture accounts, scripted provider. Nothing is mocked and no
 * real deployment or credential is involved.
 *
 *   npm run e2e                               bundled Chromium (once: npx playwright install chromium)
 *   E2E_BROWSER_CHANNEL=msedge npm run e2e    use an installed Edge / Chrome instead ("chrome", "msedge")
 */
const API_PORT = Number(process.env.E2E_API_PORT ?? 8010);
const WEB_PORT = Number(process.env.E2E_WEB_PORT ?? 3100);
const channel = process.env.E2E_BROWSER_CHANNEL || undefined;

export default defineConfig({
  testDir: "./e2e",
  timeout: 90_000,
  expect: { timeout: 15_000 },
  fullyParallel: false,
  workers: 1, // the tests share one platform and read each other's runs
  retries: 0,
  reporter: [["list"], ["html", { open: "never" }]],
  use: {
    baseURL: `http://localhost:${WEB_PORT}`,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    ...devices["Desktop Chrome"],
    channel,
    viewport: { width: 1440, height: 900 },
  },
  webServer: [
    {
      command: "uv run python scripts/e2e_server.py",
      cwd: "../..",
      url: `http://localhost:${API_PORT}/api/health`,
      timeout: 300_000,
      reuseExistingServer: !process.env.CI,
      env: { E2E_API_PORT: String(API_PORT), E2E_WEB_ORIGIN: `http://localhost:${WEB_PORT}`, PYTHONUTF8: "1" },
    },
    {
      command: `npx next dev --port ${WEB_PORT}`,
      url: `http://localhost:${WEB_PORT}/login`,
      timeout: 180_000,
      reuseExistingServer: !process.env.CI,
      env: { NEXT_PUBLIC_API_URL: `http://localhost:${API_PORT}`, NEXT_DIST_DIR: ".next-e2e" },
    },
  ],
});
