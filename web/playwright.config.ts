import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1,
  timeout: 30_000,
  use: {
    baseURL: "http://127.0.0.1:7855",
    trace: "retain-on-failure",
  },
  projects: [{ name: "desktop", use: { ...devices["Desktop Chrome"] } }],
  webServer: {
    command: "python ../scripts/e2e_server.py",
    url: "http://127.0.0.1:7855/api/stats",
    reuseExistingServer: true,
    timeout: 60_000,
  },
});
