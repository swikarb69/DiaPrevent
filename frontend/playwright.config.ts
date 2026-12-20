import { existsSync } from "node:fs";
import { defineConfig, devices } from "@playwright/test";

// Ensure localhost/127.0.0.1 probes and Chromium requests bypass any parent IDE HTTP proxy.
delete process.env.http_proxy;
delete process.env.https_proxy;
delete process.env.HTTP_PROXY;
delete process.env.HTTPS_PROXY;
process.env.NO_PROXY = "127.0.0.1,localhost";

function resolveBrowserChannel(): "chrome" | "msedge" | undefined {
  if (process.env.CI) {
    return undefined;
  }
  if (existsSync("C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe")) {
    return "chrome";
  }
  if (existsSync("C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe")) {
    return "msedge";
  }
  return undefined;
}

const channel = resolveBrowserChannel();
const externalBaseUrl = process.env.PLAYWRIGHT_BASE_URL?.trim();

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1,
  retries: 0,
  timeout: 45_000,
  expect: {
    timeout: 10_000,
  },
  reporter: [["list"]],
  use: {
    baseURL: externalBaseUrl || "http://127.0.0.1:5174",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [
    {
      name: "chromium-desktop",
      use: {
        ...devices["Desktop Chrome"],
        channel,
        viewport: { width: 1280, height: 800 },
      },
    },
    {
      name: "chromium-mobile",
      use: {
        ...devices["Pixel 7"],
        channel,
        viewport: { width: 390, height: 844 },
      },
    },
  ],
  webServer: externalBaseUrl
    ? undefined
    : [
        {
          command: "..\\.venv\\Scripts\\python.exe ..\\scripts\\run_e2e_backend.py",
          url: "http://127.0.0.1:8011/health/ready",
          timeout: 60_000,
          reuseExistingServer: false,
          env: {
            E2E_BACKEND_PORT: "8011",
            E2E_FRONTEND_PORT: "5174",
          },
        },
        {
          command: "npm run dev -- --host 127.0.0.1 --port 5174 --strictPort",
          url: "http://127.0.0.1:5174/",
          timeout: 60_000,
          reuseExistingServer: false,
          env: {
            VITE_PROXY_TARGET: "http://127.0.0.1:8011",
          },
        },
      ],
});
