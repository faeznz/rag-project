import { defineConfig } from 'vite';
import tailwindcss from '@tailwindcss/vite';
import { fileURLToPath } from 'node:url';

const backend = process.env.RAG_DEV_BACKEND || 'http://127.0.0.1:8000';

export default defineConfig({
  esbuild: { jsx: 'automatic' },
  plugins: [tailwindcss()],
  resolve: { alias: { '@': fileURLToPath(new URL('.', import.meta.url)) } },
  build: { assetsDir: 'ui' },
  server: {
    proxy: {
      '/api': backend,
      '/health': backend,
    },
  },
});
