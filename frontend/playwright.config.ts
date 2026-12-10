import { defineConfig, devices } from "@playwright/test";

// Runs against already-started local servers (backend :8000 with DEBUG, frontend :3000).
// Accounts come from `manage.py create_e2e_users` with E2E_PASSWORD exported in the environment.
export default defineConfig({
  testDir: "./tests/e2e",
  timeout: 30_000,
  retries: 0,
  workers: 1,
  reporter: [["list"], ["junit", { outputFile: "../evidence/frontend-e2e-junit.xml" }]],
  use: { baseURL: process.env.E2E_BASE_URL ?? "http://localhost:3000", trace: "retain-on-failure" },
  projects: [
    { name: "desktop-chromium", use: { ...devices["Desktop Chrome"] } },
    { name: "mobile-chromium", use: { ...devices["Pixel 7"] }, grepInvert: /@auth/ },
  ],
});
