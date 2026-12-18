import React, { useEffect, useMemo, useRef, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  AlertTriangle, BookOpenCheck, Building2, CalendarRange, ClipboardCheck, GraduationCap, KeyRound, Percent, School,
  UserCheck, Users, UsersRound,
} from 'lucide-react';
import { GraficoBarrasMensal } from '@/components/charts/GraficoBarrasMensal';
import { CalendarioAulas } from '@/components/calendario/CalendarioMensal';
import { AtalhosPeriodo, resolverPeriodo } from '@/components/filters/AtalhosPeriodo';
import { PeriodoFiltros, useFiltrosUrl } from '@/components/filters/PeriodoFiltros';
import { Unidade, dashboardsApi } from '@/features/dashboards/api';
import { fmtData, fmtInt, fmtPct } from '@/pages/dashboard/admin/formato';
import { EscolaDoPolo, ResumoUnidade, SerieMensalUnidade, TurmaFormacao } from '@/types/dashboards';
import { AlertaItem } from '@/types/polos';
import { Banner, Carregando, Erro, Mini, Secao, StatCard, Vazio, tabela, tomFrequencia } from './DashboardUI';
import { ListaAlunos, ListaProfessores } from './ListasUnidade';
import { ListaTurmasFormacao } from './ListaTurmasFormacao';
import { LinhaSuave } from '@/components/charts/LinhaSuave';
import { PainelBlocos } from '@/features/dashboards/blocos/PainelBlocos';

interface Props {
  unidade: Unidade;
  titulo: string;
  subtitulo: string;
}

/**
 * Dashboard de unidade (Polo ou Escola): alunos, frequência, turmas e formação, cronograma,
 * calendário, licenças, professores e lista de alunos. No Polo, o filtro de Escola recorta tudo.
 */
