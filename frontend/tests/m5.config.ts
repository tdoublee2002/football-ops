import { defineConfig } from "@playwright/test";
import { tmpdir } from "node:os";
export default defineConfig({
  testDir: ".",
  testMatch: "m5.browser.ts",
  workers: 1,
  retries: 0,
  timeout: 75000,
  outputDir: tmpdir() + "/football-m5-results",
  use: {
    channel: "chrome",
    baseURL: "http://127.0.0.1:4821",
    viewport: { width: 390, height: 844 },
    locale: "th-TH",
  },
});
