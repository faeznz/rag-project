import { defineConfig } from 'vite';

const backend = process.env.RAG_DEV_BACKEND || 'http://127.0.0.1:8000';

export default defineConfig({
  build: { assetsDir: 'ui' },
  server: {
    proxy: {
      '/api': backend,
      '/health': backend,
    },
  },
});
