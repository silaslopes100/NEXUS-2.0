import React, { useEffect, useState } from 'react';
import { AlertTriangle, ChevronLeft, ChevronRight, Search } from 'lucide-react';
import { dashboardsApi } from '@/features/dashboards/api';
import { fmtData, fmtInt, fmtPct } from '@/pages/dashboard/admin/formato';
import { AlunoUnidade, Periodo, ProfessorUnidade } from '@/types/dashboards';
import { Carregando, Erro, Modal, Vazio, tabela, tomFrequencia } from './DashboardUI';
import { ProfessorPainel, fmtHoras } from './ProfessorPainel';

type Unidade = { tipo: 'polo' | 'escola'; id: string };

/* ------------------------------------------------------------------ */
/* Professores da unidade (clique abre o card do professor)            */
/* ------------------------------------------------------------------ */

export const ListaProfessores: React.FC<{ unidade: Unidade; periodo: Periodo; escolaId?: string; minimo?: number }> = ({
  unidade, periodo, escolaId, minimo = 75,
}) => {
  const [itens, setItens] = useState<ProfessorUnidade[] | null>(null);
  const [erro, setErro] = useState(false);
  const [busca, setBusca] = useState('');
  const [aberto, setAberto] = useState<ProfessorUnidade | null>(null);

  useEffect(() => {
    let vivo = true;
    setItens(null);
    setErro(false);
    dashboardsApi.professores(unidade, { ...periodo, escola_id: escolaId })
      .then((d) => vivo && setItens(d))
      .catch(() => vivo && setErro(true));
    return () => { vivo = false; };
  }, [unidade.tipo, unidade.id, periodo.data_inicio, periodo.data_fim, escolaId]); // eslint-disable-line react-hooks/exhaustive-deps

  if (erro) return <Erro />;
  if (!itens) return <Carregando />;
  const termo = busca.trim().toLowerCase();
  const filtrados = termo ? itens.filter((p) => `${p.nome} ${p.email}`.toLowerCase().includes(termo)) : itens;
  const totAulas = itens.reduce((s, p) => s + p.aulas, 0);
  const totHoras = itens.reduce((s, p) => s + p.horas, 0);

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs text-slate-400">
          <strong className="text-white">{fmtInt(itens.length)}</strong> professor(es) · <strong className="text-white">{fmtInt(totAulas)}</strong> aulas · <strong className="text-white">{fmtHoras(totHoras)}</strong> no período
        </p>
        <label className="relative">
          <span className="sr-only">Buscar professor</span>
          <Search className="pointer-events-none absolute left-2.5 top-2 h-4 w-4 text-slate-500" />
          <input value={busca} onChange={(e) => setBusca(e.target.value)} placeholder="Buscar professor" className="w-56 rounded-xl border border-slate-700 bg-slate-950 py-1.5 pl-8 pr-3 text-sm text-white outline-none focus:border-blue-500" />
        </label>
      </div>
      {filtrados.length === 0 ? <Vazio>Nenhum professor encontrado.</Vazio> : (
        <div className={tabela.wrap}>
          <table className={tabela.table}>
            <thead>
              <tr>
                <th className={tabela.th}>Professor</th>
                <th className={tabela.th}>Turmas / matérias</th>
                <th className={tabela.th}>Aulas</th>
                <th className={tabela.th}>Horas</th>
                <th className={tabela.th}>Frequência</th>
                <th className={tabela.th}>Atas pendentes</th>
              </tr>
            </thead>
            <tbody>
              {filtrados.map((p) => (
                <tr key={p.id} className="cursor-pointer hover:bg-slate-800/40" onClick={() => setAberto(p)}>
                  <td className={tabela.td}>
                    <button type="button" className="text-left font-semibold text-white hover:text-nexus-yellow" onClick={(e) => { e.stopPropagation(); setAberto(p); }}>{p.nome}</button>
                    <p className="text-[11px] text-slate-500">{p.email}{p.status !== 'ativo' && ` · ${p.status}`}</p>
                  </td>
                  <td className={tabela.td}>{fmtInt(p.turmas)} / {fmtInt(p.disciplinas)}</td>
                  <td className={tabela.td}>{fmtInt(p.aulas)}</td>
                  <td className={tabela.td}>{fmtHoras(p.horas)}</td>
                  <td className={`${tabela.td} ${tomFrequencia(p.frequencia_media_pct, minimo) === 'perigo' ? 'text-rose-300' : ''}`}>{fmtPct(p.frequencia_media_pct)}</td>
                  <td className={tabela.td}>
                    {p.atas_pendentes > 0
                      ? <span className="inline-flex items-center gap-1 text-amber-300"><AlertTriangle className="h-3.5 w-3.5" /> {fmtInt(p.atas_pendentes)}</span>
                      : <span className="text-slate-500">0</span>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {aberto && (
        <Modal titulo={<>Professor · {aberto.nome}</>} onFechar={() => setAberto(null)} largura="max-w-6xl">
          <ProfessorPainel professorId={aberto.id} periodo={periodo} />
        </Modal>
      )}
    </div>
  );
};

/* ------------------------------------------------------------------ */
/* Alunos da unidade (busca, status, em risco, paginação)              */
/* ------------------------------------------------------------------ */

const LIMITE = 15;

export const ListaAlunos: React.FC<{ unidade: Unidade; periodo: Periodo; escolaId?: string; minimo?: number; mostrarEscola?: boolean; somenteRiscoInicial?: boolean }> = ({
  unidade, periodo, escolaId, minimo = 75, mostrarEscola = false, somenteRiscoInicial = false,
}) => {
  const [busca, setBusca] = useState('');
  const [termo, setTermo] = useState('');
  const [situacao, setSituacao] = useState('');
  const [risco, setRisco] = useState(somenteRiscoInicial);
  const [pagina, setPagina] = useState(1);
  const [dados, setDados] = useState<{ items: AlunoUnidade[]; total: number } | null>(null);
  const [erro, setErro] = useState(false);

  useEffect(() => { setRisco(somenteRiscoInicial); setPagina(1); }, [somenteRiscoInicial]);
  useEffect(() => { const t = setTimeout(() => { setTermo(busca.trim()); setPagina(1); }, 350); return () => clearTimeout(t); }, [busca]);

  useEffect(() => {
    let vivo = true;
    setErro(false);
    dashboardsApi.alunos(unidade, {
      ...periodo, escola_id: escolaId, busca: termo || undefined, situacao: situacao || undefined,
      em_risco: risco || undefined, pagina, limite: LIMITE,
    })
      .then((d) => vivo && setDados(d))
      .catch(() => vivo && setErro(true));
    return () => { vivo = false; };
  }, [unidade.tipo, unidade.id, periodo.data_inicio, periodo.data_fim, escolaId, termo, situacao, risco, pagina]); // eslint-disable-line react-hooks/exhaustive-deps

  const paginas = dados ? Math.max(1, Math.ceil(dados.total / LIMITE)) : 1;

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <label className="relative flex-1">
          <span className="sr-only">Buscar aluno</span>
          <Search className="pointer-events-none absolute left-2.5 top-2 h-4 w-4 text-slate-500" />
          <input value={busca} onChange={(e) => setBusca(e.target.value)} placeholder="Nome, matrícula ou e-mail" className="w-full min-w-[180px] rounded-xl border border-slate-700 bg-slate-950 py-1.5 pl-8 pr-3 text-sm text-white outline-none focus:border-blue-500" />
        </label>
        <select aria-label="Situação" value={situacao} onChange={(e) => { setSituacao(e.target.value); setPagina(1); }} className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-1.5 text-sm text-white">
          <option value="">Todas as situações</option>
          <option value="ativo">Ativos</option>
          <option value="desistente">Desistentes</option>
        </select>
        <label className="flex items-center gap-1.5 text-xs text-slate-300">
          <input type="checkbox" checked={risco} onChange={(e) => { setRisco(e.target.checked); setPagina(1); }} className="accent-amber-400" />
          Só em risco (&lt; {minimo}%)
        </label>
      </div>
      {erro ? <Erro /> : !dados ? <Carregando /> : dados.items.length === 0 ? <Vazio>Nenhum aluno encontrado.</Vazio> : (
        <>
          <div className={tabela.wrap}>
            <table className={tabela.table}>
              <thead>
                <tr>
                  <th className={tabela.th}>Aluno</th>
                  {mostrarEscola && <th className={tabela.th}>Escola</th>}
                  <th className={tabela.th}>Turma(s)</th>
                  <th className={tabela.th}>Situação</th>
                  <th className={tabela.th}>Frequência</th>
                  <th className={tabela.th}>Faltas</th>
                  <th className={tabela.th}>Última presença</th>
                </tr>
              </thead>
              <tbody>
                {dados.items.map((a) => (
                  <tr key={a.id}>
                    <td className={tabela.td}>
                      <p className="font-semibold text-white">{a.nome || '—'}</p>
                      <p className="text-[11px] text-slate-500">{a.numero_matricula || a.email}</p>
                    </td>
                    {mostrarEscola && <td className={tabela.td}>{a.escola_nome || '—'}</td>}
                    <td className={`${tabela.td} max-w-[220px] truncate`} title={a.turmas || ''}>{a.turmas || <span className="text-slate-500">Sem turma</span>}</td>
                    <td className={tabela.td}>
                      <span className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${a.status === 'ativo' ? 'bg-emerald-500/15 text-emerald-300' : 'bg-rose-500/15 text-rose-300'}`}>{a.status}</span>
                    </td>
                    <td className={tabela.td}>
                      <span className={a.em_risco ? 'font-semibold text-rose-300' : ''}>{fmtPct(a.frequencia_pct)}</span>
                      {a.em_risco && <AlertTriangle className="ml-1 inline h-3.5 w-3.5 text-rose-300" aria-label="Em risco" />}
                    </td>
                    <td className={tabela.td}>{fmtInt(a.faltas)}</td>
                    <td className={tabela.td}>{fmtData(a.ultima_presenca)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>{fmtInt(dados.total)} aluno(s)</span>
            <div className="flex items-center gap-2">
              <button type="button" aria-label="Página anterior" disabled={pagina <= 1} onClick={() => setPagina((p) => p - 1)} className="rounded-lg border border-slate-700 p-1 disabled:opacity-40"><ChevronLeft className="h-4 w-4" /></button>
              <span>{pagina} / {paginas}</span>
              <button type="button" aria-label="Próxima página" disabled={pagina >= paginas} onClick={() => setPagina((p) => p + 1)} className="rounded-lg border border-slate-700 p-1 disabled:opacity-40"><ChevronRight className="h-4 w-4" /></button>
            </div>
          </div>
        </>
      )}
    </div>
  );
};
