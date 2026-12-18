import React, { useEffect, useMemo, useState } from 'react';
import { CalendarDays, ChevronLeft, ChevronRight } from 'lucide-react';
import { MESES, MesLetivo } from '@/features/carga_horaria/api';
import { dashboardsApi } from '@/features/dashboards/api';
import { isoLocal } from '@/pages/dashboard/admin/formato';
import { CalendarioAulas as DadosCalendario, ItemCalendario, TipoItemCalendario } from '@/types/dashboards';

/**
 * Calendários compartilhados.
 * - `MesesLetivos`: grade de meses com os dias de aula em "chips" (extraída da prévia de Datas letivas
 *   do cadastro de Calendário Acadêmico).
 * - `CalendarioMes`: um mês em grade semanal, no mesmo estilo de chips, com marcações por dia.
 * - `CalendarioAulas`: `CalendarioMes` + busca das aulas do mês (/dashboards/calendario) e lista do dia.
 */

/* ------------------------------------------------------------------ */
/* Grade de meses letivos (Calendário Acadêmico)                       */
/* ------------------------------------------------------------------ */

export const MesesLetivos: React.FC<{ meses: MesLetivo[] }> = ({ meses }) => (
  <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
    {meses.map((m) => {
      const [ano, mes] = m.mes.split('-');
      return (
        <div key={m.mes} className={`rounded-xl border p-3 ${m.recesso ? 'border-slate-800 bg-slate-950/30 opacity-60' : m.quinta_semana.length ? 'border-amber-500/40 bg-amber-500/5' : 'border-slate-800 bg-slate-950/40'}`}>
          <p className="text-sm font-bold text-white">{MESES[Number(mes) - 1]} {ano}</p>
          <p className="text-xs text-slate-500">{m.recesso ? 'Recesso' : `${m.datas.length} dia(s) de aula${m.quinta_semana.length ? ' · 5 semanas' : ''}`}</p>
          <div className="mt-2 flex flex-wrap gap-1">
            {m.datas.map((d) => (
              <span key={d} className={`rounded-md px-1.5 py-0.5 text-[11px] ${m.quinta_semana.includes(d) ? 'bg-amber-500/20 text-amber-200' : 'bg-slate-800 text-slate-200'}`}>{d.slice(8, 10)}</span>
            ))}
          </div>
        </div>
      );
    })}
  </div>
);

/* ------------------------------------------------------------------ */
/* Mês em grade semanal                                                */
/* ------------------------------------------------------------------ */

export const ESTILO_TIPO: Record<TipoItemCalendario, { rotulo: string; chip: string; ponto: string }> = {
  realizada: { rotulo: 'Aula realizada', chip: 'bg-emerald-500/20 text-emerald-200', ponto: 'bg-emerald-400' },
  prevista: { rotulo: 'Aula prevista', chip: 'bg-blue-500/20 text-blue-200', ponto: 'bg-blue-400' },
  pendente: { rotulo: 'Sem ata (atrasada)', chip: 'bg-amber-500/20 text-amber-200', ponto: 'bg-amber-400' },
  registrada: { rotulo: 'Aula avulsa registrada', chip: 'bg-violet-500/20 text-violet-200', ponto: 'bg-violet-400' },
  ao_vivo: { rotulo: 'Aula ao Vivo', chip: 'bg-rose-500/20 text-rose-200', ponto: 'bg-rose-500' },
  formatura: { rotulo: 'Formatura (término da turma)', chip: 'bg-nexus-yellow/20 text-nexus-yellow', ponto: 'bg-nexus-yellow' },
};
const ORDEM_TIPOS: TipoItemCalendario[] = ['formatura', 'ao_vivo', 'pendente', 'prevista', 'realizada', 'registrada'];
const SEMANA = ['D', 'S', 'T', 'Q', 'Q', 'S', 'S'];

