import React, { useEffect } from 'react';
import { createPortal } from 'react-dom';
import { Link } from 'react-router-dom';
import { ArrowDownRight, ArrowUpRight, ChevronRight, Loader2, Minus, RefreshCw, X } from 'lucide-react';

/** Peças visuais compartilhadas pelas dashboards de Polo, Escola, Professor e Aluno. */

/** Cartão base das dashboards: fundo cheio, cantos bem arredondados (sem o vidro `.glass`). */
export const cardCls = 'rounded-3xl border border-slate-800/70 bg-slate-900 p-6 shadow-sm';

/**
 * Fundos de cartão. `destaque` e `primaria` seguem as cores da marca da instalação (`nexus-yellow` e `blue`
 * são variáveis em tailwind.config.js). `text-[#fff]` em vez de `text-white`: no tema claro `white` vira escuro.
 */
export type Variante = 'neutro' | 'destaque' | 'primaria' | 'suave';
const fundoVariante: Record<Variante, string> = {
  neutro: 'border border-slate-800/70 bg-slate-900',
  destaque: 'bg-nexus-yellow text-ink',
  primaria: 'bg-blue-600 text-[#fff]',
  suave: 'border border-slate-800/70 bg-slate-950',
};
const colorida = (v: Variante) => v === 'destaque' || v === 'primaria';

type Tom = 'padrao' | 'bom' | 'alerta' | 'perigo';
const corTom: Record<Tom, string> = {
  padrao: 'text-nexus-yellow',
  bom: 'text-emerald-400',
  alerta: 'text-amber-300',
  perigo: 'text-rose-400',
};

/** Etiqueta em cápsula (cabeçalho dos cartões). */
export const Pilula: React.FC<{ children: React.ReactNode; variante?: Variante }> = ({ children, variante = 'neutro' }) => (
  <span className={`inline-flex items-center rounded-full px-3 py-1 text-[11px] font-bold uppercase tracking-wide ${
    variante === 'destaque' ? 'bg-ink/10' : variante === 'primaria' ? 'bg-[#fff]/20' : 'bg-slate-800 text-slate-300'}`}>
    {children}
  </span>
);

const fmtVariacao = (v: number, unidade: '%' | 'p.p.') =>
  `${v > 0 ? '+' : ''}${new Intl.NumberFormat('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 }).format(v)}${unidade === '%' ? '%' : ' p.p.'}`;

/** Pílula de tendência vs. período anterior. `null` = sem base de comparação. */
export const Variacao: React.FC<{ valor: number | null; unidade?: '%' | 'p.p.'; subirEhRuim?: boolean; variante?: Variante }> = ({
  valor, unidade = '%', subirEhRuim = false, variante = 'neutro',
}) => {
  if (valor === null) return <span className="text-xs opacity-70">sem base anterior</span>;
  const bom = subirEhRuim ? valor < 0 : valor > 0;
  const ruim = subirEhRuim ? valor > 0 : valor < 0;
  const Seta = valor > 0 ? ArrowUpRight : valor < 0 ? ArrowDownRight : Minus;
  const cor = colorida(variante)
    ? (variante === 'destaque' ? 'bg-ink/10' : 'bg-[#fff]/20')
    : bom ? 'bg-emerald-500/15 text-emerald-400' : ruim ? 'bg-rose-500/15 text-rose-400' : 'bg-slate-800 text-slate-400';
  return (
    <span className="inline-flex items-center gap-1.5 text-xs">
      <span className={`inline-flex items-center gap-0.5 rounded-full px-2.5 py-1 font-bold tabular-nums ${cor}`}>
        <Seta className="h-3.5 w-3.5" aria-hidden />{fmtVariacao(valor, unidade)}
      </span>
      <span className="opacity-70">vs. anterior</span>
    </span>
  );
};

interface StatCardProps {
  rotulo: string;
  valor: React.ReactNode;
  icone: React.ElementType;
  detalhe?: React.ReactNode;
  tom?: Tom;
  to?: string;
  onClick?: () => void;
  carregando?: boolean;
  variante?: Variante;
  /** Variação vs. período anterior (`undefined` = não mostra; `null` = sem base). */
  variacao?: number | null;
  unidadeVariacao?: '%' | 'p.p.';
  subirEhRuim?: boolean;
}

