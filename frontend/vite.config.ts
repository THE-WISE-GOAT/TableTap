import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";
import { VitePWA } from "vite-plugin-pwa";

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, ".", "");
  // Host ports published by docker-compose.yml (API 18001, Vite 15174). Inside
  // the frontend container Compose sets VITE_PROXY_TARGET=http://backend:8000.
  const apiBaseUrl = env.VITE_API_BASE_URL ?? (mode === "production" ? "" : "http://localhost:18001");
  const proxyTarget = env.VITE_PROXY_TARGET || "http://localhost:18001";

  return {
    plugins: [
      react(),
      VitePWA({
        registerType: "autoUpdate",
        includeAssets: ["icon.svg"],
        manifest: {
          name: "TableTap — Order & Pay",
          short_name: "TableTap",
          description: "Scan, order and pay at your table.",
          lang: "en",
          start_url: "/",
          display: "standalone",
          orientation: "portrait",
          background_color: "#ffffff",
          theme_color: "#c2410c",
          icons: [
            {
              src: "/icon.svg",
              sizes: "any",
              type: "image/svg+xml",
              purpose: "any",
            },
          ],
        },
        workbox: {
          globPatterns: ["**/*.{js,css,html,svg,woff2}"],
          // The app shell is precached, so a cold offline launch still renders
          // the menu routes; data comes from the IndexedDB cache in the app.
          navigateFallback: "index.html",
          navigateFallbackDenylist: [/^\/api/, /^\/payment\/(return|callback)/],
          cleanupOutdatedCaches: true,
          runtimeCaching: [
            {
              // The menu is the one thing that must survive a dropped Wi-Fi
              // link: serve the last good copy when the network stalls.
              urlPattern: ({ url }) =>
                url.pathname.startsWith("/api/public/r/") &&
                url.pathname.endsWith("/context"),
              handler: "NetworkFirst",
              options: {
                cacheName: "tabletap-menu",
                networkTimeoutSeconds: 3,
                expiration: { maxEntries: 20, maxAgeSeconds: 60 * 60 * 24 * 7 },
              },
            },
            {
              // Session snapshots keep the bill drawer readable while the link
              // drops; the page also mirrors them into IndexedDB.
              urlPattern: ({ url, request }) =>
                request.method === "GET" &&
                /^\/api\/public\/sessions\/[^/]+$/.test(url.pathname),
              handler: "NetworkFirst",
              options: {
                cacheName: "tabletap-sessions",
                networkTimeoutSeconds: 4,
                expiration: { maxEntries: 20, maxAgeSeconds: 60 * 60 * 24 },
              },
            },
            {
              // Data Saver skips images entirely; when enabled they are still
              // cached so a second view is free.
              urlPattern: ({ request }) => request.destination === "image",
              handler: "CacheFirst",
              options: {
                cacheName: "tabletap-images",
                expiration: { maxEntries: 120, maxAgeSeconds: 60 * 60 * 24 * 30 },
              },
            },
          ],
        },
        // Service workers stay off in `vite dev` (stale caches fight HMR).
        // Test offline behaviour with `npm run build && npm run preview`.
        devOptions: { enabled: false },
      }),
    ],
    server: {
      // Running Vite on the host uses the published host port; in Docker the
      // container keeps 5173 and Compose maps 15174 -> 5173 (--port 5173).
      port: 15174,
      proxy: {
        "/api": { target: proxyTarget, changeOrigin: true },
        "/media": { target: proxyTarget, changeOrigin: true },
      },
    },
    define: {
      __API_BASE_URL__: JSON.stringify(apiBaseUrl),
    },
  };
});
