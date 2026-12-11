import type { NextConfig } from "next";

const config: NextConfig = {
  reactStrictMode: true,
  // The end-to-end tests run their own dev server next to a normal one; each needs its own build directory.
  distDir: process.env.NEXT_DIST_DIR ?? ".next",
  // Small self-contained server bundle for the Docker image.
  output: "standalone",
  poweredByHeader: false,
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Referrer-Policy", value: "same-origin" },
        ],
      },
    ];
  },
};

export default config;
