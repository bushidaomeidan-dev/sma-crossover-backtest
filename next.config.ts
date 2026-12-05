import type { NextConfig } from "next";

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
};

export default nextConfig;
