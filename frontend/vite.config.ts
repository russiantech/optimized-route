import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  return {
    plugins: [react()],
    // In development, forward /api to Django so no CORS setup is needed locally.
    // (When VITE_API_URL is set the browser calls that address directly.)
    server: { proxy: { "/api": env.DEV_API_PROXY || "http://127.0.0.1:8000" } },
  };
});
