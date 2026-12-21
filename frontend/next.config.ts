import type { NextConfig } from "next";
import "./src/lib/config";

const config: NextConfig = {
  agentRules: false,
  experimental: { agentUpgrade: false },
  devIndicators: false,
  poweredByHeader: false,
};
export default config;
