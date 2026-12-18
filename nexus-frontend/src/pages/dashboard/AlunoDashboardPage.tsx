import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Award, BookMarked, BookOpen, CalendarClock, CheckCircle2, GraduationCap, KeyRound, Percent, Star,
} from 'lucide-react';
import { useAuthStore } from '@/stores/authStore';
import { CalendarioAulas } from '@/components/calendario/CalendarioMensal';
import { Banner, BarraProgresso, Carregando, Erro, Secao, StatCard, Vazio, tomFrequencia } from '@/components/dashboard/DashboardUI';
import { textoPrazo } from '@/components/dashboard/ListaTurmasFormacao';
import { dashboardsApi } from '@/features/dashboards/api';
import { ResumoAluno } from '@/types/dashboards';
import { PainelBlocos } from '@/features/dashboards/blocos/PainelBlocos';
import { fmtData, fmtInt, fmtPct } from './admin/formato';

const fmtNota = (v: number | null) => (v === null || v === undefined ? '—' : new Intl.NumberFormat('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 }).format(v));
const diaSemana = (iso: string) => new Date(`${iso}T00:00:00`).toLocaleDateString('pt-BR', { weekday: 'short' });

export const AlunoDashboardPage: React.FC = () => {
  const { user } = useAuthStore();
  const [dados, setDados] = useState<ResumoAluno | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [versao, setVersao] = useState(0);

  useEffect(() => {
    let vivo = true;
    setErro(null);
    dashboardsApi.aluno()
      .then((d) => vivo && setDados(d))
      .catch((e) => vivo && setErro(e?.response?.status === 404 ? 'Seu usuário ainda não tem cadastro de aluno.' : 'Não foi possível carregar seu painel.'));
    return () => { vivo = false; };
  }, [versao]);

  const banner = (
    <Banner
      titulo={`Olá, ${user?.nome || 'aluno'}!`}
      subtitulo={dados
        ? [dados.aluno.numero_matricula && `Matrícula ${dados.aluno.numero_matricula}`, dados.aluno.polo_nome && `Polo ${dados.aluno.polo_nome}`, dados.aluno.escola_nome && `Escola ${dados.aluno.escola_nome}`, dados.aluno.modalidade === 'ead' && 'EAD'].filter(Boolean).join(' · ')
        : 'Seu progresso, frequência, próximas aulas e certificados.'}
      onRecarregar={() => setVersao((v) => v + 1)}
      carregando={!dados && !erro}
    >
      <Link to="/aluno/disciplinas" className="flex items-center gap-1.5 rounded-xl bg-nexus-yellow px-4 py-2.5 text-xs font-bold text-ink shadow-lg hover:bg-nexus-yellow-hover">
        <BookOpen className="h-4 w-4" /> Minhas disciplinas
      </Link>
    </Banner>
  );

  if (erro) return <div className="max-w-7xl space-y-6">{banner}<Erro>{erro}</Erro></div>;
  if (!dados) return <div className="max-w-7xl space-y-6">{banner}<Carregando /></div>;

  const minimo = dados.frequencia_minima_pct;
  const turmaPrincipal = dados.turmas.find((t) => t.situacao === 'em_andamento') || dados.turmas[0];
  const emRisco = dados.por_disciplina.filter((d) => d.em_risco);

  return (
    <div className="max-w-7xl space-y-6">
      {banner}

      {emRisco.length > 0 && (
        <Erro>
          Atenção: sua frequência está abaixo de {minimo}% em {emRisco.map((d) => d.disciplina_nome).join(', ')}. Procure a coordenação para não reprovar por falta.
        </Erro>
      )}

      <PainelBlocos painel="aluno" blocos={[
        { id: 'kpi_frequencia', titulo: 'Minha frequência', tamanho: 'P', render: () => (
          <StatCard variante="destaque" rotulo="Minha frequência" icone={Percent} valor={fmtPct(dados.frequencia_pct)} tom={tomFrequencia(dados.frequencia_pct, minimo)}
          detalhe={<>{fmtInt(dados.presencas)} presenças · {fmtInt(dados.faltas)} faltas · mínimo {minimo}%</>} />
        ) },
        { id: 'kpi_progresso', titulo: 'Progresso do curso', tamanho: 'P', render: () => (
          <StatCard variante="primaria" rotulo="Progresso do curso" icone={GraduationCap} valor={fmtPct(turmaPrincipal?.andamento_pct ?? null, 0)}
          detalhe={turmaPrincipal ? <>{fmtInt(turmaPrincipal.aulas_cumpridas)} de {fmtInt(turmaPrincipal.aulas_previstas)} aulas · {textoPrazo(turmaPrincipal)}</> : 'Sem turma vinculada'} />
        ) },
        { id: 'kpi_media', titulo: 'Média geral', tamanho: 'P', render: () => (
          <StatCard rotulo="Média geral" icone={Star} valor={fmtNota(dados.media_geral)}
          detalhe={<>{fmtInt(dados.disciplinas_aprovadas)} aprovada(s) · {fmtInt(dados.disciplinas_cursando)} cursando</>} />
        ) },
        { id: 'kpi_certificados', titulo: 'Certificados emitidos', tamanho: 'P', render: () => (
          <StatCard rotulo="Certificados" icone={Award} valor={fmtInt(dados.certificados_total)} detalhe={dados.certificados_total ? 'emitidos' : 'nenhum emitido ainda'} />
        ) },
        { id: 'frequencia_disciplina', titulo: 'Frequência por disciplina', tamanho: 'G', render: () => (
          <Secao icone={Percent} titulo="Frequência por disciplina" subtitulo={`A linha marca o mínimo de ${minimo}%`}>
          {dados.por_disciplina.length === 0 ? <Vazio>Nenhuma chamada registrada ainda.</Vazio> : (
            <ul className="space-y-3">
              {dados.por_disciplina.map((d) => (
                <li key={`${d.disciplina_id}-${d.turma_id}`}>
                  <div className="mb-1 flex items-baseline justify-between gap-2 text-sm">
                    <span className="truncate font-semibold text-white">{d.disciplina_nome}</span>
                    <span className={`font-bold ${d.em_risco ? 'text-rose-300' : 'text-white'}`}>{fmtPct(d.frequencia_pct)}</span>
                  </div>
                  <BarraProgresso valor={d.frequencia_pct} marca={minimo} tom={tomFrequencia(d.frequencia_pct, minimo)} rotulo={`Frequência ${d.disciplina_nome}`} />
                  <p className="mt-1 text-[11px] text-slate-500">
                    {fmtInt(d.presencas)} presença(s) · {fmtInt(d.faltas)} falta(s)
                    {d.faltas_restantes !== null && (
                      d.faltas_restantes > 0
                        ? <> · <span className="text-slate-300">pode faltar mais {d.faltas_restantes} aula(s)</span></>
                        : <> · <span className="text-rose-300">limite de faltas atingido</span></>
                    )}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </Secao>
        ) },
        { id: 'proximas_aulas', titulo: 'Próximas aulas', descricao: 'Próximos 14 dias', tamanho: 'G', render: () => (
          <Secao icone={CalendarClock} titulo="Próximas aulas" subtitulo="Próximos 14 dias">
          {dados.proximas_aulas.length === 0 ? <Vazio>Nenhuma aula prevista nos próximos dias.</Vazio> : (
            <ul className="max-h-96 space-y-1.5 overflow-y-auto pr-1">
              {dados.proximas_aulas.map((a, i) => (
                <li key={i} className="flex items-center gap-3 rounded-xl border border-slate-800 bg-slate-950/40 p-2.5">
                  <div className="w-14 shrink-0 rounded-lg bg-slate-800 py-1 text-center">
                    <p className="text-[10px] uppercase text-slate-400">{diaSemana(a.data_prevista)}</p>
                    <p className="text-sm font-black text-white">{a.data_prevista.slice(8, 10)}/{a.data_prevista.slice(5, 7)}</p>
                  </div>
                  <div className="min-w-0 text-sm">
                    <p className="truncate font-semibold text-white">{a.disciplina_nome}</p>
                    <p className="truncate text-xs text-slate-500">{a.turma_nome}{a.horario_inicio ? ` · ${a.horario_inicio.slice(0, 5)}` : ''}{a.local_aulas ? ` · ${a.local_aulas}` : ''}</p>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Secao>
        ) },
        { id: 'turmas', titulo: 'Minhas turmas', tamanho: 'inteiro', tamanhos: ['G', 'inteiro'], render: () => (
          <Secao icone={GraduationCap} titulo="Minhas turmas" subtitulo="Andamento até a formação">
        {dados.turmas.length === 0 ? <Vazio>Você ainda não está matriculado em uma turma.</Vazio> : (
          <div className="grid gap-3 md:grid-cols-2">
            {dados.turmas.map((t) => (
              <div key={t.id} className="rounded-xl border border-slate-800 bg-slate-950/40 p-4">
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <p className="truncate font-bold text-white">{t.curso_nome || t.nome}</p>
                    <p className="text-xs text-slate-500">{t.codigo || t.nome}{t.turno ? ` · ${t.turno}` : ''}</p>
                  </div>
                  {t.situacao === 'concluida' && <CheckCircle2 className="h-5 w-5 shrink-0 text-emerald-400" aria-label="Concluída" />}
                </div>
                <div className="mt-3 flex items-center gap-2">
                  <div className="flex-1"><BarraProgresso valor={t.andamento_pct} tom={t.situacao === 'concluida' ? 'bom' : undefined} /></div>
                  <span className="text-xs font-semibold text-white">{fmtPct(t.andamento_pct, 0)}</span>
                </div>
                <p className="mt-2 text-xs text-slate-400">
                  {fmtInt(t.aulas_cumpridas)} de {fmtInt(t.aulas_previstas)} aulas · faltam <strong className="text-white">{fmtInt(t.aulas_restantes)}</strong>
                </p>
                <p className="mt-0.5 text-xs text-slate-400">
                  🎓 Previsão de formatura: <strong className="text-white">{fmtData(t.data_fim)}</strong> <span className="text-slate-500">({textoPrazo(t)})</span>
                </p>
              </div>
            ))}
          </div>
        )}
      </Secao>
        ) },
        { id: 'calendario', titulo: 'Calendário das minhas aulas', tamanho: 'inteiro', tamanhos: ['G', 'inteiro'], render: () => (
          <CalendarioAulas escopo="aluno" titulo="Calendário das minhas aulas" largo />
        ) },
        { id: 'licencas', titulo: 'Licenças e livros ativos', tamanho: 'G', render: () => (
          <Secao icone={KeyRound} titulo="Licenças e livros ativos">
          {dados.licencas.length === 0 ? <Vazio>Nenhuma licença ativa.</Vazio> : (
            <ul className="space-y-1.5">
              {dados.licencas.map((l) => (
                <li key={l.id} className="flex items-center justify-between gap-2 rounded-xl border border-slate-800 bg-slate-950/40 p-2.5 text-sm">
                  <span className="flex min-w-0 items-center gap-2"><BookMarked className="h-4 w-4 shrink-0 text-nexus-yellow" /><span className="truncate text-white">{l.disciplina_nome || 'Licença'}</span></span>
                  <span className="shrink-0 text-xs text-slate-500">{l.numero_licenca || ''}{l.ativada_em ? ` · desde ${fmtData(l.ativada_em)}` : ''}</span>
                </li>
              ))}
            </ul>
          )}
        </Secao>
        ) },
        { id: 'certificados', titulo: 'Certificados', tamanho: 'G', render: () => (
          <Secao icone={Award} titulo="Certificados">
          {dados.certificados.length === 0 ? <Vazio>Seus certificados aparecerão aqui quando forem emitidos.</Vazio> : (
            <ul className="space-y-1.5">
              {dados.certificados.map((c) => (
                <li key={c.id} className="flex items-center justify-between gap-2 rounded-xl border border-slate-800 bg-slate-950/40 p-2.5 text-sm">
                  <span className="truncate text-white">{c.curso_nome || 'Certificado'}</span>
                  <span className="flex shrink-0 items-center gap-3 text-xs text-slate-500">
                    {fmtData(c.emitido_em)}
                    {c.url_arquivo && <a href={c.url_arquivo} target="_blank" rel="noopener noreferrer" className="text-nexus-yellow hover:underline">Abrir</a>}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </Secao>
        ) },
      ]} />
    </div>
  );
};
