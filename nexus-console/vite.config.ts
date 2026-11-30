import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import path from 'path';

// Em desenvolvimento a API roda em `uvicorn console.app:app --port 8010`; em produção a Vercel
// serve /api pela função Python do mesmo projeto (mesmo domínio: cookie de sessão httpOnly).
export default defineConfig({
  plugins: [react()],
  resolve: { alias: { '@': path.resolve(import.meta.dirname, './src') } },
  server: {
    port: 3100,
    proxy: { '/api': { target: 'http://127.0.0.1:8010', changeOrigin: false } },
  },
  test: { include: ['tests-web/**/*.test.{ts,tsx}'] },
});
