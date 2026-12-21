import react from "@vitejs/plugin-react";
import { createLogger } from "vite";
import { defineConfig } from "vitest/config";

const logger = createLogger();
const reportError = logger.error;
logger.error = (message, options) => {
  // Vite includes the complete request URL and stack in proxy failures.
  if (message.includes("http proxy error:")) {
    reportError("api_proxy_failure: local API request failed", {
      timestamp: true,
    });
    return;
  }
  reportError(message, options);
};

export default defineConfig({
  customLogger: logger,
  plugins: [react()],
  server: { host: "127.0.0.1", proxy: { "/api": "http://127.0.0.1:8000" } },
  test: { environment: "jsdom" },
});
