import { defineConfig } from "@playwright/test";

// e2e tests open the real app in chrome and click around like a user
export default defineConfig({
  testDir: "./e2e",
  use: {
    baseURL: "http://localhost:5173",
    screenshot: "only-on-failure",
    // no fade animations while testing, axe can scan a color in the middle of a fade
    reducedMotion: "reduce",
  },
  projects: [
    // all the normal tests at desktop size
    // (chrome that is already installed, no extra download)
    {
      name: "desktop",
      testIgnore: /phone\.spec\.js/,
      use: { channel: "chrome" },
    },
    // same tests in webkit (the engine safari uses), run with: npm run e2e:safari
    {
      name: "safari",
      testIgnore: /phone\.spec\.js/,
      use: { browserName: "webkit" },
    },
    // the phone tests at the size of a small phone
    {
      name: "phone",
      testMatch: /phone\.spec\.js/,
      use: { channel: "chrome", viewport: { width: 375, height: 812 } },
    },
  ],
  // start the vite dev server for us (or reuse it if it is already running)
  webServer: {
    command: "npm run dev",
    url: "http://localhost:5173",
    reuseExistingServer: true,
  },
});
