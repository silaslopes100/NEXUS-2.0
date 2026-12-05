import React from 'react';
import ReactDOM from 'react-dom/client';
import { App } from '@/App';
import '@/index.css';
// Aplica tema e cores da marca (do cache) antes do primeiro render.
import '@/stores/themeStore';
import { useInstalacaoStore } from '@/stores/instalacaoStore';
import { entregarResultadoDoPopup } from '@/features/ao_vivo/conexaoYoutube';

const montar = () => {
  // Marca, tema e módulos da instalação: atualiza em segundo plano, sem bloquear a abertura.
  void useInstalacaoStore.getState().carregar();

  ReactDOM.createRoot(document.getElementById('root')!).render(
    <React.StrictMode>
      <App />
    </React.StrictMode>
  );
};

// Popup da conexão do YouTube: entrega o resultado à aba do NEXUS e fecha, sem montar o app.
void entregarResultadoDoPopup().then((entregue) => {
  if (!entregue) montar();
});

// App instalável (PWA): service worker só em produção (em dev atrapalharia o recarregamento do Vite).
if (import.meta.env.PROD && 'serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js').catch(() => undefined);
  });
}
