import React from 'react';
import { useSearchParams } from 'react-router-dom';
import { isoLocal } from '@/pages/dashboard/admin/formato';
import { Periodo } from '@/types/dashboards';
import { ChaveFiltro } from './PeriodoFiltros';

export const CHAVES_PERIODO = ['data_inicio', 'data_fim', 'mes', 'semestre', 'ano'] as const;
export const ATALHOS_PERIODO = [
  { rotulo: '30 dias', dias: 30 },
  { rotulo: '90 dias', dias: 90 },
  { rotulo: '12 meses', dias: 365 },
] as const;

const ultimoDia = (ano: number, mes: number) => new Date(ano, mes, 0).getDate();

/**
 * Converte os filtros de período da URL (data início/fim, mês, semestre, ano) em um intervalo fechado.
 * Sem filtro: últimos 30 dias (mesmo padrão do backend).
 */
export const resolverPeriodo = (f: Partial<Record<ChaveFiltro, string>>): Periodo & { padrao: boolean } => {
  const hoje = new Date();
  if (f.data_inicio || f.data_fim) {
    const fim = f.data_fim || isoLocal(hoje);
    const ini = f.data_inicio || isoLocal(new Date(new Date(`${fim}T00:00:00`).getTime() - 29 * 86400000));
    return { data_inicio: ini, data_fim: fim, padrao: false };
  }
  if (f.ano || f.mes || f.semestre) {
    const ano = Number(f.ano || hoje.getFullYear());
    let mi = 1; let mf = 12;
    if (f.mes) { mi = Number(f.mes); mf = mi; } else if (f.semestre) { mi = f.semestre === '2' ? 7 : 1; mf = mi + 5; }
    const p = (n: number) => String(n).padStart(2, '0');
    return { data_inicio: `${ano}-${p(mi)}-01`, data_fim: `${ano}-${p(mf)}-${p(ultimoDia(ano, mf))}`, padrao: false };
  }
  const ini = new Date(hoje); ini.setDate(hoje.getDate() - 29);
  return { data_inicio: isoLocal(ini), data_fim: isoLocal(hoje), padrao: true };
};

/** Botões 30 dias / 90 dias / 12 meses que gravam data_inicio/data_fim na URL. */
export const AtalhosPeriodo: React.FC = () => {
  const [params, setParams] = useSearchParams();
  const aplicar = (dias: number) => {
    const next = new URLSearchParams(params);
    CHAVES_PERIODO.forEach((k) => next.delete(k));
    const hoje = new Date();
    const inicio = new Date(hoje);
    inicio.setDate(hoje.getDate() - (dias - 1));
    next.set('data_inicio', isoLocal(inicio));
    next.set('data_fim', isoLocal(hoje));
    next.delete('page');
    setParams(next);
  };
  const ativo = (dias: number) => {
    if (!params.get('data_inicio') || !params.get('data_fim') || params.get('mes') || params.get('semestre') || params.get('ano')) return false;
    const inicio = new Date(); inicio.setDate(inicio.getDate() - (dias - 1));
    return params.get('data_inicio') === isoLocal(inicio) && params.get('data_fim') === isoLocal(new Date());
  };
  return (
    <div className="flex flex-wrap gap-2" role="group" aria-label="Atalhos de período">
      {ATALHOS_PERIODO.map((a) => (
        <button
          key={a.dias}
          type="button"
          onClick={() => aplicar(a.dias)}
          aria-pressed={ativo(a.dias)}
          className={`rounded-xl border px-3 py-1.5 text-xs font-semibold ${ativo(a.dias) ? 'border-nexus-yellow bg-nexus-yellow/10 text-nexus-yellow' : 'border-slate-700 text-slate-300 hover:bg-slate-800'}`}
        >
          {a.rotulo}
        </button>
      ))}
    </div>
  );
};
