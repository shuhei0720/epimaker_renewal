import { defineConfig, devices } from "@playwright/test";

const PORT = process.env.E2E_PORT ?? "8010";
const BASE_URL = `http://127.0.0.1:${PORT}`;
const python = "uv run --project ../backend python";

// E2E は、メール受け取り役・Claude 役・FastAPI（APIと画面を配信）の3つを起動して行う。
// 外部のサービスには一切つながない
export default defineConfig({
  testDir: "./tests",
  outputDir: "./test-results",
  fullyParallel: true,
  workers: 3,
  retries: 0,
  forbidOnly: !!process.env.CI,
  reporter: [["list"]],
  timeout: 30_000,
  expect: { timeout: 7_000 },
  use: {
    baseURL: BASE_URL,
    locale: "ja-JP",
    timezoneId: "Asia/Tokyo",
    trace: "off",
    serviceWorkers: "allow",
  },
  projects: [
    { name: "setup", testMatch: /.*\.setup\.ts/ },
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
      dependencies: ["setup"],
      testIgnore: /mobile\.spec\.ts/,
    },
    {
      name: "mobile",
      use: { ...devices["Pixel 7"] },
      dependencies: ["setup"],
      testMatch: /mobile\.spec\.ts/,
    },
  ],
  webServer: [
    {
      command: `${python} support/mail_sink.py`,
      url: "http://127.0.0.1:8026/health",
      reuseExistingServer: false,
    },
    {
      command: `${python} support/claude_stub.py`,
      url: "http://127.0.0.1:8027/health",
      reuseExistingServer: false,
    },
    {
      command: "bash support/start_backend.sh",
      url: `${BASE_URL}/api/health`,
      reuseExistingServer: false,
      timeout: 180_000,
    },
  ],
});
