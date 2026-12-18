import React, { useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle, BookOpen, CalendarClock, ChevronDown, ChevronRight, ClipboardList, Clock, Download, FileText,
  Mail, Paperclip, Percent, Phone, Printer, UserCheck, Users,
} from 'lucide-react';
import { dashboardsApi } from '@/features/dashboards/api';
import { fmtData, fmtInt, fmtPct } from '@/pages/dashboard/admin/formato';
import { AulaMinistrada, ChamadaAula, Periodo, ProfessorDetalhe } from '@/types/dashboards';
import { ListaTurmasFormacao } from './ListaTurmasFormacao';
import { Abas, BarraProgresso, Carregando, Erro, Mini, StatCard, Vazio, cardCls, tabela, tomFrequencia } from './DashboardUI';

const fmtHoras = (h?: number | null) => `${new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 }).format(h || 0)}h`;
const ROTULO_TIPO: Record<string, string> = {
  prevista: 'Prevista', reposicao: 'Reposição', extra: 'Extra', reforco: 'Reforço', complemento: 'Complemento', revisao: 'Revisão',
};

type Aba = 'materia' | 'aulas' | 'atas' | 'materiais' | 'pendentes' | 'turmas' | 'risco';

const escapar = (s: string) => s.replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c] as string));

/** Abre a lista de atas do período em uma janela pronta para imprimir/salvar em PDF. */
const imprimirAtas = (d: ProfessorDetalhe, periodo: Periodo) => {
  const atas = d.aulas.filter((a) => a.ata && a.ata.trim());
  const linhas = atas.map((a) => `
    <tr><td>${fmtData(a.data_aula)}</td><td>${a.numero_aula}</td><td>${escapar(a.turma_nome || '')}</td>
    <td>${escapar(a.disciplina_nome)}</td><td>${a.chamada_presentes}/${a.chamada_total}</td>
    <td>${escapar(a.ata || '').replace(/\n/g, '<br>')}</td></tr>`).join('');
  const w = window.open('', '_blank');
  if (!w) return;
  w.document.write(`<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><title>Atas - ${escapar(d.perfil.nome || '')}</title>
    <style>body{font-family:system-ui,sans-serif;font-size:12px;color:#111;margin:24px}h1{font-size:18px;margin:0}
    p{margin:4px 0 16px;color:#444}table{width:100%;border-collapse:collapse}th,td{border:1px solid #bbb;padding:6px;vertical-align:top;text-align:left}
    th{background:#f1f1f1}</style></head><body>
    <h1>Atas de aula — ${escapar(d.perfil.nome || '')}</h1>
    <p>Período: ${fmtData(periodo.data_inicio)} a ${fmtData(periodo.data_fim)} · ${atas.length} ata(s)</p>
    <table><thead><tr><th>Data</th><th>Aula</th><th>Turma</th><th>Matéria</th><th>Presença</th><th>Conteúdo ministrado</th></tr></thead>
    <tbody>${linhas || '<tr><td colspan="6">Nenhuma ata no período.</td></tr>'}</tbody></table>
    <script>window.onload=()=>window.print()</script></body></html>`);
  w.document.close();
};

interface Props {
  /** `me` para o professor logado. */
  professorId: string;
  periodo: Periodo;
  /** Exibe também as abas de turmas e alunos em risco (dashboard do próprio professor). */
  completo?: boolean;
  /** Recebe o detalhe carregado (para a página montar seções extras). */
  onCarregado?: (d: ProfessorDetalhe) => void;
  /** Dados já carregados pela página (`null` = carregando): o painel não busca de novo. */
  detalhe?: ProfessorDetalhe | null;
  erroExterno?: string | null;
}

