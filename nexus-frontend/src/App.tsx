import React from 'react';
import { BrowserRouter } from 'react-router-dom';
import { AppRoutes } from '@/routes/AppRoutes';
import { LicencaSuspensaPage } from '@/components/licenca/Licenca';
import { useInstalacaoStore } from '@/stores/instalacaoStore';

export const App: React.FC = () => {
  // Licença de uso suspensa: nenhuma tela da plataforma (nem o login) até a regularização.
  const suspensa = useInstalacaoStore((s) => s.config.licenca?.situacao === 'suspensa');
  if (suspensa) return <LicencaSuspensaPage />;
  return (
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  );
};
