import React from 'react';

export const Painel: React.FC<{ titulo: string; acao?: React.ReactNode; children: React.ReactNode; className?: string }> = ({
  titulo,
  acao,
  children,
  className = '',
}) => (
  <section className={`rounded-2xl border border-slate-800 bg-slate-900/80 p-4 ${className}`}>
    <header className="mb-3 flex items-center justify-between gap-2">
      <h2 className="text-xs font-bold uppercase tracking-wider text-slate-400">{titulo}</h2>
      {acao}
    </header>
    {children}
  </section>
);

export const botao =
  'inline-flex items-center justify-center gap-2 rounded-xl border border-slate-700 bg-slate-800 px-3 py-2 text-sm font-semibold text-white transition hover:bg-slate-700 disabled:cursor-not-allowed disabled:opacity-50';
export const botaoPrimario =
  'inline-flex items-center justify-center gap-2 rounded-xl bg-red-600 px-4 py-2 text-sm font-bold text-white transition hover:bg-red-500 disabled:cursor-not-allowed disabled:opacity-50';
export const campo =
  'w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white placeholder:text-slate-500 focus:border-sky-500 focus:outline-none';

export const formatarDuracao = (segundos: number) => {
  const h = Math.floor(segundos / 3600);
  const m = Math.floor((segundos % 3600) / 60);
  const s = segundos % 60;
  const p = (n: number) => String(n).padStart(2, '0');
  return h ? `${h}:${p(m)}:${p(s)}` : `${p(m)}:${p(s)}`;
};
