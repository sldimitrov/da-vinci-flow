import type { NextConfig } from "next";

// Where the Django backend runs. The browser only ever talks to Next.js; API
// calls to /api/* are forwarded here, so frontend and API share one origin and
// the session cookie works (spec 06: same-origin). In staging/production the
// reverse proxy routes /api/* to Django instead.
// Read at build time: the Docker image bakes in the value given at build.
const backendUrl = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";

const nextConfig: NextConfig = {
  // `next build` also writes a self-contained server (.next/standalone) with
  // only the files it needs; the Docker image runs that (spec 16 §8).
  output: "standalone",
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
