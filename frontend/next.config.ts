import type { NextConfig } from "next";

// Where the Django backend runs. The browser only ever talks to Next.js; API
// calls to /api/* are forwarded here, so frontend and API share one origin and
// the session cookie works (spec 06: same-origin). In staging/production the
// reverse proxy routes /api/* to Django instead.
const backendUrl = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";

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
