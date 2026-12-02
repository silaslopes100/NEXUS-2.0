import React from 'react';
import { Vazio } from './DashboardUI';

export interface ItemDistribuicao {
  rotulo: string;
  valor: number;
  /** Texto à direita (ex.: "R$ 1.200,00 · 12 pedidos"); padrão: o próprio valor. */
  detalhe?: string;
  tom?: 'padrao' | 'alerta' | 'perigo' | 'bom';
}

const cor = { padrao: 'bg-nexus-yellow', alerta: 'bg-amber-400', perigo: 'bg-rose-500', bom: 'bg-emerald-500' };

/** Barras horizontais proporcionais ao maior valor (distribuições e rankings curtos). */
export const Distribuicao: React.FC<{ itens: ItemDistribuicao[]; vazio?: string; formatar?: (v: number) => string }> = ({
  itens, vazio = 'Sem dados no período.', formatar = (v) => new Intl.NumberFormat('pt-BR').format(v),
}) => {
  if (!itens.length || itens.every((i) => !i.valor)) return <Vazio>{vazio}</Vazio>;
  const max = Math.max(...itens.map((i) => i.valor), 1);
  return (
    <ul className="space-y-2.5">
      {itens.map((i) => (
        <li key={i.rotulo}>
          <div className="mb-1 flex items-baseline justify-between gap-2 text-xs">
            <span className="truncate text-slate-200">{i.rotulo}</span>
            <span className="shrink-0 font-semibold text-white">{i.detalhe ?? formatar(i.valor)}</span>
          </div>
          <div className="h-2 overflow-hidden rounded-full bg-slate-800">
            <div className={`h-full rounded-full ${cor[i.tom || 'padrao']}`} style={{ width: `${Math.max((i.valor / max) * 100, i.valor ? 2 : 0)}%` }} />
          </div>
        </li>
      ))}
    </ul>
  );
};
