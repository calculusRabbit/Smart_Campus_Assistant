import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  // unit tests sit next to the code, the e2e folder is only for playwright
  test: {
    include: ["src/**/*.test.js"],
  },
});
