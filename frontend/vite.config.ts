// SPDX-License-Identifier: Apache-2.0
// Copyright 2026 Universität Osnabrück (virtUOS)
import { defineConfig, type Plugin } from "vitest/config";
import react from "@vitejs/plugin-react";
import { isPublicPath } from "./src/lib/publicPath";

/** Serve the public bundle (`public.html`) for the participant-facing paths
 *  `/e/…`, `/r/…`, `/f/…`, `/o/…`, `/vorschau/…`, `/embed`, `/datenschutz`, `/barrierefreiheit` (query
 *  kept), in dev and in preview; in production Caddy does the same. */
function publicRewrite(): Plugin {
  const rewrite = (req: { url?: string }, _res: unknown, next: () => void) => {
    if (req.url && isPublicPath(req.url)) {
      req.url = "/public.html" + (req.url.includes("?") ? req.url.slice(req.url.indexOf("?")) : "");
    }
    next();
  };
  return {
    name: "ticketbar-public-rewrite",
    configureServer(server) {
      server.middlewares.use(rewrite);
    },
    configurePreviewServer(server) {
      server.middlewares.use(rewrite);
    },
  };
}

// https://vitejs.dev/config/
export default defineConfig({
  plugins: [react(), publicRewrite()],
  build: {
    manifest: true,
    rolldownOptions: {
      input: { main: "index.html", public: "public.html" },
    },
  },
  test: {
    include: ["src/**/*.test.ts"],
  },
  server: {
    host: "0.0.0.0",
    port: 5181,
    // Required so file changes are picked up inside the Docker container.
    watch: {
      usePolling: true,
    },
  },
});
