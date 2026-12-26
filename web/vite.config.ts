import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const app = { target: "http://127.0.0.1:8030", headers: { "sec-fetch-site": "same-origin" } };

export default defineConfig({
  base: "./",
  plugins: [react()],
  server: { proxy: { "/api": app, "/shop": app } },
});
