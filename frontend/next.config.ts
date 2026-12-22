import type { NextConfig } from "next";
import "./src/lib/config";

const config: NextConfig = {
  distDir: process.env.SEMESTERFLOW_E2E === "1" ? ".next-e2e" : ".next",
  agentRules: false,
  experimental: { agentUpgrade: false },
  devIndicators: false,
  poweredByHeader: false,
};
export default config;
