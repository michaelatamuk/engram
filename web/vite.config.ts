import { defineConfig } from "vite";
import preact from "@preact/preset-vite";
import { VitePWA } from "vite-plugin-pwa";

// The build lands inside the Python package so the wheel ships it as data.
export default defineConfig({
  plugins: [
    preact(),
    VitePWA({
      registerType: "prompt",
      injectRegister: false,
      includeAssets: ["icons/*.png"],
      manifest: {
        id: "/",
        name: "engram",
        short_name: "engram",
        description: "A private knowledge base: markdown in, cited answers out.",
        theme_color: "#F3EFE6",
        background_color: "#F3EFE6",
        display: "standalone",
        start_url: "/",
        scope: "/",
        categories: ["productivity", "notes"],
        shortcuts: [
          { name: "Search", url: "/search" },
          { name: "Capture", url: "/capture" },
          { name: "Digest", url: "/" },
        ],
        icons: [
          {
            src: "/icons/icon-192.png",
            sizes: "192x192",
            type: "image/png",
          },
          {
            src: "/icons/icon-512.png",
            sizes: "512x512",
            type: "image/png",
          },
          {
            src: "/icons/icon-maskable-512.png",
            sizes: "512x512",
            type: "image/png",
            purpose: "maskable",
          },
        ],
        share_target: {
          action: "/share",
          method: "POST",
          enctype: "multipart/form-data",
          params: {
            title: "title",
            text: "text",
            url: "url",
          },
        },
      } as never,
      workbox: {
        globPatterns: ["**/*.{js,css,html,png,svg,ico,woff2,webmanifest}"],
        navigateFallback: "/index.html",
        cleanupOutdatedCaches: true,
      },
    }),
  ],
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
