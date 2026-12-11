import React from 'react';
import { Link } from 'react-router-dom';
import { LogIn } from 'lucide-react';
import { NexusLogo } from '@/components/brand/NexusLogo';
import { ThemeToggle } from '@/components/theme/ThemeToggle';
import { useAuthStore } from '@/stores/authStore';
import { useMarca } from '@/stores/instalacaoStore';

const botaoEntrar =
  'inline-flex items-center gap-2 rounded-xl bg-nexus-yellow px-4 py-2 text-sm font-bold text-ink hover:bg-nexus-yellow-hover';

interface Props {
  /** Âncoras da própria página (ex.: Turmas, Sobre). */
  links?: { href: string; rotulo: string }[];
  /** Na página inicial o login está na própria página (#entrar). */
  entrarHref?: string;
}

/** Barra superior das páginas públicas (página inicial e matrícula EAD). */
export const CabecalhoPublico: React.FC<Props> = ({ links = [], entrarHref }) => {
  const { isAuthenticated, user } = useAuthStore();
  const marca = useMarca();
  return (
    <header className="sticky top-0 z-40 border-b border-slate-800/80 bg-slate-950/85 backdrop-blur">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-4 py-3">
        <Link to="/" className="flex items-center gap-2" aria-label={`${marca.nome_curto} — página inicial`}>
          <NexusLogo size="sm" className="!items-start [&>img]:h-7 sm:[&>img]:h-8" />
          <span className="hidden border-l border-slate-700 pl-2 text-[10px] font-bold uppercase tracking-widest text-nexus-yellow sm:block">EAD</span>
        </Link>
        <nav className="ml-auto hidden items-center gap-5 text-sm font-semibold text-slate-300 md:flex">
          {links.map((l) => <a key={l.href} href={l.href} className="hover:text-white">{l.rotulo}</a>)}
        </nav>
        {/* ml-auto no celular: lá o nav some e a chave ficaria solta no meio da barra. */}
        <ThemeToggle className="ml-auto md:ml-0" />
        {isAuthenticated && user?.aluno_ead ? (
          <Link to="/aluno/compras" className="rounded-xl bg-nexus-yellow px-4 py-2 text-sm font-bold text-ink hover:bg-nexus-yellow-hover">
            Minhas disciplinas
          </Link>
        ) : (
          entrarHref ? (
            <a href={entrarHref} className={botaoEntrar}><LogIn size={15} /> Entrar</a>
          ) : (
            <Link to="/inicio#entrar" className={botaoEntrar}><LogIn size={15} /> Entrar</Link>
          )
        )}
      </div>
    </header>
  );
};
