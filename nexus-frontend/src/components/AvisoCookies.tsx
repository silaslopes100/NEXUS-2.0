import React from 'react';
import { Link } from 'react-router-dom';
import { Cookie } from 'lucide-react';
import { useConsentimentoStore } from '@/stores/consentimentoStore';

const botao = 'min-h-11 flex-1 rounded-full bg-slate-100 px-4 py-2.5 text-sm font-semibold text-slate-950 transition-colors hover:bg-slate-300';

/** Pedido de consentimento (LGPD) das páginas públicas. Some depois da escolha; o rodapé permite revê-la. */
export const AvisoCookies: React.FC = () => {
  const { escolha, definir } = useConsentimentoStore();
  if (escolha) return null;
  return (
    <section aria-label="Aviso de cookies"
      style={{ bottom: 'calc(0.75rem + env(safe-area-inset-bottom, 0px))' }}
      className="fixed inset-x-3 z-40 rounded-3xl border border-slate-700 bg-slate-900 p-5 shadow-2xl sm:left-auto sm:right-4 sm:w-96">
      <h2 className="flex items-center gap-2 text-base font-semibold text-white">
        <Cookie size={18} className="shrink-0 text-nexus-yellow" aria-hidden="true" /> Cookies e privacidade
      </h2>
      <p className="mt-2 text-sm leading-relaxed text-slate-300">
        Guardamos no seu navegador só o necessário para o site funcionar. Com a sua permissão, vídeos do YouTube e do Vimeo
        tocam aqui na página e podem usar cookies próprios. Você decide, conforme a LGPD.{' '}
        <Link to="/privacidade" className="font-semibold text-white underline underline-offset-4">Política de Privacidade</Link>
      </p>
      <div className="mt-4 flex gap-2">
        <button type="button" onClick={() => definir('necessarios')} className={botao}>Só necessários</button>
        <button type="button" onClick={() => definir('todos')} className={botao}>Aceitar</button>
      </div>
    </section>
  );
};
