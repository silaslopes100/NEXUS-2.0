import React from 'react';
import { Link, Outlet } from 'react-router-dom';
import { ArrowLeft, Layers } from 'lucide-react';
import { useAuthStore } from '@/stores/authStore';

/**
 * Editor do AVA para professores: só o professor do tipo EAD (e o admin, para conferir).
 * O backend aplica a mesma regra em /ava/admin (require_editor_ava).
 */
export const RequireProfessorEad: React.FC<{ children?: React.ReactNode }> = ({ children }) => {
  const { user, getDashboardPath } = useAuthStore();
  const ehAdmin = (user?.perfil?.nome || '').toLowerCase() === 'admin';
  const liberado = ehAdmin || user?.professor_tipo === 'ead';

  if (!liberado) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center p-6">
        <div className="w-full max-w-md rounded-2xl border border-slate-800 bg-slate-900/80 p-8 text-center shadow-2xl">
          <span className="mx-auto mb-5 flex h-14 w-14 items-center justify-center rounded-2xl bg-nexus-yellow/15 text-nexus-yellow">
            <Layers className="h-7 w-7" />
          </span>
          <h2 className="text-2xl font-bold text-white">Editor de Cursos AVA</h2>
          <p className="mt-2 text-sm leading-relaxed text-slate-400">
            A edição do conteúdo do AVA é exclusiva para professores EAD. Para consultar o material, use o{' '}
            <strong className="text-slate-200">Material de Apoio</strong>.
          </p>
          <Link to={getDashboardPath()}
            className="mt-6 inline-flex w-full items-center justify-center gap-2 rounded-xl border border-slate-700 bg-slate-800 px-4 py-2.5 text-sm font-semibold text-white hover:bg-slate-700">
            <ArrowLeft className="h-4 w-4" /> Voltar ao início
          </Link>
        </div>
      </div>
    );
  }

  return children ? <>{children}</> : <Outlet />;
};