export const ProfessorPainel: React.FC<Props> = ({ professorId, periodo, completo = false, onCarregado, detalhe, erroExterno }) => {
  const externo = detalhe !== undefined;
  const [interno, setDados] = useState<ProfessorDetalhe | null>(null);
  const [erroInterno, setErro] = useState<string | null>(null);
  const dados = externo ? detalhe : interno;
  const erro = externo ? erroExterno ?? null : erroInterno;
  const [aba, setAba] = useState<Aba>('materia');
  const [aberta, setAberta] = useState<string | null>(null);
  const [chamadas, setChamadas] = useState<Record<string, ChamadaAula | 'erro' | 'carregando'>>({});
  const [baixando, setBaixando] = useState<string | null>(null);

  useEffect(() => {
    if (externo) return undefined;
    let vivo = true;
    setErro(null);
    setDados(null);
    dashboardsApi.professorDetalhe(professorId, periodo)
      .then((d) => { if (vivo) { setDados(d); onCarregado?.(d); } })
      .catch((e) => vivo && setErro(e?.response?.status === 404 ? 'Cadastro de professor não encontrado para este usuário.' : 'Não foi possível carregar os dados do professor.'));
    return () => { vivo = false; };
  }, [professorId, periodo.data_inicio, periodo.data_fim, externo]); // eslint-disable-line react-hooks/exhaustive-deps

  const atas = useMemo(() => (dados?.aulas || []).filter((a) => a.ata && a.ata.trim()), [dados]);

  if (erro) return <Erro>{erro}</Erro>;
  if (!dados) return <Carregando texto="Carregando dados do professor..." />;

  const { perfil, kpis } = dados;
  const minimo = dados.frequencia_minima_pct;
  const pid = perfil.id;

  const alternarChamada = async (a: AulaMinistrada) => {
    if (aberta === a.id) { setAberta(null); return; }
    setAberta(a.id);
    if (chamadas[a.id] && chamadas[a.id] !== 'erro') return;
    setChamadas((c) => ({ ...c, [a.id]: 'carregando' }));
    try {
      const ch = await dashboardsApi.chamada(pid, a.id);
      setChamadas((c) => ({ ...c, [a.id]: ch }));
    } catch {
      setChamadas((c) => ({ ...c, [a.id]: 'erro' }));
    }
  };

  const baixar = async (id: string, nome: string) => {
    setBaixando(id);
    try { await dashboardsApi.baixarMaterial(pid, id, nome); } catch { window.alert('Não foi possível baixar o arquivo.'); } finally { setBaixando(null); }
  };

  const abas: { id: Aba; rotulo: string; qtd?: number }[] = [
    { id: 'materia', rotulo: 'Presença por matéria', qtd: dados.presenca_por_materia.length },
    { id: 'aulas', rotulo: 'Aulas e chamadas', qtd: dados.aulas.length },
    { id: 'atas', rotulo: 'Atas', qtd: atas.length },
    { id: 'materiais', rotulo: 'Materiais de aula', qtd: dados.materiais.length },
    { id: 'pendentes', rotulo: 'Atas pendentes', qtd: dados.atas_pendentes.length },
    ...(completo ? [
      { id: 'turmas' as Aba, rotulo: 'Minhas turmas', qtd: dados.turmas.length },
      { id: 'risco' as Aba, rotulo: 'Alunos em risco', qtd: dados.alunos_em_risco.length },
    ] : []),
  ];

  return (
    <div className="space-y-5">
      {/* Perfil */}
      <div className={`${cardCls} flex flex-col gap-4 sm:flex-row sm:items-center`}>
        <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl bg-nexus-yellow/15 text-xl font-black text-nexus-yellow">
          {(perfil.nome || '?').split(' ').map((p) => p[0]).slice(0, 2).join('').toUpperCase()}
        </div>
        <div className="min-w-0 flex-1">
          <p className="flex flex-wrap items-center gap-2 text-lg font-extrabold text-white">
            {perfil.nome}
            <span className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${perfil.status === 'ativo' ? 'bg-emerald-500/15 text-emerald-300' : 'bg-slate-700 text-slate-300'}`}>{perfil.status}</span>
          </p>
          <div className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-400">
            {perfil.email && <span className="flex items-center gap-1"><Mail className="h-3.5 w-3.5" /> {perfil.email}</span>}
            {(perfil.celular || perfil.telefone) && <span className="flex items-center gap-1"><Phone className="h-3.5 w-3.5" /> {perfil.celular || perfil.telefone}</span>}
            {perfil.data_inicio && <span className="flex items-center gap-1"><CalendarClock className="h-3.5 w-3.5" /> Desde {fmtData(perfil.data_inicio)}</span>}
          </div>
          <p className="mt-1 text-xs text-slate-500">
            {[perfil.polo_nome && `Polo ${perfil.polo_nome}`, perfil.escola_nome && `Escola ${perfil.escola_nome}`, perfil.lotacoes && `Lotações: ${perfil.lotacoes}`].filter(Boolean).join(' · ') || 'Sem lotação informada'}
          </p>
        </div>
      </div>

      {/* KPIs do período */}
      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
        <StatCard rotulo="Aulas dadas" valor={fmtInt(kpis.aulas)} icone={BookOpen} detalhe="no período" />
        <StatCard rotulo="Horas de aula" valor={fmtHoras(kpis.horas)} icone={Clock} detalhe="no período" />
        <StatCard rotulo="Frequência média" valor={fmtPct(kpis.frequencia_media_pct)} icone={Percent} tom={tomFrequencia(kpis.frequencia_media_pct, minimo)} detalhe={`${fmtInt(kpis.presencas)} presenças · ${fmtInt(kpis.faltas)} faltas`} />
        <StatCard rotulo="Atas registradas" valor={fmtInt(kpis.atas_registradas)} icone={FileText} detalhe="no período" onClick={() => setAba('atas')} />
        <StatCard rotulo="Atas pendentes" valor={fmtInt(kpis.atas_pendentes)} icone={AlertTriangle} tom={kpis.atas_pendentes ? 'alerta' : 'bom'} detalhe="aulas passadas sem ata" onClick={() => setAba('pendentes')} />
        <StatCard rotulo="Alunos em risco" valor={fmtInt(kpis.alunos_em_risco)} icone={Users} tom={kpis.alunos_em_risco ? 'perigo' : 'bom'} detalhe={`frequência < ${minimo}%`} onClick={completo ? () => setAba('risco') : undefined} />
      </div>

      <div className={cardCls}>
        <Abas abas={abas} ativa={aba} onChange={setAba} />

        {aba === 'materia' && (dados.presenca_por_materia.length === 0 ? <Vazio>Nenhuma chamada no período.</Vazio> : (
          <div className="space-y-2">
            {dados.presenca_por_materia.map((m) => (
              <div key={m.professor_disciplina_id} className="rounded-xl border border-slate-800 bg-slate-950/40 p-3">
                <div className="flex flex-wrap items-baseline justify-between gap-2">
                  <p className="text-sm font-semibold text-white">{m.disciplina_nome} <span className="text-xs font-normal text-slate-500">· {m.turma_nome || 'sem turma'}</span></p>
                  <p className="text-sm font-bold text-white">{fmtPct(m.frequencia_pct)}</p>
                </div>
                <div className="my-2"><BarraProgresso valor={m.frequencia_pct} marca={minimo} tom={tomFrequencia(m.frequencia_pct, minimo)} rotulo={`Frequência ${m.disciplina_nome}`} /></div>
                <p className="text-[11px] text-slate-500">{fmtInt(m.aulas_com_chamada)} aula(s) com chamada · {fmtInt(m.presencas)} presenças · {fmtInt(m.faltas)} faltas</p>
              </div>
            ))}
          </div>
        ))}

        {aba === 'aulas' && (dados.aulas.length === 0 ? <Vazio>Nenhuma aula registrada no período.</Vazio> : (
          <ul className="space-y-1.5">
            {dados.aulas.map((a) => {
              const ch = chamadas[a.id];
              return (
                <li key={a.id} className="rounded-xl border border-slate-800 bg-slate-950/40">
                  <button type="button" onClick={() => alternarChamada(a)} aria-expanded={aberta === a.id} className="flex w-full flex-wrap items-center gap-x-3 gap-y-1 p-3 text-left text-sm">
                    {aberta === a.id ? <ChevronDown className="h-4 w-4 text-slate-400" /> : <ChevronRight className="h-4 w-4 text-slate-400" />}
                    <span className="font-semibold text-white">{fmtData(a.data_aula)}</span>
                    <span className="text-slate-300">{a.disciplina_nome}</span>
                    <span className="text-xs text-slate-500">{a.turma_nome} · aula {a.numero_aula} · {ROTULO_TIPO[a.tipo] || a.tipo} · {fmtHoras(a.horas)}</span>
                    <span className="ml-auto flex items-center gap-3 text-xs">
                      <span className="flex items-center gap-1 text-slate-300"><UserCheck className="h-3.5 w-3.5" /> {a.chamada_presentes}/{a.chamada_total}</span>
                      {!a.ata?.trim() && <span className="text-amber-300">sem ata</span>}
                      {a.materiais > 0 && <span className="flex items-center gap-1 text-slate-400"><Paperclip className="h-3.5 w-3.5" />{a.materiais}</span>}
                    </span>
                  </button>
                  {aberta === a.id && (
                    <div className="border-t border-slate-800 p-3">
                      {a.ata?.trim() && <p className="mb-3 whitespace-pre-line rounded-lg bg-slate-900 p-2 text-xs text-slate-300"><strong className="text-white">Ata: </strong>{a.ata}</p>}
                      {ch === 'carregando' || !ch ? <p className="text-xs text-slate-500">Carregando chamada…</p>
                        : ch === 'erro' ? <p className="text-xs text-amber-200">Não foi possível carregar a chamada.</p>
                          : ch.alunos.length === 0 ? <p className="text-xs text-slate-500">Sem chamada lançada.</p> : (
                            <ul className="grid gap-1 sm:grid-cols-2 lg:grid-cols-3">
                              {ch.alunos.map((al) => (
                                <li key={al.aluno_id} className="flex items-center justify-between gap-2 rounded-md bg-slate-900 px-2 py-1 text-xs">
                                  <span className="truncate text-slate-200">{al.nome}</span>
                                  <span className={al.presente ? 'font-semibold text-emerald-300' : 'font-semibold text-rose-300'}>{al.presente ? 'P' : 'F'}</span>
                                </li>
                              ))}
                            </ul>
                          )}
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
        ))}

        {aba === 'atas' && (
          <div className="space-y-3">
            <div className="flex justify-end">
              <button type="button" onClick={() => imprimirAtas(dados, periodo)} className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 px-3 py-1.5 text-xs font-semibold text-slate-200 hover:bg-slate-800">
                <Printer className="h-4 w-4" /> Imprimir / PDF
              </button>
            </div>
            {atas.length === 0 ? <Vazio>Nenhuma ata registrada no período.</Vazio> : (
              <ul className="space-y-2">
                {atas.map((a) => (
                  <li key={a.id} className="rounded-xl border border-slate-800 bg-slate-950/40 p-3">
                    <p className="text-xs text-slate-400"><strong className="text-white">{fmtData(a.data_aula)}</strong> · {a.disciplina_nome} · {a.turma_nome} · aula {a.numero_aula} · presença {a.chamada_presentes}/{a.chamada_total}</p>
                    <p className="mt-1 whitespace-pre-line text-sm text-slate-200">{a.ata}</p>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}

        {aba === 'materiais' && (dados.materiais.length === 0 ? <Vazio>Nenhum material de aula no período.</Vazio> : (
          <div className={tabela.wrap}>
            <table className={tabela.table}>
              <thead><tr><th className={tabela.th}>Data da aula</th><th className={tabela.th}>Matéria</th><th className={tabela.th}>Material</th><th className={tabela.th} /></tr></thead>
              <tbody>
                {dados.materiais.map((m) => (
                  <tr key={m.id}>
                    <td className={tabela.td}>{fmtData(m.data_aula || m.criado_em)}</td>
                    <td className={tabela.td}>{m.disciplina_nome}<p className="text-[11px] text-slate-500">{m.turma_nome}</p></td>
                    <td className={tabela.td}>{m.arquivo_nome || m.descricao || 'Material'}{m.descricao && m.arquivo_nome && <p className="text-[11px] text-slate-500">{m.descricao}</p>}</td>
                    <td className={`${tabela.td} text-right`}>
                      {m.tem_arquivo && m.arquivo_nome ? (
                        <button type="button" disabled={baixando === m.id} onClick={() => baixar(m.id, m.arquivo_nome as string)} className="inline-flex items-center gap-1 rounded-lg border border-slate-700 px-2 py-1 text-xs text-slate-200 hover:bg-slate-800 disabled:opacity-50">
                          <Download className="h-3.5 w-3.5" /> {baixando === m.id ? 'Baixando…' : 'Baixar'}
                        </button>
                      ) : m.arquivo_url ? (
                        <a href={m.arquivo_url} target="_blank" rel="noopener noreferrer" className="text-xs text-nexus-yellow hover:underline">Abrir link</a>
                      ) : null}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ))}

        {aba === 'pendentes' && (dados.atas_pendentes.length === 0 ? <Vazio>Nenhuma ata pendente. 👏</Vazio> : (
          <ul className="space-y-1.5">
            {dados.atas_pendentes.map((a) => (
              <li key={a.id} className="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-xl border border-amber-500/20 bg-amber-500/5 p-3 text-sm">
                <ClipboardList className="h-4 w-4 text-amber-300" />
                <span className="font-semibold text-white">{fmtData(a.data_prevista)}</span>
                <span className="text-slate-300">{a.disciplina_nome}</span>
                <span className="text-xs text-slate-500">{a.turma_nome} · aula {a.numero}</span>
              </li>
            ))}
          </ul>
        ))}

        {aba === 'turmas' && <ListaTurmasFormacao turmas={dados.turmas} frequenciaMinima={minimo} vazio="Você não está vinculado a nenhuma turma ativa." />}

        {aba === 'risco' && (dados.alunos_em_risco.length === 0 ? <Vazio>Nenhum aluno abaixo de {minimo}% de frequência.</Vazio> : (
          <ul className="grid gap-2 sm:grid-cols-2">
            {dados.alunos_em_risco.map((a) => (
              <li key={`${a.id}-${a.turma_nome}`} className="rounded-xl border border-slate-800 bg-slate-950/40 p-3">
                <div className="flex items-center justify-between gap-2 text-sm">
                  <span className="truncate font-semibold text-white">{a.nome}</span>
                  <span className="font-bold text-rose-300">{fmtPct(a.frequencia_pct)}</span>
                </div>
                <p className="mb-2 text-[11px] text-slate-500">{a.turma_nome} · {fmtInt(a.presencas)}/{fmtInt(a.chamadas)} presenças</p>
                <BarraProgresso valor={a.frequencia_pct} marca={minimo} tom="perigo" />
              </li>
            ))}
          </ul>
        ))}
      </div>
    </div>
  );
};

/** Resumo de números para uso em listas (ex.: card de professor no Polo). */
export const MiniProfessor: React.FC<{ aulas: number; horas: number; freq: number | null }> = ({ aulas, horas, freq }) => (
  <div className="grid grid-cols-3 gap-2">
    <Mini rotulo="Aulas" valor={fmtInt(aulas)} />
    <Mini rotulo="Horas" valor={fmtHoras(horas)} />
    <Mini rotulo="Frequência" valor={fmtPct(freq)} />
  </div>
);

export { fmtHoras };
