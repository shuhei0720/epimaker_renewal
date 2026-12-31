import { defineConfig, devices } from "@playwright/test";
import { CLAUDE_STUB_PORT, E2E_PORT, MAIL_SINK_HTTP_PORT, MAIL_SINK_SMTP_PORT } from "./ports.ts";

const BASE_URL = `http://127.0.0.1:${E2E_PORT}`;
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
      env: { MAIL_SINK_SMTP_PORT, MAIL_SINK_HTTP_PORT },
      url: `http://127.0.0.1:${MAIL_SINK_HTTP_PORT}/health`,
      reuseExistingServer: false,
    },
    {
      command: `${python} support/claude_stub.py`,
      env: { CLAUDE_STUB_PORT },
      url: `http://127.0.0.1:${CLAUDE_STUB_PORT}/health`,
      reuseExistingServer: false,
    },
    {
      command: "bash support/start_backend.sh",
      env: { E2E_PORT, MAIL_SINK_SMTP_PORT, CLAUDE_STUB_PORT },
      url: `${BASE_URL}/api/health`,
      reuseExistingServer: false,
      timeout: 180_000,
    },
  ],
});
