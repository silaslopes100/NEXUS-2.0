import React, { useMemo, useState } from 'react';
import { AlertTriangle, GraduationCap } from 'lucide-react';
import { fmtData, fmtInt, fmtPct } from '@/pages/dashboard/admin/formato';
import { TurmaFormacao } from '@/types/dashboards';
import { BarraProgresso, Vazio, tabela, tomFrequencia } from './DashboardUI';

const ROTULO_SITUACAO: Record<string, string> = {
  planejada: 'Planejada', em_andamento: 'Em andamento', concluida: 'Concluída', cancelada: 'Cancelada',
};

/** Texto do prazo de formação (conclusão) da turma. */
export const textoPrazo = (t: TurmaFormacao) => {
  if (!t.data_fim) return 'Sem data de término';
  if (t.situacao === 'concluida') return `Formada em ${fmtData(t.data_fim)}`;
  const d = t.dias_para_formacao ?? 0;
  if (d < 0) return `Prazo vencido há ${Math.abs(d)} dia(s)`;
  if (d === 0) return 'Forma hoje';
  return d <= 60 ? `Faltam ${d} dia(s)` : fmtData(t.data_fim);
};

interface Props {
  turmas: TurmaFormacao[];
  /** Mostra a coluna Escola (dashboard do Polo). */
  mostrarEscola?: boolean;
  frequenciaMinima?: number;
  vazio?: string;
}

/** Turmas ativas com andamento rumo à formação: aulas restantes, prazo e atrasos. */
export const ListaTurmasFormacao: React.FC<Props> = ({ turmas, mostrarEscola = false, frequenciaMinima = 75, vazio = 'Nenhuma turma ativa.' }) => {
  const [ordem, setOrdem] = useState<'prazo' | 'andamento' | 'restantes'>('prazo');
  const ordenadas = useMemo(() => {
    const lista = [...turmas];
    if (ordem === 'andamento') lista.sort((a, b) => (a.andamento_pct ?? 0) - (b.andamento_pct ?? 0));
    if (ordem === 'restantes') lista.sort((a, b) => b.aulas_restantes - a.aulas_restantes);
    return lista;
  }, [turmas, ordem]);

  if (!turmas.length) return <Vazio>{vazio}</Vazio>;
  return (
    <div className="space-y-3">
      <div className="flex items-center justify-end gap-2 text-xs text-slate-400">
        <label htmlFor="ordem-turmas">Ordenar por</label>
        <select id="ordem-turmas" value={ordem} onChange={(e) => setOrdem(e.target.value as typeof ordem)} className="rounded-lg border border-slate-700 bg-slate-950 px-2 py-1 text-xs text-white">
          <option value="prazo">Prazo de formação</option>
          <option value="andamento">Menor andamento</option>
          <option value="restantes">Mais aulas restantes</option>
        </select>
      </div>
      <div className={tabela.wrap}>
        <table className={tabela.table}>
          <thead>
            <tr>
              <th className={tabela.th}>Turma</th>
              {mostrarEscola && <th className={tabela.th}>Escola</th>}
              <th className={tabela.th}>Alunos</th>
              <th className={`${tabela.th} min-w-[150px]`}>Andamento</th>
              <th className={tabela.th}>Aulas p/ formação</th>
              <th className={tabela.th}>Prazo de formação</th>
              <th className={tabela.th}>Frequência</th>
            </tr>
          </thead>
          <tbody>
            {ordenadas.map((t) => {
              const alerta = t.prazo_vencido || t.aulas_atrasadas > 0;
              return (
                <tr key={t.id}>
                  <td className={tabela.td}>
                    <p className="font-semibold text-white">{t.codigo || t.nome}</p>
                    <p className="text-[11px] text-slate-500">{t.curso_nome || t.nome} · {ROTULO_SITUACAO[t.situacao] || t.situacao}</p>
                  </td>
                  {mostrarEscola && <td className={tabela.td}>{t.escola_nome || '—'}</td>}
                  <td className={tabela.td}>{fmtInt(t.total_alunos)}</td>
                  <td className={tabela.td}>
                    <div className="flex items-center gap-2">
                      <div className="flex-1"><BarraProgresso valor={t.andamento_pct} rotulo={`Andamento ${t.codigo || t.nome}`} /></div>
                      <span className="w-12 text-right text-xs text-slate-300">{fmtPct(t.andamento_pct, 0)}</span>
                    </div>
                    <p className="text-[11px] text-slate-500">{fmtInt(t.aulas_cumpridas)} de {fmtInt(t.aulas_previstas)} aulas</p>
                  </td>
                  <td className={tabela.td}>
                    <span className="font-bold text-white">{fmtInt(t.aulas_restantes)}</span>
                    {t.aulas_atrasadas > 0 && (
                      <p className="flex items-center gap-1 text-[11px] text-amber-300"><AlertTriangle className="h-3 w-3" /> {t.aulas_atrasadas} sem ata</p>
                    )}
                  </td>
                  <td className={tabela.td}>
                    <p className={`flex items-center gap-1 ${t.prazo_vencido ? 'text-rose-300' : (t.dias_para_formacao ?? 999) <= 60 ? 'text-amber-200' : ''}`}>
                      <GraduationCap className="h-3.5 w-3.5 shrink-0" /> {textoPrazo(t)}
                    </p>
                    {t.data_fim && <p className="text-[11px] text-slate-500">Término: {fmtData(t.data_fim)}</p>}
                  </td>
                  <td className={tabela.td}>
                    <span className={t.frequencia_pct === null ? 'text-slate-500' : tomFrequencia(t.frequencia_pct, frequenciaMinima) === 'perigo' ? 'text-rose-300' : 'text-slate-200'}>
                      {fmtPct(t.frequencia_pct)}
                    </span>
                    {alerta && <span className="sr-only">Atenção</span>}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
};
