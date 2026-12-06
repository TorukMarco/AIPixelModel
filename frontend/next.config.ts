import type { NextConfig } from "next";

// API calls stay on the same origin: app/api/[...path]/route.ts is the BFF that
// forwards /api/* to BACKEND_URL. No rewrite layer is needed (and it conflicted
// with POST bodies on some Next.js dev builds).
const nextConfig: NextConfig = {};

export default nextConfig;
