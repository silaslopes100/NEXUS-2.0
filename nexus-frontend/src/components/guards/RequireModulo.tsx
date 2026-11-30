import React from 'react';
import { Link } from 'react-router-dom';
import { PackageX } from 'lucide-react';
import type { Modulo } from '@/lib/modulos';
import { useAuthStore } from '@/stores/authStore';
import { useModuloAtivo } from '@/stores/instalacaoStore';

/** Tela mostrada ao abrir (por link ou URL digitada) uma área de módulo não contratado. */
export const RecursoIndisponivel: React.FC = () => {
  const { isAuthenticated, getDashboardPath } = useAuthStore();
  const destino = isAuthenticated ? getDashboardPath() : '/auth/login';
  return (
    <div className="flex min-h-[60vh] w-full items-center justify-center p-6">
      <div className="max-w-md rounded-2xl border border-slate-800 bg-slate-900/80 p-8 text-center">
        <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-slate-800 text-slate-300">
          <PackageX className="h-6 w-6" />
        </div>
        <h2 className="text-xl font-bold text-white">Recurso não disponível</h2>
        <p className="mt-2 text-sm text-slate-400">Este recurso não faz parte do plano desta plataforma.</p>
        <Link
          to={destino}
          className="mt-6 inline-flex rounded-xl border border-slate-700 bg-slate-800 px-4 py-2.5 text-sm font-semibold text-white hover:bg-slate-700"
        >
          Voltar ao início
        </Link>
      </div>
    </div>
  );
};

/** Guarda para rotas fora do layout autenticado (ex.: vitrine pública de matrícula EAD). */
export const RequireModulo: React.FC<{ modulo: Modulo; children: React.ReactNode }> = ({ modulo, children }) => {
  const ativo = useModuloAtivo(modulo);
  return ativo ? <>{children}</> : <RecursoIndisponivel />;
};