/** Cartão de indicador: pílula + número grande. Clicável quando recebe `to` (link) ou `onClick`. */
export const StatCard: React.FC<StatCardProps> = ({
  rotulo, valor, icone: Icone, detalhe, tom = 'padrao', to, onClick, carregando, variante = 'neutro',
  variacao, unidadeVariacao, subirEhRuim,
}) => {
  const cor = colorida(variante);
  const corpo = (
    <>
      <div className="flex items-start justify-between gap-2">
        <Pilula variante={variante}>{rotulo}</Pilula>
        <span className={`grid h-9 w-9 shrink-0 place-items-center rounded-full ${
          cor ? (variante === 'destaque' ? 'bg-ink text-nexus-yellow' : 'bg-[#fff]/20') : `bg-slate-950 ${corTom[tom]}`}`}>
          <Icone className="h-4 w-4" />
        </span>
      </div>
      <div className={`mt-auto pt-6 text-4xl font-black tabular-nums tracking-tight ${cor ? '' : 'text-white'}`}>{carregando ? '…' : valor}</div>
      {variacao !== undefined && !carregando && (
        <div className="mt-2"><Variacao valor={variacao} unidade={unidadeVariacao} subirEhRuim={subirEhRuim} variante={variante} /></div>
      )}
      {detalhe && !carregando && <div className={`mt-2 text-xs ${cor ? 'opacity-75' : 'text-slate-500'}`}>{detalhe}</div>}
    </>
  );
  const cls = `flex h-full flex-col rounded-3xl p-6 text-left shadow-sm transition-all ${fundoVariante[variante]}`;
  const interativo = `hover:-translate-y-0.5 hover:shadow-lg focus:outline-none focus-visible:ring-2 focus-visible:ring-nexus-yellow/60 ${cor ? '' : 'hover:border-nexus-yellow/40'}`;
  if (to) return <Link to={to} className={`${cls} ${interativo}`}>{corpo}</Link>;
  if (onClick) return <button type="button" onClick={onClick} className={`${cls} ${interativo} w-full`}>{corpo}</button>;
  return <div className={cls}>{corpo}</div>;
};

/** Número pequeno dentro de uma seção. */
export const Mini: React.FC<{ rotulo: string; valor: React.ReactNode; detalhe?: React.ReactNode; tom?: Tom }> = ({
  rotulo, valor, detalhe, tom,
}) => (
  <div className="rounded-2xl bg-slate-950/60 p-3">
    <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">{rotulo}</p>
    <p className={`mt-1 text-lg font-black tabular-nums ${tom && tom !== 'padrao' ? corTom[tom] : 'text-white'}`}>{valor}</p>
    {detalhe && <p className="text-[11px] text-slate-500">{detalhe}</p>}
  </div>
);

interface SecaoProps {
  icone: React.ElementType;
  titulo: string;
  subtitulo?: string;
  to?: string;
  acao?: string;
  extra?: React.ReactNode;
  className?: string;
  children: React.ReactNode;
}

/** Cartão de seção com cabeçalho (ícone + título + link/ação opcional). */
export const Secao: React.FC<SecaoProps> = ({ icone: Icone, titulo, subtitulo, to, acao, extra, className = '', children }) => (
  <section className={`${cardCls} h-full ${className}`}>
    <div className="mb-5 flex flex-wrap items-start justify-between gap-2">
      <div>
        <h2 className="flex items-center gap-2.5 text-lg font-bold text-white">
          <span className="grid h-8 w-8 place-items-center rounded-full bg-slate-950"><Icone className="h-4 w-4 text-nexus-yellow" /></span> {titulo}
        </h2>
        {subtitulo && <p className="mt-0.5 text-xs text-slate-500">{subtitulo}</p>}
      </div>
      <div className="flex items-center gap-2">
        {extra}
        {to && (
          <Link to={to} className="inline-flex items-center gap-0.5 rounded-full bg-slate-800 px-3 py-1 text-xs font-semibold text-slate-200 hover:bg-slate-700">
            {acao || 'Abrir'} <ChevronRight className="h-3.5 w-3.5" />
          </Link>
        )}
      </div>
    </div>
    {children}
  </section>
);

/** Barra de progresso 0–100. `marca` desenha uma linha de referência (ex.: frequência mínima). */
export const BarraProgresso: React.FC<{ valor: number | null | undefined; marca?: number; tom?: Tom; rotulo?: string }> = ({
  valor, marca, tom, rotulo,
}) => {
  const v = Math.max(0, Math.min(100, valor ?? 0));
  const cor = tom === 'perigo' ? 'bg-rose-500' : tom === 'alerta' ? 'bg-amber-400' : tom === 'bom' ? 'bg-emerald-500' : 'bg-nexus-yellow';
  return (
    <div className="relative h-2 w-full overflow-hidden rounded-full bg-slate-800" role="progressbar" aria-valuenow={Math.round(v)} aria-valuemin={0} aria-valuemax={100} aria-label={rotulo}>
      <div className={`h-full rounded-full ${cor}`} style={{ width: `${v}%` }} />
      {marca !== undefined && <div className="absolute inset-y-0 w-0.5 bg-slate-300/70" style={{ left: `${marca}%` }} title={`Mínimo: ${marca}%`} />}
    </div>
  );
};

/** Tom de uma frequência em relação ao mínimo exigido. */
export const tomFrequencia = (pct: number | null | undefined, minimo = 75): Tom =>
  pct === null || pct === undefined ? 'padrao' : pct < minimo ? 'perigo' : pct < minimo + 10 ? 'alerta' : 'bom';

