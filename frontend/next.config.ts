import type { NextConfig } from "next";
import "./src/lib/config";

const config: NextConfig = {
  distDir: process.env.SEMESTERFLOW_E2E === "1" ? ".next-e2e" : ".next",
  async rewrites() {
    const port = process.env.SEMESTERFLOW_E2E === "1" ? 8100 : 8000;
    return [
      {
        source: "/api/v1/:path*",
        destination: `http://127.0.0.1:${port}/api/v1/:path*`,
      },
    ];
  },
  agentRules: false,
  experimental: { agentUpgrade: false },
  devIndicators: false,
  poweredByHeader: false,
};
export default config;
