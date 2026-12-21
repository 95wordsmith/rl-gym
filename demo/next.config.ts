import type { NextConfig } from "next";

// A fully static site: every page is pre-rendered and all data is read in the browser from /public/data.
const config: NextConfig = {
  output: "export",
  reactStrictMode: true,
  poweredByHeader: false,
  images: { unoptimized: true },
  trailingSlash: true,
};

export default config;
