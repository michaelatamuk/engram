import { defineConfig } from "vite";
import preact from "@preact/preset-vite";

// The build lands inside the Python package so the wheel ships it as data.
export default defineConfig({
  plugins: [preact()],
  build: {
    outDir: "../src/engram/interfaces/web/dist",
    emptyOutDir: true,
  },
  server: {
    proxy: {
      "/api": "http://127.0.0.1:7843",
    },
  },
});