export const DashboardUnidade: React.FC<Props> = ({ unidade, titulo, subtitulo }) => {
  const ehPolo = unidade.tipo === 'polo';
  const { filtros } = useFiltrosUrl();
  const [params, setParams] = useSearchParams();
  const periodo = useMemo(() => resolverPeriodo(filtros), [filtros]);
  const escolaId = ehPolo ? filtros.escola_id : undefined;
  const chave = `${unidade.id}|${periodo.data_inicio}|${periodo.data_fim}|${escolaId || ''}`;

  const [resumo, setResumo] = useState<ResumoUnidade | null>(null);
  const [erroResumo, setErroResumo] = useState(false);
  const [serie, setSerie] = useState<SerieMensalUnidade[] | null>(null);
  const [turmas, setTurmas] = useState<TurmaFormacao[] | null>(null);
  const [escolas, setEscolas] = useState<EscolaDoPolo[] | null>(null);
  const [alertas, setAlertas] = useState<AlertaItem[]>([]);
  const [versao, setVersao] = useState(0);
  const [somenteRisco, setSomenteRisco] = useState(false);
  const refAlunos = useRef<HTMLDivElement>(null);
  const refTurmas = useRef<HTMLDivElement>(null);
  const refProfessores = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let vivo = true;
    setResumo(null);
    setErroResumo(false);
    setTurmas(null);
    const p = { data_inicio: periodo.data_inicio, data_fim: periodo.data_fim, escola_id: escolaId };
    dashboardsApi.resumo(unidade, p).then((d) => vivo && setResumo(d)).catch(() => vivo && setErroResumo(true));
    dashboardsApi.turmas(unidade, { escola_id: escolaId }).then((d) => vivo && setTurmas(d)).catch(() => vivo && setTurmas([]));
    if (ehPolo) {
      dashboardsApi.escolasDoPolo(unidade.id, p).then((d) => vivo && setEscolas(d)).catch(() => vivo && setEscolas([]));
    }
    return () => { vivo = false; };
  }, [chave, versao]); // eslint-disable-line react-hooks/exhaustive-deps

  // Série e alertas independem do período.
  useEffect(() => {
    let vivo = true;
    setSerie(null);
    dashboardsApi.serie(unidade, { escola_id: escolaId }).then((d) => vivo && setSerie(d)).catch(() => vivo && setSerie([]));
    dashboardsApi.alertasLicencas(unidade).then((d) => vivo && setAlertas(d.items || [])).catch(() => vivo && setAlertas([]));
    return () => { vivo = false; };
  }, [unidade.id, escolaId, versao]); // eslint-disable-line react-hooks/exhaustive-deps

  const r = resumo;
  const carregando = !r && !erroResumo;
  const minimo = r?.frequencia_minima_pct ?? 75;
  const ir = (ref: React.RefObject<HTMLDivElement>) => ref.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  const filtrarEscola = (id: string) => {
    const next = new URLSearchParams(params);
    if (id) next.set('escola_id', id); else next.delete('escola_id');
    setParams(next);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };
  const opcoesEscolas = (escolas || []).map((e) => ({ value: e.id, label: e.nome }));
  const escolaSelecionada = escolas?.find((e) => e.id === escolaId);
  const proximasFormaturas = (turmas || []).filter((t) => t.situacao === 'em_andamento' && t.dias_para_formacao !== null && t.dias_para_formacao >= 0 && t.dias_para_formacao <= 60);
  const alertasLicencas = escolaId ? alertas.filter((a) => a.referencia_id === escolaId) : alertas;

  return (
    <div className="max-w-7xl space-y-6">
      <Banner titulo={titulo} subtitulo={subtitulo} onRecarregar={() => setVersao((v) => v + 1)} carregando={carregando} />

      {/* Período e filtros */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="flex items-center gap-2 text-sm text-slate-300">
          <CalendarRange className="h-4 w-4 text-nexus-yellow" />
          <span>
            <strong className="text-white">{fmtData(periodo.data_inicio)} a {fmtData(periodo.data_fim)}</strong>
            {periodo.padrao && <span className="text-slate-500"> (padrão: últimos 30 dias)</span>}
            {escolaSelecionada && <span className="text-slate-400"> · Escola <strong className="text-white">{escolaSelecionada.nome}</strong></span>}
          </span>
        </p>
        <AtalhosPeriodo />
      </div>
      <PeriodoFiltros mostrarUnidade={false} extras={ehPolo ? [{ chave: 'escola_id', label: 'Escola', opcoes: opcoesEscolas }] : []} />

      {erroResumo && <Erro>Não foi possível carregar os indicadores. Tente recarregar.</Erro>}

      <PainelBlocos painel={unidade.tipo} blocos={[
        { id: 'kpi_matriculados', titulo: 'Alunos matriculados', tamanho: 'P', render: () => (
          <StatCard rotulo="Alunos matriculados" icone={Users} carregando={carregando} valor={fmtInt(r?.alunos_matriculados)} variante="destaque"
            detalhe={r && <>{fmtInt(r.alunos_em_turma)} em turma · +{fmtInt(r.novos_alunos)} no período</>} onClick={() => { setSomenteRisco(false); ir(refAlunos); }} />
        ) },
        { id: 'kpi_ativos', titulo: 'Alunos ativos', tamanho: 'P', render: () => (
          <StatCard rotulo="Alunos ativos" icone={UserCheck} tom="bom" carregando={carregando} valor={fmtInt(r?.alunos_ativos)}
            detalhe={r && <>{fmtInt(r.desistencias)} desistência(s) · evasão {fmtPct(r.taxa_evasao_pct)}</>} />
        ) },
        { id: 'kpi_frequencia', titulo: 'Frequência dos alunos', tamanho: 'P', render: () => (
          <StatCard rotulo="Frequência dos alunos" icone={Percent} tom={tomFrequencia(r?.frequencia_pct, minimo)} carregando={carregando} valor={fmtPct(r?.frequencia_pct)}
            variante="primaria" detalhe={r && <>{fmtInt(r.alunos_em_risco)} aluno(s) abaixo de {minimo}%</>} onClick={() => { setSomenteRisco(true); ir(refAlunos); }} />
        ) },
        { id: 'kpi_turmas', titulo: 'Turmas ativas', tamanho: 'P', render: () => (
          <StatCard rotulo="Turmas ativas" icone={School} carregando={carregando} valor={fmtInt(r?.turmas_ativas)}
            detalhe={r && <>{fmtInt(r.turmas_planejadas)} planejada(s) · {fmtInt(r.turmas_atrasadas)} com aula atrasada</>} onClick={() => ir(refTurmas)} />
        ) },
        { id: 'kpi_aulas_formacao', titulo: 'Aulas para formação', tamanho: 'P', render: () => (
          <StatCard rotulo="Aulas para formação" icone={BookOpenCheck} carregando={carregando} valor={fmtInt(r?.aulas_restantes_formacao)}
            detalhe="aulas previstas ainda sem ata nas turmas abertas" onClick={() => ir(refTurmas)} />
        ) },
        { id: 'kpi_formaturas', titulo: 'Formaturas em 60 dias', tamanho: 'P', render: () => (
          <StatCard rotulo="Formaturas em 60 dias" icone={GraduationCap} tom={r?.turmas_prazo_vencido ? 'alerta' : 'padrao'} carregando={carregando} valor={fmtInt(r?.formaturas_60d)}
            detalhe={r && (r.turmas_prazo_vencido ? <span className="text-amber-300">{fmtInt(r.turmas_prazo_vencido)} turma(s) com prazo vencido</span> : 'nenhuma turma com prazo vencido')} onClick={() => ir(refTurmas)} />
        ) },
        { id: 'kpi_licencas', titulo: 'Licenças disponíveis', tamanho: 'P', render: () => (
          <StatCard rotulo="Licenças disponíveis" icone={KeyRound} carregando={carregando} valor={fmtInt(r?.licencas_disponiveis)}
            detalhe={r && <>{fmtInt(r.licencas_vendidas)} vendidas · distribuição {fmtPct(r.taxa_distribuicao_licencas_pct)}</>} />
        ) },
        { id: 'kpi_professores', titulo: ehPolo ? 'Professores e escolas' : 'Professores ativos', tamanho: 'P', render: () => (
          <StatCard rotulo={ehPolo ? 'Professores e escolas' : 'Professores ativos'} icone={UsersRound} carregando={carregando}
            valor={ehPolo ? <>{fmtInt(r?.professores_ativos)} <span className="text-base font-semibold text-slate-400">/ {fmtInt(r?.escolas_ativas)} escola(s)</span></> : fmtInt(r?.professores_ativos)}
            detalhe="clique para ver os professores" onClick={() => ir(refProfessores)} />
        ) },
        { id: 'cronograma', titulo: 'Cumprimento do cronograma', tamanho: 'G', render: () => (
          <Secao icone={ClipboardCheck} titulo="Cumprimento do cronograma" subtitulo="Aulas previstas até hoje dentro do período">
          {carregando ? <Carregando /> : r && (
            <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
              <Mini rotulo="Previstas" valor={fmtInt(r.aulas_previstas_periodo)} />
              <Mini rotulo="Cumpridas" valor={fmtInt(r.aulas_cumpridas_periodo)} />
              <Mini rotulo="Cumprimento" valor={fmtPct(r.cumprimento_aulas_pct)} tom={r.cumprimento_aulas_pct === null ? 'padrao' : r.cumprimento_aulas_pct < 80 ? 'alerta' : 'bom'} />
              <Mini rotulo="Aulas dadas" valor={fmtInt(r.aulas_ministradas_periodo)} detalhe="todas as atas" />
              <Mini rotulo="Horas de aula" valor={`${fmtInt(Math.round(r.horas_ministradas_periodo))}h`} />
            </div>
          )}
        </Secao>
        ) },
        { id: 'alertas', titulo: 'Alertas', tamanho: 'G', render: () => (
          <Secao icone={AlertTriangle} titulo="Alertas">
          <ul className="space-y-2 text-sm">
            {r && r.turmas_atrasadas > 0 && <li className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-2 text-amber-100">{fmtInt(r.turmas_atrasadas)} turma(s) com aulas passadas sem ata.</li>}
            {r && r.turmas_prazo_vencido > 0 && <li className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-2 text-rose-100">{fmtInt(r.turmas_prazo_vencido)} turma(s) passaram do prazo de formação e não foram concluídas.</li>}
            {r && r.alunos_em_risco > 0 && <li className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-2 text-rose-100">{fmtInt(r.alunos_em_risco)} aluno(s) com frequência abaixo de {minimo}%.</li>}
            {alertasLicencas.map((a, i) => (
              <li key={i} className={`rounded-lg border p-2 ${a.nivel === 'vermelho' ? 'border-rose-500/30 bg-rose-500/10 text-rose-100' : 'border-amber-500/30 bg-amber-500/10 text-amber-100'}`}>
                <strong>{a.referencia_nome}:</strong> {a.mensagem}
              </li>
            ))}
            {r && !r.turmas_atrasadas && !r.turmas_prazo_vencido && !r.alunos_em_risco && !alertasLicencas.length && (
              <li className="text-slate-500">Nenhum alerta no momento.</li>
            )}
          </ul>
        </Secao>
        ) },
        { id: 'serie_matriculas', titulo: 'Matrículas e desistências', descricao: 'Últimos 12 meses', tamanho: 'G', tamanhos: ['G', 'inteiro'], render: () => (
          serie === null ? <Carregando /> : (
            <GraficoBarrasMensal titulo="Matrículas e desistências" subtitulo="Últimos 12 meses" dados={serie}
              series={[{ chave: 'novos_alunos', rotulo: 'Novos alunos' }, { chave: 'desistencias', rotulo: 'Desistências' }]} />
          )
        ) },
        { id: 'serie_frequencia', titulo: 'Frequência mensal', descricao: 'Últimos 12 meses', tamanho: 'G', tamanhos: ['G', 'inteiro'], render: () => (
          serie === null ? <Carregando /> : (
            <LinhaSuave titulo="Frequência mensal" subtitulo={`Presença nas chamadas · mínimo ${minimo}%`} dados={serie}
              series={[{ chave: 'frequencia_pct', rotulo: 'Frequência' }]} formatar={(v) => fmtPct(v, 0)}
              detalhe={(l) => `${fmtInt(Number(l.aulas))} aula(s) no mês`} />
          )
        ) },
        { id: 'escolas', titulo: 'Escolas do polo', tamanho: 'inteiro', tamanhos: ['inteiro'], disponivel: ehPolo, render: () => (
          <Secao icone={Building2} titulo="Escolas do polo" subtitulo="Clique em uma escola para filtrar todo o painel"
          extra={escolaId && <button type="button" onClick={() => filtrarEscola('')} className="text-xs font-semibold text-nexus-yellow hover:underline">Ver todas</button>}>
          {escolas === null ? <Carregando /> : escolas.length === 0 ? <Vazio>Nenhuma escola cadastrada neste polo.</Vazio> : (
            <div className={tabela.wrap}>
              <table className={tabela.table}>
                <thead>
                  <tr>
                    <th className={tabela.th}>Escola</th><th className={tabela.th}>Matriculados</th><th className={tabela.th}>Ativos</th>
                    <th className={tabela.th}>Frequência</th><th className={tabela.th}>Turmas ativas</th><th className={tabela.th}>Aulas p/ formação</th>
                    <th className={tabela.th}>Próx. formatura</th><th className={tabela.th}>Licenças</th>
                  </tr>
                </thead>
                <tbody>
                  {escolas.map((e) => (
                    <tr key={e.id} onClick={() => filtrarEscola(e.id)} className={`cursor-pointer hover:bg-slate-800/40 ${e.id === escolaId ? 'bg-nexus-yellow/5' : ''}`}>
                      <td className={tabela.td}>
                        <button type="button" className="text-left font-semibold text-white hover:text-nexus-yellow" onClick={(ev) => { ev.stopPropagation(); filtrarEscola(e.id); }}>{e.nome}</button>
                        <p className="text-[11px] text-slate-500">{[e.cidade, e.status !== 'ativo' && e.status].filter(Boolean).join(' · ')}</p>
                      </td>
                      <td className={tabela.td}>{fmtInt(e.alunos_matriculados)}</td>
                      <td className={tabela.td}>{fmtInt(e.alunos_ativos)}</td>
                      <td className={`${tabela.td} ${tomFrequencia(e.frequencia_pct, minimo) === 'perigo' ? 'text-rose-300' : ''}`}>{fmtPct(e.frequencia_pct)}</td>
                      <td className={tabela.td}>{fmtInt(e.turmas_ativas)}</td>
                      <td className={tabela.td}>{fmtInt(e.aulas_restantes_formacao)}</td>
                      <td className={tabela.td}>{fmtData(e.proxima_formatura)}</td>
                      <td className={tabela.td}>{fmtInt(e.licencas_disponiveis)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Secao>
        ) },
        { id: 'turmas', titulo: 'Turmas e prazos de formação', tamanho: 'inteiro', tamanhos: ['inteiro'], render: () => (
          <div ref={refTurmas} className="h-full scroll-mt-4">
        <Secao icone={GraduationCap} titulo="Turmas e prazos de formação" subtitulo="Aulas que faltam para cada turma se formar e o prazo de término">
          {proximasFormaturas.length > 0 && (
            <div className="mb-4 flex flex-wrap gap-2">
              {proximasFormaturas.map((t) => (
                <span key={t.id} className="rounded-full border border-nexus-yellow/30 bg-nexus-yellow/10 px-3 py-1 text-xs text-nexus-yellow">
                  🎓 {t.codigo || t.nome} · {t.dias_para_formacao === 0 ? 'hoje' : `em ${t.dias_para_formacao} dia(s)`} · {t.aulas_restantes} aula(s) restante(s)
                </span>
              ))}
            </div>
          )}
          {turmas === null ? <Carregando /> : <ListaTurmasFormacao turmas={turmas} mostrarEscola={ehPolo && !escolaId} frequenciaMinima={minimo} />}
        </Secao>
      </div>
        ) },
        { id: 'calendario', titulo: 'Calendário de aulas', tamanho: 'inteiro', tamanhos: ['G', 'inteiro'], render: () => (
          <CalendarioAulas largo titulo="Calendário de aulas" {...(ehPolo ? { polo_id: unidade.id, escola_id: escolaId } : { escola_id: unidade.id })} />
        ) },
        { id: 'professores', titulo: 'Professores', tamanho: 'inteiro', tamanhos: ['inteiro'], render: () => (
          <div ref={refProfessores} className="h-full scroll-mt-4">
        <Secao icone={UsersRound} titulo="Professores" subtitulo="Aulas e horas no período. Clique em um professor para ver perfil, materiais, atas e chamadas.">
          <ListaProfessores unidade={unidade} periodo={periodo} escolaId={escolaId} minimo={minimo} />
        </Secao>
      </div>
        ) },
        { id: 'alunos', titulo: ehPolo ? 'Alunos do polo' : 'Lista de alunos da escola', tamanho: 'inteiro', tamanhos: ['inteiro'], render: () => (
          <div ref={refAlunos} className="h-full scroll-mt-4">
        <Secao icone={Users} titulo={ehPolo ? 'Alunos do polo' : 'Lista de alunos da escola'} subtitulo="Frequência e faltas no período selecionado">
          <ListaAlunos unidade={unidade} periodo={periodo} escolaId={escolaId} minimo={minimo} mostrarEscola={ehPolo && !escolaId} somenteRiscoInicial={somenteRisco} />
        </Secao>
      </div>
        ) },
      ]} />
    </div>
  );
};
