import React from 'react';
import { corSerie, formatoInteiro } from './GraficoBarrasMensal';

export interface FatiaRosca {
  rotulo: string;
  valor: number;
  /** Texto à direita na legenda; padrão: o valor formatado. */
  detalhe?: string;
  /** Cor fixa (ex.: `rgb(244 63 94)` para um item ruim); padrão: a cor da série pela posição. */
  cor?: string;
}

interface Props {
  itens: FatiaRosca[];
  /** Descrição para leitores de tela. */
  titulo: string;
  /** Conteúdo no centro; padrão: o total. */
  centro?: React.ReactNode;
  rotuloCentro?: string;
  formatar?: (v: number) => string;
  vazio?: string;
}

const R = 80;
const TRACO = 18;
const C = 2 * Math.PI * R;
// Com ponta arredondada o traço avança TRACO/2 em cada lado: o espaço visível entre arcos fica em ~8.
const ESPACO = TRACO + 8;

/** Rosca segmentada com legenda em % (a legenda é também a alternativa em texto). */
export const Rosca: React.FC<Props> = ({ itens, titulo, centro, rotuloCentro, formatar = formatoInteiro, vazio = 'Sem dados no período.' }) => {
  const total = itens.reduce((s, i) => s + Math.max(0, i.valor), 0);
  if (!total) return <p className="py-10 text-center text-sm text-slate-500">{vazio}</p>;
  const visiveis = itens.filter((i) => i.valor > 0).length;
  const cor = (i: FatiaRosca, n: number) => i.cor || corSerie(n);
  let inicio = 0;

  return (
    <div className="flex flex-wrap items-center justify-center gap-6">
      <div className="relative w-44 shrink-0">
        <svg viewBox="0 0 200 200" className="w-full -rotate-90" role="img" aria-label={`${titulo}: ${itens.map((i) => `${i.rotulo} ${formatar(i.valor)}`).join(', ')}`}>
          <circle cx={100} cy={100} r={R} fill="none" stroke="currentColor" strokeWidth={TRACO} className="text-slate-800/60" />
          {itens.map((i, n) => {
            if (i.valor <= 0) return null;
            const tam = (i.valor / total) * C;
            const visivel = visiveis > 1 ? Math.max(tam - ESPACO, 0.01) : C;
            const el = (
              <circle
                key={i.rotulo} cx={100} cy={100} r={R} fill="none" strokeWidth={TRACO} strokeLinecap={visiveis > 1 ? 'round' : 'butt'}
                style={{ stroke: cor(i, n) }} strokeDasharray={`${visivel} ${C}`} strokeDashoffset={-(inicio + (visiveis > 1 ? ESPACO / 2 : 0))}
              />
            );
            inicio += tam;
            return el;
          })}
        </svg>
        <div className="absolute inset-0 grid place-items-center text-center">
          <div>
            <p className="text-3xl font-black tabular-nums tracking-tight text-white">{centro ?? formatar(total)}</p>
            {rotuloCentro && <p className="text-[11px] uppercase tracking-wide text-slate-500">{rotuloCentro}</p>}
          </div>
        </div>
      </div>
      <ul className="min-w-[11rem] flex-1 space-y-2 text-sm">
        {itens.map((i, n) => (
          <li key={i.rotulo} className="flex items-center justify-between gap-3">
            <span className="flex min-w-0 items-center gap-2">
              <span className="h-2.5 w-2.5 shrink-0 rounded-full" style={{ background: cor(i, n) }} />
              <span className="truncate font-semibold text-slate-200">{i.rotulo}</span>
            </span>
            <span className="shrink-0 text-right tabular-nums">
              <span className="font-bold text-white">{Math.round((Math.max(0, i.valor) / total) * 100)}%</span>
              <span className="ml-2 text-xs text-slate-500">{i.detalhe ?? formatar(i.valor)}</span>
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
};
