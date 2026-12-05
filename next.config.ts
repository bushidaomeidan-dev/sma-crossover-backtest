import type { NextConfig } from "next";

// GitHub Pages serves this project site at /sma-crossover-backtest/.
// Leave the prefix off unless GITHUB_PAGES=true, so `npm run dev` and a
// root `npm run build` stay the way the README describes.
const pagesBasePath =
  process.env.GITHUB_PAGES === "true" ? "/sma-crossover-backtest" : "";

const nextConfig: NextConfig = {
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
  ...(pagesBasePath
    ? {
        basePath: pagesBasePath,
        assetPrefix: pagesBasePath,
        trailingSlash: true,
      }
    : {}),
};

export default nextConfig;
