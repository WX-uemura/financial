/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // ブラウザからのリクエストを /api/* でバックエンドへプロキシ。
  // BACKEND_URL はサーバ側でのみ参照(docker-compose では http://backend:8000)。
  async rewrites() {
    const backend = process.env.BACKEND_URL || "http://localhost:8000";
    return [{ source: "/api/:path*", destination: `${backend}/api/:path*` }];
  },
};

export default nextConfig;
