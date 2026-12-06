import type { NextConfig } from "next";

// Same-origin API by default: the browser talks only to Next.js, which proxies
// /api/* to the FastAPI backend. This keeps the HttpOnly demo cookie working
// without exposing the backend publicly or relaxing CORS.
const backendUrl = (process.env.BACKEND_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");

const nextConfig: NextConfig = {
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: `${backendUrl}/api/:path*`,
      },
    ];
  },
};

export default nextConfig;
