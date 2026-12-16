import React, { useEffect, useRef } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, X } from 'lucide-react';
import { FormularioLogin } from '@/features/auth/components/FormularioLogin';
import { useAuthStore } from '@/stores/authStore';

interface Props {
  onFechar: () => void;
  /** A página tem a seção de turmas (#turmas) para onde o convite de matrícula leva. */
  temTurmas: boolean;
}

/** Login sobre a página inicial: centralizado no computador, preso à borda de baixo no celular. */
export const LoginPopup: React.FC<Props> = ({ onFechar, temTurmas }) => {
  const usuario = useAuthStore((s) => (s.isAuthenticated ? s.user : null));
  const painel = useAuthStore((s) => s.getDashboardPath());
  const dialogo = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const focoAnterior = document.activeElement as HTMLElement | null;
    const rolagem = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    dialogo.current?.focus();
    return () => {
      document.body.style.overflow = rolagem;
      focoAnterior?.focus?.({ preventScroll: true });
    };
  }, []);

  const aoTeclar = (e: React.KeyboardEvent) => {
    if (e.key === 'Escape') onFechar();
    if (e.key !== 'Tab') return;
    // Mantém o Tab dentro do pop-up.
    const itens = dialogo.current?.querySelectorAll<HTMLElement>('a[href], button:not([disabled]):not([tabindex="-1"]), input:not([disabled])');
    if (!itens?.length) return;
    const primeiro = itens[0];
    const ultimo = itens[itens.length - 1];
    const atual = document.activeElement;
    if (e.shiftKey && (atual === primeiro || atual === dialogo.current)) { e.preventDefault(); ultimo.focus(); }
    else if (!e.shiftKey && atual === ultimo) { e.preventDefault(); primeiro.focus(); }
  };

  return (
    // Sem animação nem desfoque aqui: em um elemento pai, eles desligam o backdrop-filter do .auth-glass.
    <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/60 sm:items-center sm:p-4"
      onMouseDown={(e) => { if (e.target === e.currentTarget) onFechar(); }}>
      <div ref={dialogo} role="dialog" aria-modal="true" aria-labelledby="login-titulo" tabIndex={-1} onKeyDown={aoTeclar}
        className="max-h-[94dvh] w-full max-w-md space-y-2 overflow-y-auto overscroll-contain p-2 pb-safe-4 outline-none sm:p-0">
        <div className="auth-glass relative rounded-[1.75rem] p-5 sm:p-8">
          <button type="button" onClick={onFechar} aria-label="Fechar"
            className="absolute right-3 top-3 flex h-11 w-11 items-center justify-center rounded-full text-slate-400 transition-colors hover:bg-slate-800 hover:text-white">
            <X size={20} />
          </button>
          <h2 id="login-titulo" className="pr-12 font-display text-2xl font-medium tracking-tight text-white">
            {usuario ? `Olá, ${usuario.nome.split(' ')[0]}!` : 'Já é aluno ou colaborador?'}
          </h2>
          <p className="mb-6 mt-1 text-sm text-slate-400">{usuario ? 'Você já está conectado.' : 'Entre na sua conta.'}</p>
          {usuario ? (
            <Link to={painel} className="flex min-h-12 w-full items-center justify-center gap-2 rounded-full bg-nexus-yellow px-5 text-sm font-bold text-ink hover:bg-nexus-yellow-hover">
              Ir para o painel <ArrowRight size={16} />
            </Link>
          ) : <FormularioLogin />}
        </div>
        {/* Âncora nativa: troca o #entrar por #turmas, o que fecha o pop-up e rola até as turmas. */}
        {!usuario && temTurmas && (
          <a href="#turmas" className="group flex items-center justify-between gap-4 rounded-[1.75rem] border border-on-accent/10 bg-ink p-5 text-on-accent sm:px-8">
            <span>
              <span className="block text-sm text-on-accent/60">Ainda não é aluno?</span>
              <span className="mt-0.5 block text-lg font-medium">Quero me matricular no EAD</span>
            </span>
            <ArrowRight className="h-5 w-5 shrink-0 transition-transform group-hover:translate-x-1" aria-hidden="true" />
          </a>
        )}
      </div>
    </div>
  );
};
