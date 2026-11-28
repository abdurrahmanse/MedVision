import withBundleAnalyzer from "@next/bundle-analyzer";
import { type NextConfig } from "next";

import { env } from "./env.mjs";

// Images served by the API itself (used when R2 is not configured) must be allowed by next/image
const apiUrl = new URL(env.NEXT_PUBLIC_API_URL)

const config: NextConfig = {
  reactStrictMode: true,
  // Disable standalone mode on Vercel to prevent .nft.json tracing errors
  output: process.env.VERCEL ? undefined : "standalone",
  logging: {
    fetches: {
      fullUrl: true,
    },
  },
  rewrites: async () => [
    { source: "/healthz", destination: "/api/health" },
    { source: "/api/healthz", destination: "/api/health" },
    { source: "/health", destination: "/api/health" },
    { source: "/ping", destination: "/api/health" },
  ],
  images: {
    // Uploaded files get unique names and never change, so keep optimized copies for a long time
    minimumCacheTTL: 60 * 60 * 24 * 31,
    // Next.js blocks optimizing images from local addresses; allow it only when the API itself is local
    dangerouslyAllowLocalIP: ["localhost", "127.0.0.1"].includes(apiUrl.hostname),
    remotePatterns: [
      {
        protocol: apiUrl.protocol === "https:" ? "https" : "http",
        hostname: apiUrl.hostname,
        pathname: "/storage/uploads/**",
      },
      {
        protocol: "https",
        hostname: "*.r2.dev",
      },
      {
        protocol: "https",
        hostname: "*.cloudflarestorage.com",
      },
      {
        protocol: "http",
        hostname: "localhost",
      }
    ],
  },
}

export default env.ANALYZE ? withBundleAnalyzer({ enabled: env.ANALYZE })(config) : config
