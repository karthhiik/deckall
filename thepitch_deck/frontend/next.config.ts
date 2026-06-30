import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  images: {
    remotePatterns: [
      { protocol: "https", hostname: "**.barise.in" },
      { protocol: "https", hostname: "**.blob.core.windows.net" },
      { protocol: "http", hostname: "localhost" },
    ],
  },
  async rewrites() {
    return [
      {
        source: "/api/v4/:path*",
        destination: `${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8003"}/api/v4/:path*`,
      },
    ];
  },
};

export default nextConfig;
