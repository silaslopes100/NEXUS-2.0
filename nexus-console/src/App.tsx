import React from 'react';
import { Link, NavLink, Navigate, Route, Routes } from 'react-router-dom';
import { Building2, Loader2, LogOut, RefreshCw, ScrollText, ShieldCheck } from 'lucide-react';
import { useSessao } from '@/sessao';
import { LoginPagina } from '@/paginas/LoginPagina';
import { ClientesPagina } from '@/paginas/ClientesPagina';
import { NovoClientePagina } from '@/paginas/NovoClientePagina';
import { ClientePagina } from '@/paginas/ClientePagina';
import { AuditoriaPagina } from '@/paginas/AuditoriaPagina';
import { AtualizacoesPagina } from '@/paginas/AtualizacoesPagina';

const itemMenu = ({ isActive }: { isActive: boolean }) =>
  `flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium ${isActive ? 'bg-slate-800 text-white' : 'text-slate-400 hover:text-white'}`;

export const App: React.FC = () => {
  const { operador, carregando, sair } = useSessao();

  if (carregando) {
    return (
      <div className="flex min-h-screen items-center justify-center text-slate-400">
        <Loader2 className="h-6 w-6 animate-spin" />
      </div>
    );
  }
  if (!operador) return <LoginPagina />;

  return (
    <div className="min-h-screen">
      <header className="border-b border-slate-800 bg-slate-950/90">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <Link to="/" className="flex items-center gap-2 font-bold text-white">
            <ShieldCheck className="h-5 w-5 text-indigo-400" /> NEXUS Console
          </Link>
          <nav className="flex items-center gap-1">
            <NavLink to="/" end className={itemMenu}><Building2 className="h-4 w-4" /> Clientes</NavLink>
            <NavLink to="/atualizacoes" className={itemMenu}><RefreshCw className="h-4 w-4" /> Atualizações</NavLink>
            <NavLink to="/auditoria" className={itemMenu}><ScrollText className="h-4 w-4" /> Auditoria</NavLink>
          </nav>
          <div className="flex items-center gap-3 text-sm text-slate-400">
            <span className="hidden sm:inline">{operador.nome}</span>
            <button type="button" onClick={() => void sair()} className="botao-secundario !px-3 !py-1.5" title="Sair">
              <LogOut className="h-4 w-4" /> Sair
            </button>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-4 py-6">
        <Routes>
          <Route path="/" element={<ClientesPagina />} />
          <Route path="/clientes/novo" element={<NovoClientePagina />} />
          <Route path="/clientes/:clienteId/*" element={<ClientePagina />} />
          <Route path="/atualizacoes" element={<AtualizacoesPagina />} />
          <Route path="/auditoria" element={<AuditoriaPagina />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </div>
  );
};
