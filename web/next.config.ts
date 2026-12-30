import type { NextConfig } from "next";

// A folder of files: no server, so nothing to keep awake, patch or pay for.
const config: NextConfig = { output: "export", trailingSlash: true };

export default config;
