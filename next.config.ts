import type { NextConfig } from "next";

const basePath = process.env.PAGES_BASE_PATH ?? "";

const nextConfig: NextConfig = {
  // GitHub Pages serves this repo under /sma-crossover-backtest/; the
  // deploy workflow sets PAGES_BASE_PATH so asset URLs resolve there.
  // Local dev/build leave it unset and serve from the root.
  ...(basePath ? { basePath, assetPrefix: basePath } : {}),
  // A static report. Cache Components and partial prefetching are not
  // supported with `output: "export"`.
  output: "export",
  cacheComponents: false,
  partialPrefetching: false,
  // The preview is opened at 127.0.0.1. Without this, Next blocks the
  // client scripts and the page cannot switch language or sample.
  allowedDevOrigins: ["127.0.0.1", "localhost"],
  devIndicators: false,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
