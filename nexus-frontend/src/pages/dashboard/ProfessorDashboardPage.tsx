import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { CalendarClock, CalendarRange, ClipboardList } from 'lucide-react';
import { useAuthStore } from '@/stores/authStore';
import { CalendarioAulas } from '@/components/calendario/CalendarioMensal';
import { Banner, Secao, Vazio } from '@/components/dashboard/DashboardUI';
import { ProfessorPainel } from '@/components/dashboard/ProfessorPainel';
import { AtalhosPeriodo, resolverPeriodo } from '@/components/filters/AtalhosPeriodo';
import { PeriodoFiltros, useFiltrosUrl } from '@/components/filters/PeriodoFiltros';
import { ProfessorDetalhe } from '@/types/dashboards';
import { dashboardsApi } from '@/features/dashboards/api';
import { PainelBlocos } from '@/features/dashboards/blocos/PainelBlocos';
import { fmtData } from './admin/formato';

const diaSemana = (iso: string) => new Date(`${iso}T00:00:00`).toLocaleDateString('pt-BR', { weekday: 'short' });

export const ProfessorDashboardPage: React.FC = () => {
  const { user } = useAuthStore();
  const { filtros } = useFiltrosUrl();
  const periodo = useMemo(() => resolverPeriodo(filtros), [filtros]);
  const [detalhe, setDetalhe] = useState<ProfessorDetalhe | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [versao, setVersao] = useState(0);

  // Carregado aqui (e não no ProfessorPainel) para "Próximas aulas" funcionar mesmo com o painel oculto.
  useEffect(() => {
    let vivo = true;
    setErro(null);
    setDetalhe(null);
    dashboardsApi.professorDetalhe('me', periodo)
      .then((d) => vivo && setDetalhe(d))
      .catch((e) => vivo && setErro(e?.response?.status === 404 ? 'Cadastro de professor não encontrado para este usuário.' : 'Não foi possível carregar os dados do professor.'));
    return () => { vivo = false; };
  }, [periodo.data_inicio, periodo.data_fim, versao]); // eslint-disable-line react-hooks/exhaustive-deps
  // Professor EAD não usa o Diário: a presença é o avanço do aluno no AVA.
  const professorEad = user?.professor_tipo === 'ead';

  return (
    <div className="max-w-7xl space-y-6">
      <Banner
        titulo={`Olá, ${user?.nome || 'Professor'}!`}
        subtitulo="Suas aulas e horas, presença por matéria, atas, materiais e chamadas no período escolhido."
        onRecarregar={() => setVersao((v) => v + 1)}
      >
        {!professorEad && <Link to="/professor/aulas" className="flex items-center gap-1.5 rounded-xl bg-nexus-yellow px-4 py-2.5 text-xs font-bold text-ink shadow-lg hover:bg-nexus-yellow-hover">
          <ClipboardList className="h-4 w-4" /> Diário de Aulas
        </Link>}
      </Banner>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="flex items-center gap-2 text-sm text-slate-300">
          <CalendarRange className="h-4 w-4 text-nexus-yellow" />
          <strong className="text-white">{fmtData(periodo.data_inicio)} a {fmtData(periodo.data_fim)}</strong>
          {periodo.padrao && <span className="text-slate-500">(padrão: últimos 30 dias)</span>}
        </p>
        <AtalhosPeriodo />
      </div>
      <PeriodoFiltros mostrarUnidade={false} />

      <PainelBlocos painel="professor" blocos={[
        { id: 'proximas_aulas', titulo: 'Próximas aulas', descricao: 'Próximos 7 dias', tamanho: 'G', render: () => (
          <Secao icone={CalendarClock} titulo="Próximas aulas" subtitulo="Próximos 7 dias" to={professorEad ? undefined : '/professor/aulas'} acao={professorEad ? undefined : 'Registrar aula'}>
          {!detalhe ? <p className="text-sm text-slate-500">Carregando...</p> : detalhe.proximas_aulas.length === 0 ? <Vazio>Nenhuma aula prevista para os próximos 7 dias.</Vazio> : (
            <ul className="max-h-80 space-y-1.5 overflow-y-auto pr-1">
              {detalhe.proximas_aulas.map((a) => (
                <li key={a.id} className="flex items-center gap-3 rounded-xl border border-slate-800 bg-slate-950/40 p-2.5">
                  <div className="w-14 shrink-0 rounded-lg bg-slate-800 py-1 text-center">
                    <p className="text-[10px] uppercase text-slate-400">{diaSemana(a.data_prevista)}</p>
                    <p className="text-sm font-black text-white">{a.data_prevista.slice(8, 10)}/{a.data_prevista.slice(5, 7)}</p>
                  </div>
                  <div className="min-w-0 text-sm">
                    <p className="truncate font-semibold text-white">{a.disciplina_nome}</p>
                    <p className="truncate text-xs text-slate-500">
                      {a.turma_nome} · aula {a.numero}{a.horario_inicio ? ` · ${a.horario_inicio.slice(0, 5)}` : ''}{a.local_aulas ? ` · ${a.local_aulas}` : ''}
                    </p>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Secao>
        ) },
        { id: 'calendario', titulo: 'Meu calendário', tamanho: 'G', tamanhos: ['G', 'inteiro'], render: () => <CalendarioAulas escopo="professor" titulo="Meu calendário" /> },
        { id: 'painel', titulo: 'Aulas, presença, atas e materiais', tamanho: 'inteiro', tamanhos: ['inteiro'], render: () => (
          <ProfessorPainel professorId="me" periodo={periodo} completo detalhe={detalhe} erroExterno={erro} />
        ) },
      ]} />
    </div>
  );
};
