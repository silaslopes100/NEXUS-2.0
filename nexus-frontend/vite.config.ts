import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';
import path from 'path';
import { marcaDaInstalacao } from './vite-plugin-marca';

// https://vitejs.dev/config/
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '');
  return {
  plugins: [react(), marcaDaInstalacao(env.VITE_API_BASE_URL, env.MARCA_OBRIGATORIA === '1')],
  resolve: {
    alias: {
      '@': path.resolve(import.meta.dirname, './src'),
    },
  },
  server: {
    port: 3000,
    proxy: {
      '/instalacao': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/auth': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/admin': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
        bypass: (req) => {
          if (req.headers.accept?.includes('text/html')) {
            return '/index.html';
          }
          return undefined;
        },
      },
      '/polos': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/escolas': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/usuarios-vinculaveis': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/unidades': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/professores': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/alunos': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/cursos-disciplinas': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/turmas': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/ead': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/notas-historico': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/presencas': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/aulas': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/licencas': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/financeiro': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/landing': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/cupons': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/pedidos-livros': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/transferencias': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      '/chat': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
        // /chat também é rota do SPA: navegação (text/html) fica no Vite.
        bypass: (req) => {
          if (req.headers.accept?.includes('text/html')) {
            return '/index.html';
          }
          return undefined;
        },
      },
      '/comunicacao': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      // API das aulas ao vivo (as telas do SPA ficam em /professor/ao-vivo e /aluno/ao-vivo).
      '/ao-vivo': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
      // API do AVA (as telas do SPA ficam em /admin/ava e /aluno/ava, fora deste prefixo).
      '/ava': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: true,
      },
    },
  },
};
});