export const mesAtual = () => isoLocal(new Date()).slice(0, 7);
export const somarMes = (mes: string, delta: number) => {
  const [a, m] = mes.split('-').map(Number);
  const d = new Date(a, m - 1 + delta, 1);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`;
};

interface CalendarioMesProps {
  mes: string;
  marcacoes: Record<string, ItemCalendario[]>;
  selecionado?: string | null;
  onSelecionar?: (data: string) => void;
  onMudarMes?: (mes: string) => void;
}

export const CalendarioMes: React.FC<CalendarioMesProps> = ({ mes, marcacoes, selecionado, onSelecionar, onMudarMes }) => {
  const [ano, m] = mes.split('-').map(Number);
  const hoje = isoLocal(new Date());
  const celulas = useMemo(() => {
    const primeiro = new Date(ano, m - 1, 1).getDay();
    const dias = new Date(ano, m, 0).getDate();
    const out: (string | null)[] = Array(primeiro).fill(null);
    for (let d = 1; d <= dias; d += 1) out.push(`${mes}-${String(d).padStart(2, '0')}`);
    while (out.length % 7) out.push(null);
    return out;
  }, [ano, m, mes]);

  return (
    <div>
      <div className="mb-3 flex items-center justify-between">
        <button type="button" aria-label="Mês anterior" onClick={() => onMudarMes?.(somarMes(mes, -1))} className="rounded-lg border border-slate-700 p-1.5 text-slate-300 hover:text-white"><ChevronLeft className="h-4 w-4" /></button>
        <div className="text-center">
          <p className="text-sm font-bold text-white">{MESES[m - 1]} {ano}</p>
          {mes !== mesAtual() && <button type="button" onClick={() => onMudarMes?.(mesAtual())} className="text-[11px] text-nexus-yellow hover:underline">Voltar para hoje</button>}
        </div>
        <button type="button" aria-label="Próximo mês" onClick={() => onMudarMes?.(somarMes(mes, 1))} className="rounded-lg border border-slate-700 p-1.5 text-slate-300 hover:text-white"><ChevronRight className="h-4 w-4" /></button>
      </div>
      <div className="grid grid-cols-7 gap-1 text-center">
        {SEMANA.map((s, i) => <div key={i} className="pb-1 text-[11px] font-semibold uppercase text-slate-500">{s}</div>)}
        {celulas.map((data, i) => {
          if (!data) return <div key={i} />;
          const itens = marcacoes[data] || [];
          const tipos = ORDEM_TIPOS.filter((t) => itens.some((it) => it.tipo === t));
          const ativo = selecionado === data;
          return (
            <button
              key={data}
              type="button"
              onClick={() => onSelecionar?.(data)}
              aria-pressed={ativo}
              aria-label={`${Number(data.slice(8))}${itens.length ? `, ${itens.length} marcação(ões)` : ''}`}
              className={`flex min-h-[44px] flex-col items-center justify-start rounded-md border px-0.5 py-1 text-[11px] transition-colors sm:min-h-[52px] ${
                ativo ? 'border-nexus-yellow bg-nexus-yellow/10' : itens.length ? 'border-slate-700 bg-slate-800/70 hover:border-slate-500' : 'border-transparent hover:border-slate-800'
              }`}
            >
              <span className={`font-semibold ${data === hoje ? 'rounded-full bg-nexus-yellow px-1.5 text-ink' : itens.length ? 'text-white' : 'text-slate-500'}`}>{Number(data.slice(8))}</span>
              {tipos.length > 0 && (
                <span className="mt-1 flex flex-wrap justify-center gap-0.5">
                  {tipos.map((t) => <span key={t} className={`h-1.5 w-1.5 rounded-full ${ESTILO_TIPO[t].ponto}`} />)}
                </span>
              )}
              {itens.length > 1 && <span className="mt-0.5 hidden text-[10px] text-slate-400 sm:block">{itens.length}</span>}
            </button>
          );
        })}
      </div>
    </div>
  );
};

/* ------------------------------------------------------------------ */
/* Calendário de aulas (busca + dia selecionado)                       */
/* ------------------------------------------------------------------ */

interface CalendarioAulasProps {
  polo_id?: string;
  escola_id?: string;
  escopo?: 'professor' | 'aluno';
  titulo?: string;
  /** Layout lado a lado (grade + lista do dia) em telas largas. */
  largo?: boolean;
}

export const CalendarioAulas: React.FC<CalendarioAulasProps> = ({ polo_id, escola_id, escopo, titulo = 'Calendário de aulas', largo = false }) => {
  const [mes, setMes] = useState(mesAtual());
  const [dados, setDados] = useState<DadosCalendario | null>(null);
  const [erro, setErro] = useState(false);
  const [carregando, setCarregando] = useState(false);
  const [dia, setDia] = useState<string | null>(isoLocal(new Date()));

  useEffect(() => {
    let vivo = true;
    setCarregando(true);
    setErro(false);
    dashboardsApi.calendario({ mes, polo_id, escola_id, escopo })
      .then((d) => vivo && setDados(d))
      .catch(() => vivo && setErro(true))
      .finally(() => vivo && setCarregando(false));
    return () => { vivo = false; };
  }, [mes, polo_id, escola_id, escopo]);

  const marcacoes = useMemo(() => Object.fromEntries((dados?.dias || []).map((d) => [d.data, d.itens])), [dados]);
  const itensDia = dia ? marcacoes[dia] || [] : [];
  const totais = useMemo(() => {
    const t: Partial<Record<TipoItemCalendario, number>> = {};
    (dados?.dias || []).forEach((d) => d.itens.forEach((it) => { t[it.tipo] = (t[it.tipo] || 0) + 1; }));
    return t;
  }, [dados]);

  const mudarMes = (novo: string) => { setMes(novo); setDia(novo === mesAtual() ? isoLocal(new Date()) : null); };

  return (
    <section className="rounded-3xl border border-slate-800/70 bg-slate-900 p-6 shadow-sm">
      <h2 className="mb-4 flex items-center gap-2 text-base font-bold text-white">
        <CalendarDays className="h-5 w-5 text-nexus-yellow" /> {titulo}
        {carregando && <span className="text-xs font-normal text-slate-500">carregando…</span>}
      </h2>
      <div className={largo ? 'grid gap-5 lg:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)]' : 'space-y-4'}>
        <div>
          <CalendarioMes mes={mes} marcacoes={marcacoes} selecionado={dia} onSelecionar={setDia} onMudarMes={mudarMes} />
          <div className="mt-3 flex flex-wrap gap-x-3 gap-y-1">
            {ORDEM_TIPOS.map((t) => (
              <span key={t} className="flex items-center gap-1 text-[11px] text-slate-400">
                <span className={`h-2 w-2 rounded-full ${ESTILO_TIPO[t].ponto}`} /> {ESTILO_TIPO[t].rotulo}
                {totais[t] ? <strong className="text-slate-300">({totais[t]})</strong> : null}
              </span>
            ))}
          </div>
        </div>
        <div>
          {erro ? (
            <p className="text-sm text-amber-200">Não foi possível carregar o calendário.</p>
          ) : !dia ? (
            <p className="text-sm text-slate-500">Selecione um dia para ver as aulas.</p>
          ) : (
            <>
              <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                {new Date(`${dia}T00:00:00`).toLocaleDateString('pt-BR', { weekday: 'long', day: '2-digit', month: 'long' })}
              </p>
              {itensDia.length === 0 ? (
                <p className="text-sm text-slate-500">Nenhuma aula neste dia.</p>
              ) : (
                <ul className="max-h-72 space-y-1.5 overflow-y-auto pr-1">
                  {itensDia.map((it, i) => (
                    <li key={i} className="flex items-start gap-2 rounded-lg border border-slate-800 bg-slate-950/40 p-2">
                      <span className={`mt-0.5 shrink-0 rounded-md px-1.5 py-0.5 text-[10px] font-semibold ${ESTILO_TIPO[it.tipo].chip}`}>{ESTILO_TIPO[it.tipo].rotulo}</span>
                      <span className="min-w-0 text-xs text-slate-200">
                        <strong className="text-white">{it.turma_nome}</strong>
                        {it.disciplina_nome && <> · {it.disciplina_nome}</>}
                        {it.numero ? <span className="text-slate-500"> · aula {it.numero}</span> : null}
                        {it.horas ? <span className="text-slate-500"> · {it.horas}h</span> : null}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </>
          )}
        </div>
      </div>
    </section>
  );
};
