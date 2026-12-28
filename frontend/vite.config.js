import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { apiProxyTarget, forwardApiKey } from "./devProxy.js";

const configuredDefault = "http://127.0.0.1:5000";
const target = apiProxyTarget() || configuredDefault;
const proxied = { target, changeOrigin: true, configure: forwardApiKey };

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/health": proxied,
      "/meta": proxied,
      "/stats": proxied,
      "/results": proxied,
      "/scan": proxied,
      "/research": proxied,
      "/watcher": proxied,
      "/attention": proxied,
    },
  },
});
