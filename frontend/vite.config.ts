import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { loadEnv } from "vite";
import { defineConfig } from "vitest/config";

// 開発時は /api と /sitemap.xml をローカルの FastAPI に流す（本番は Vercel の rewrites が担う）
export default defineConfig(({ mode }) => {
  const backend = loadEnv(mode, ".", "").BACKEND_URL ?? "http://127.0.0.1:8000";
  return {
    plugins: [react(), tailwindcss()],
    server: {
      proxy: {
        "/api": backend,
        "/sitemap.xml": backend,
      },
    },
    test: {
      include: ["tests/unit/**/*.test.ts"],
      environment: "node",
    },
  };
});