export const Carregando: React.FC<{ texto?: string }> = ({ texto = 'Carregando...' }) => (
  <div className="flex items-center justify-center gap-2 py-10 text-sm text-slate-400"><Loader2 className="h-4 w-4 animate-spin text-nexus-yellow" /> {texto}</div>
);

export const Vazio: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <p className="rounded-xl border border-dashed border-slate-800 p-4 text-center text-sm text-slate-500">{children}</p>
);

export const Erro: React.FC<{ children?: React.ReactNode }> = ({ children = 'Não foi possível carregar estes dados.' }) => (
  <p className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-4 text-sm text-amber-200">{children}</p>
);

/** Faixa de título da dashboard. */
export const Banner: React.FC<{ titulo: string; subtitulo: string; onRecarregar?: () => void; carregando?: boolean; children?: React.ReactNode }> = ({
  titulo, subtitulo, onRecarregar, carregando, children,
}) => (
  <header className="flex flex-col justify-between gap-4 rounded-3xl border border-slate-800/70 bg-slate-900 p-6 shadow-sm sm:flex-row sm:items-center sm:p-8">
    <div className="min-w-0">
      <h1 className="text-3xl font-black tracking-tight text-white sm:text-4xl">{titulo}</h1>
      <p className="mt-1 max-w-2xl text-sm text-slate-400">{subtitulo}</p>
    </div>
    <div className="flex flex-wrap items-center gap-2">
      {children}
      {onRecarregar && (
        <button type="button" onClick={onRecarregar} title="Recarregar" aria-label="Recarregar" className="rounded-xl border border-slate-700 p-3 text-slate-300 hover:text-white">
          <RefreshCw size={18} className={carregando ? 'animate-spin' : ''} />
        </button>
      )}
    </div>
  </header>
);

/**
 * Modal simples (fecha com Esc ou clique fora).
 * Renderizado via portal no <body>: dentro de um cartão `.glass` (backdrop-filter) o `position: fixed`
 * ficaria preso ao cartão e o modal apareceria cortado.
 */
export const Modal: React.FC<{ titulo: React.ReactNode; onFechar: () => void; largura?: string; children: React.ReactNode }> = ({
  titulo, onFechar, largura = 'max-w-5xl', children,
}) => {
  useEffect(() => {
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape') onFechar(); };
    window.addEventListener('keydown', esc);
    return () => window.removeEventListener('keydown', esc);
  }, [onFechar]);
  useEffect(() => {
    const anterior = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    return () => { document.body.style.overflow = anterior; };
  }, []);
  return createPortal(
    <div className="fixed inset-0 z-[70] flex items-center justify-center bg-black/75 p-2 backdrop-blur-sm sm:p-6" role="presentation" onMouseDown={(e) => { if (e.target === e.currentTarget) onFechar(); }}>
      {/* Sem `.glass` de propósito: o `background:` dela zera o bg-slate-900 e deixa o painel translúcido,
          com a página aparecendo através do modal. */}
      <section role="dialog" aria-modal="true" className={`max-h-[94dvh] w-full ${largura} overflow-y-auto rounded-2xl border border-slate-700 bg-slate-900 shadow-2xl`}>
        <header className="sticky top-0 z-10 flex items-center justify-between gap-3 border-b border-slate-800 bg-slate-900 p-4 sm:p-5">
          <div className="min-w-0 text-lg font-extrabold text-white">{titulo}</div>
          <button type="button" aria-label="Fechar" onClick={onFechar} className="rounded-xl border border-slate-700 p-2 text-slate-400 hover:text-white"><X className="h-5 w-5" /></button>
        </header>
        <div className="p-4 sm:p-5">{children}</div>
      </section>
    </div>,
    document.body,
  );
};

/** Abas simples. */
export function Abas<T extends string>({ abas, ativa, onChange }: { abas: { id: T; rotulo: string; qtd?: number }[]; ativa: T; onChange: (id: T) => void }) {
  return (
    <div className="mb-4 flex gap-1 overflow-x-auto border-b border-slate-800" role="tablist">
      {abas.map((a) => (
        <button
          key={a.id}
          type="button"
          role="tab"
          aria-selected={ativa === a.id}
          onClick={() => onChange(a.id)}
          className={`whitespace-nowrap border-b-2 px-3 py-2 text-sm font-semibold ${ativa === a.id ? 'border-nexus-yellow text-white' : 'border-transparent text-slate-400 hover:text-white'}`}
        >
          {a.rotulo}{a.qtd !== undefined && <span className="ml-1.5 rounded-full bg-slate-800 px-1.5 text-[11px] text-slate-300">{a.qtd}</span>}
        </button>
      ))}
    </div>
  );
}

/** Classes de tabela compactas e roláveis no mobile. */
export const tabela = {
  wrap: 'overflow-x-auto rounded-xl border border-slate-800',
  table: 'w-full min-w-[640px] text-left text-sm',
  th: 'bg-slate-950/60 px-3 py-2 text-[11px] font-semibold uppercase tracking-wide text-slate-500',
  td: 'border-t border-slate-800 px-3 py-2 text-slate-200',
};
