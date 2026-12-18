import React from 'react';
import { Routes, Route, Navigate } from 'react-router-dom';
<<<<<<< HEAD
import { EsqueciSenhaPage } from '@/features/auth/pages/EsqueciSenhaPage';
import { RedefinirSenhaPage } from '@/features/auth/pages/RedefinirSenhaPage';
import { RequireRole } from '@/components/guards/RequireRole';
import { RequireModulo } from '@/components/guards/RequireModulo';
import { RequireAlunoEad, SemAlunoEad } from '@/components/guards/RequireAlunoEad';
import { AvaConteudoPage } from '@/features/ava/pages/admin/AvaConteudoPage';
import { AvaDisciplinaEditorPage } from '@/features/ava/pages/admin/AvaDisciplinaEditorPage';
import { AvaHomePage } from '@/features/ava/pages/aluno/AvaHomePage';
import { AvaDisciplinaPage } from '@/features/ava/pages/aluno/AvaDisciplinaPage';
import { AvaConquistasPage } from '@/features/ava/pages/aluno/AvaConquistasPage';
import { AvaRankingPage } from '@/features/ava/pages/aluno/AvaRankingPage';
import { TreinamentosAdminPage } from '@/features/ava/pages/admin/TreinamentosAdminPage';
import { TreinamentoEditorPage } from '@/features/ava/pages/admin/TreinamentoEditorPage';
import { TreinamentosCatalogoPage } from '@/features/ava/pages/treinamentos/TreinamentosCatalogoPage';
import { ValidarCertificadoPage } from '@/features/ava/pages/treinamentos/ValidarCertificadoPage';
import { treinamentoPlayerApi, treinamentosApi } from '@/features/ava/treinamentosApi';
import { AppLayout } from '@/components/layout/AppLayout';
import { AdminDashboardPage } from '@/pages/dashboard/AdminDashboardPage';
import { PoloDashboardPage } from '@/pages/dashboard/PoloDashboardPage';
import { EscolaDashboardPage } from '@/pages/dashboard/EscolaDashboardPage';
import { ProfessorDashboardPage } from '@/pages/dashboard/ProfessorDashboardPage';
import { ProfessorCalendarioPage } from '@/pages/dashboard/ProfessorCalendarioPage';
import { MateriaisSalaAulaPage } from '@/features/alunos/pages/MateriaisSalaAulaPage';
import { AlunoDashboardPage } from '@/pages/dashboard/AlunoDashboardPage';
import { ModulePlaceholderPage } from '@/pages/dashboard/ModulePlaceholderPage';
import { UsuariosInternosPage } from '@/features/admin/pages/UsuariosInternosPage';
import { UsuarioFichaPage } from '@/features/admin/pages/UsuarioFichaPage';
import { LogsAuditoriaPage } from '@/features/admin/pages/LogsAuditoriaPage';
import { ConfiguracoesPage } from '@/features/admin/pages/ConfiguracoesPage';
import { ExecucoesBatchPage } from '@/features/admin/pages/ExecucoesBatchPage';
import { LicencasPage } from '@/features/licencas/pages/LicencasPage';
import { PolosEscolasPage } from '@/features/polos_escolas/pages/PolosEscolasPage';
import { EscolasPage } from '@/features/polos_escolas/pages/EscolasPage';
import { LicencasEscolaPage } from '@/features/licencas/pages/LicencasEscolaPage';
import { AlunosPage } from '@/features/alunos/pages/AlunosPage';
import { AlunoFichaPage } from '@/features/alunos/pages/AlunoFichaPage';
import { PerfilAlunoPage } from '@/features/alunos/pages/PerfilAlunoPage';
import { MinhaFichaPage } from '@/features/perfil/MinhaFichaPage';
import { TurmasPage } from '@/features/turmas/pages/TurmasPage';
import { TurmaDetalhePage } from '@/features/turmas/pages/TurmaDetalhePage';
import { NovaTurmaPage } from '@/features/turmas/pages/NovaTurmaPage';
import { CalendariosPage } from '@/features/carga_horaria/pages/CalendariosPage';
import { ProfessoresPage } from '@/features/professores/pages/ProfessoresPage';
import { MinhasDisciplinasPage as MinhasDisciplinasProfessorPage } from '@/features/professores/pages/MinhasDisciplinasPage';
import { MaterialApoioPage } from '@/features/professores/pages/MaterialApoioPage';
import { RequireProfessorEad } from '@/components/guards/RequireProfessorEad';
import { PresencasPage } from '@/features/presencas/pages/PresencasPage';
import { MinhasPresencasPage } from '@/features/presencas/pages/MinhasPresencasPage';
import { FrequenciaUnidadePage } from '@/features/presencas/pages/FrequenciaUnidadePage';
import { DiarioAulasPage } from '@/features/aulas/pages/DiarioAulasPage';
import { AulasAuditoriaPage } from '@/features/aulas/pages/AulasAuditoriaPage';
import { CursosPage } from '@/features/cursos/pages/CursosPage';
import { CursoDetalhePage } from '@/features/cursos/pages/CursoDetalhePage';
import { DisciplinaDetalhePage } from '@/features/cursos/pages/DisciplinaDetalhePage';
import { DisciplinasPage } from '@/features/cursos/pages/DisciplinasPage';
import { TransferenciasPage } from '@/features/transferencias/pages/TransferenciasPage';
import { MinhasDisciplinasPage } from '@/features/alunos/pages/MinhasDisciplinasPage';
import { AoVivoListaPage } from '@/features/ao_vivo/pages/AoVivoListaPage';
import { AlunoAoVivoPage } from '@/features/ao_vivo/pages/AlunoAoVivoPage';
import { ROTA_PAINEL_CANAL } from '@/features/ao_vivo/conexaoYoutube';
import { IncluirAvaPage } from '@/features/ao_vivo/pages/IncluirAvaPage';
import { RealizarAvaliacaoPage } from '@/features/avaliacoes/pages/RealizarAvaliacaoPage';
import { SolicitacoesEscolaPage } from '@/features/solicitacoes/pages/SolicitacoesEscolaPage';
import { SolicitacoesPoloPage } from '@/features/solicitacoes/pages/SolicitacoesPoloPage';
import { NotasProfessorPage } from '@/features/notas_historico/pages/NotasProfessorPage';
import { HistoricoAlunoPage } from '@/features/notas_historico/pages/HistoricoAlunoPage';
import { LojaEadPage } from '@/features/ead_vendas/pages/LojaEadPage';
import { GestaoMatriculasEadPage } from '@/features/ead_vendas/pages/admin/GestaoMatriculasEadPage';
import { TurmaEadPage } from '@/features/ead_vendas/pages/TurmaEadPage';
import { CursoLivrePage } from '@/features/ead_vendas/pages/CursoLivrePage';
import { LandingPage } from '@/features/landing/LandingPage';
import { PrivacidadePage } from '@/features/landing/PrivacidadePage';
import { GatewaysPage } from '@/features/financeiro/pages/GatewaysPage';
import { PagamentosPage } from '@/features/financeiro/pages/PagamentosPage';
import { MeusPedidosPage } from '@/features/financeiro/pages/MeusPedidosPage';
import { PedidosPage } from '@/features/financeiro/pages/PedidosPage';
import { EstoquePage } from '@/features/financeiro/pages/EstoquePage';
import { ComprarLicencasPage } from '@/features/financeiro/pages/ComprarLicencasPage';
import { LogisticaPage } from '@/features/financeiro/pages/LogisticaPage';
import { RegrasPagamentoPage } from '@/features/financeiro/pages/RegrasPagamentoPage';
import { CuponsPage } from '@/features/financeiro/pages/CuponsPage';
import { VendasPage } from '@/features/financeiro/pages/VendasPage';
import { FinanceiroDashboardPage } from '@/pages/dashboard/FinanceiroDashboardPage';
import { LogisticaDashboardPage } from '@/pages/dashboard/LogisticaDashboardPage';
import { ChatPage } from '@/features/chat/pages/ChatPage';
import { ChatAdminPage } from '@/features/chat/pages/ChatAdminPage';
import { CentralEstagioAdminPage } from '@/features/estagios/pages/CentralEstagioAdminPage';
import { CentralEstagioAlunoPage } from '@/features/estagios/pages/CentralEstagioAlunoPage';
import { FeedPage } from '@/features/comunicacao/pages/FeedPage';
import { FeedPostPage } from '@/features/comunicacao/pages/FeedPostPage';
import { ModeracaoFeedPage } from '@/features/comunicacao/pages/ModeracaoFeedPage';
import { AvisosAdminPage } from '@/features/comunicacao/pages/AvisosAdminPage';
import { useAuthStore } from '@/stores/authStore';

=======
import { RequireRole } from '@/components/guards/RequireRole';
import { RequireModulo } from '@/components/guards/RequireModulo';
import { RequireAlunoEad, SemAlunoEad } from '@/components/guards/RequireAlunoEad';
import { treinamentoPlayerApi, treinamentosApi } from '@/features/ava/treinamentosApi';
import { AppLayout } from '@/components/layout/AppLayout';
import { RequireProfessorEad } from '@/components/guards/RequireProfessorEad';
import { ROTA_PAINEL_CANAL } from '@/features/ao_vivo/conexaoYoutube';
import { LandingPage } from '@/features/landing/LandingPage';
import { useAuthStore } from '@/stores/authStore';

// Cada página vira um pedaço separado do bundle, baixado só ao abrir a rota.
const EsqueciSenhaPage = React.lazy(() => import('@/features/auth/pages/EsqueciSenhaPage').then((m) => ({ default: m.EsqueciSenhaPage })));
const RedefinirSenhaPage = React.lazy(() => import('@/features/auth/pages/RedefinirSenhaPage').then((m) => ({ default: m.RedefinirSenhaPage })));
const AvaConteudoPage = React.lazy(() => import('@/features/ava/pages/admin/AvaConteudoPage').then((m) => ({ default: m.AvaConteudoPage })));
const AvaDisciplinaEditorPage = React.lazy(() => import('@/features/ava/pages/admin/AvaDisciplinaEditorPage').then((m) => ({ default: m.AvaDisciplinaEditorPage })));
const AvaHomePage = React.lazy(() => import('@/features/ava/pages/aluno/AvaHomePage').then((m) => ({ default: m.AvaHomePage })));
const AvaDisciplinaPage = React.lazy(() => import('@/features/ava/pages/aluno/AvaDisciplinaPage').then((m) => ({ default: m.AvaDisciplinaPage })));
const AvaConquistasPage = React.lazy(() => import('@/features/ava/pages/aluno/AvaConquistasPage').then((m) => ({ default: m.AvaConquistasPage })));
const AvaRankingPage = React.lazy(() => import('@/features/ava/pages/aluno/AvaRankingPage').then((m) => ({ default: m.AvaRankingPage })));
const TreinamentosAdminPage = React.lazy(() => import('@/features/ava/pages/admin/TreinamentosAdminPage').then((m) => ({ default: m.TreinamentosAdminPage })));
const TreinamentoEditorPage = React.lazy(() => import('@/features/ava/pages/admin/TreinamentoEditorPage').then((m) => ({ default: m.TreinamentoEditorPage })));
const TreinamentosCatalogoPage = React.lazy(() => import('@/features/ava/pages/treinamentos/TreinamentosCatalogoPage').then((m) => ({ default: m.TreinamentosCatalogoPage })));
const ValidarCertificadoPage = React.lazy(() => import('@/features/ava/pages/treinamentos/ValidarCertificadoPage').then((m) => ({ default: m.ValidarCertificadoPage })));
const AdminDashboardPage = React.lazy(() => import('@/pages/dashboard/AdminDashboardPage').then((m) => ({ default: m.AdminDashboardPage })));
const PoloDashboardPage = React.lazy(() => import('@/pages/dashboard/PoloDashboardPage').then((m) => ({ default: m.PoloDashboardPage })));
const EscolaDashboardPage = React.lazy(() => import('@/pages/dashboard/EscolaDashboardPage').then((m) => ({ default: m.EscolaDashboardPage })));
const ProfessorDashboardPage = React.lazy(() => import('@/pages/dashboard/ProfessorDashboardPage').then((m) => ({ default: m.ProfessorDashboardPage })));
const ProfessorCalendarioPage = React.lazy(() => import('@/pages/dashboard/ProfessorCalendarioPage').then((m) => ({ default: m.ProfessorCalendarioPage })));
const MateriaisSalaAulaPage = React.lazy(() => import('@/features/alunos/pages/MateriaisSalaAulaPage').then((m) => ({ default: m.MateriaisSalaAulaPage })));
const AlunoDashboardPage = React.lazy(() => import('@/pages/dashboard/AlunoDashboardPage').then((m) => ({ default: m.AlunoDashboardPage })));
const ModulePlaceholderPage = React.lazy(() => import('@/pages/dashboard/ModulePlaceholderPage').then((m) => ({ default: m.ModulePlaceholderPage })));
const UsuariosInternosPage = React.lazy(() => import('@/features/admin/pages/UsuariosInternosPage').then((m) => ({ default: m.UsuariosInternosPage })));
const UsuarioFichaPage = React.lazy(() => import('@/features/admin/pages/UsuarioFichaPage').then((m) => ({ default: m.UsuarioFichaPage })));
const LogsAuditoriaPage = React.lazy(() => import('@/features/admin/pages/LogsAuditoriaPage').then((m) => ({ default: m.LogsAuditoriaPage })));
const ConfiguracoesPage = React.lazy(() => import('@/features/admin/pages/ConfiguracoesPage').then((m) => ({ default: m.ConfiguracoesPage })));
const ExecucoesBatchPage = React.lazy(() => import('@/features/admin/pages/ExecucoesBatchPage').then((m) => ({ default: m.ExecucoesBatchPage })));
const LicencasPage = React.lazy(() => import('@/features/licencas/pages/LicencasPage').then((m) => ({ default: m.LicencasPage })));
const PolosEscolasPage = React.lazy(() => import('@/features/polos_escolas/pages/PolosEscolasPage').then((m) => ({ default: m.PolosEscolasPage })));
const EscolasPage = React.lazy(() => import('@/features/polos_escolas/pages/EscolasPage').then((m) => ({ default: m.EscolasPage })));
const LicencasEscolaPage = React.lazy(() => import('@/features/licencas/pages/LicencasEscolaPage').then((m) => ({ default: m.LicencasEscolaPage })));
const AlunosPage = React.lazy(() => import('@/features/alunos/pages/AlunosPage').then((m) => ({ default: m.AlunosPage })));
const AlunoFichaPage = React.lazy(() => import('@/features/alunos/pages/AlunoFichaPage').then((m) => ({ default: m.AlunoFichaPage })));
const PerfilAlunoPage = React.lazy(() => import('@/features/alunos/pages/PerfilAlunoPage').then((m) => ({ default: m.PerfilAlunoPage })));
const MinhaFichaPage = React.lazy(() => import('@/features/perfil/MinhaFichaPage').then((m) => ({ default: m.MinhaFichaPage })));
const TurmasPage = React.lazy(() => import('@/features/turmas/pages/TurmasPage').then((m) => ({ default: m.TurmasPage })));
const TurmaDetalhePage = React.lazy(() => import('@/features/turmas/pages/TurmaDetalhePage').then((m) => ({ default: m.TurmaDetalhePage })));
const NovaTurmaPage = React.lazy(() => import('@/features/turmas/pages/NovaTurmaPage').then((m) => ({ default: m.NovaTurmaPage })));
const CalendariosPage = React.lazy(() => import('@/features/carga_horaria/pages/CalendariosPage').then((m) => ({ default: m.CalendariosPage })));
const ProfessoresPage = React.lazy(() => import('@/features/professores/pages/ProfessoresPage').then((m) => ({ default: m.ProfessoresPage })));
const MinhasDisciplinasProfessorPage = React.lazy(() => import('@/features/professores/pages/MinhasDisciplinasPage').then((m) => ({ default: m.MinhasDisciplinasPage })));
const MaterialApoioPage = React.lazy(() => import('@/features/professores/pages/MaterialApoioPage').then((m) => ({ default: m.MaterialApoioPage })));
const PresencasPage = React.lazy(() => import('@/features/presencas/pages/PresencasPage').then((m) => ({ default: m.PresencasPage })));
const MinhasPresencasPage = React.lazy(() => import('@/features/presencas/pages/MinhasPresencasPage').then((m) => ({ default: m.MinhasPresencasPage })));
const FrequenciaUnidadePage = React.lazy(() => import('@/features/presencas/pages/FrequenciaUnidadePage').then((m) => ({ default: m.FrequenciaUnidadePage })));
const DiarioAulasPage = React.lazy(() => import('@/features/aulas/pages/DiarioAulasPage').then((m) => ({ default: m.DiarioAulasPage })));
const AulasAuditoriaPage = React.lazy(() => import('@/features/aulas/pages/AulasAuditoriaPage').then((m) => ({ default: m.AulasAuditoriaPage })));
const CursosPage = React.lazy(() => import('@/features/cursos/pages/CursosPage').then((m) => ({ default: m.CursosPage })));
const CursoDetalhePage = React.lazy(() => import('@/features/cursos/pages/CursoDetalhePage').then((m) => ({ default: m.CursoDetalhePage })));
const DisciplinaDetalhePage = React.lazy(() => import('@/features/cursos/pages/DisciplinaDetalhePage').then((m) => ({ default: m.DisciplinaDetalhePage })));
const DisciplinasPage = React.lazy(() => import('@/features/cursos/pages/DisciplinasPage').then((m) => ({ default: m.DisciplinasPage })));
const TransferenciasPage = React.lazy(() => import('@/features/transferencias/pages/TransferenciasPage').then((m) => ({ default: m.TransferenciasPage })));
const MinhasDisciplinasPage = React.lazy(() => import('@/features/alunos/pages/MinhasDisciplinasPage').then((m) => ({ default: m.MinhasDisciplinasPage })));
const AoVivoListaPage = React.lazy(() => import('@/features/ao_vivo/pages/AoVivoListaPage').then((m) => ({ default: m.AoVivoListaPage })));
const AlunoAoVivoPage = React.lazy(() => import('@/features/ao_vivo/pages/AlunoAoVivoPage').then((m) => ({ default: m.AlunoAoVivoPage })));
const IncluirAvaPage = React.lazy(() => import('@/features/ao_vivo/pages/IncluirAvaPage').then((m) => ({ default: m.IncluirAvaPage })));
const RealizarAvaliacaoPage = React.lazy(() => import('@/features/avaliacoes/pages/RealizarAvaliacaoPage').then((m) => ({ default: m.RealizarAvaliacaoPage })));
const SolicitacoesEscolaPage = React.lazy(() => import('@/features/solicitacoes/pages/SolicitacoesEscolaPage').then((m) => ({ default: m.SolicitacoesEscolaPage })));
const SolicitacoesPoloPage = React.lazy(() => import('@/features/solicitacoes/pages/SolicitacoesPoloPage').then((m) => ({ default: m.SolicitacoesPoloPage })));
const NotasProfessorPage = React.lazy(() => import('@/features/notas_historico/pages/NotasProfessorPage').then((m) => ({ default: m.NotasProfessorPage })));
const HistoricoAlunoPage = React.lazy(() => import('@/features/notas_historico/pages/HistoricoAlunoPage').then((m) => ({ default: m.HistoricoAlunoPage })));
const LojaEadPage = React.lazy(() => import('@/features/ead_vendas/pages/LojaEadPage').then((m) => ({ default: m.LojaEadPage })));
const GestaoMatriculasEadPage = React.lazy(() => import('@/features/ead_vendas/pages/admin/GestaoMatriculasEadPage').then((m) => ({ default: m.GestaoMatriculasEadPage })));
const TurmaEadPage = React.lazy(() => import('@/features/ead_vendas/pages/TurmaEadPage').then((m) => ({ default: m.TurmaEadPage })));
const CursoLivrePage = React.lazy(() => import('@/features/ead_vendas/pages/CursoLivrePage').then((m) => ({ default: m.CursoLivrePage })));
const PrivacidadePage = React.lazy(() => import('@/features/landing/PrivacidadePage').then((m) => ({ default: m.PrivacidadePage })));
const GatewaysPage = React.lazy(() => import('@/features/financeiro/pages/GatewaysPage').then((m) => ({ default: m.GatewaysPage })));
const PagamentosPage = React.lazy(() => import('@/features/financeiro/pages/PagamentosPage').then((m) => ({ default: m.PagamentosPage })));
const MeusPedidosPage = React.lazy(() => import('@/features/financeiro/pages/MeusPedidosPage').then((m) => ({ default: m.MeusPedidosPage })));
const PedidosPage = React.lazy(() => import('@/features/financeiro/pages/PedidosPage').then((m) => ({ default: m.PedidosPage })));
const EstoquePage = React.lazy(() => import('@/features/financeiro/pages/EstoquePage').then((m) => ({ default: m.EstoquePage })));
const ComprarLicencasPage = React.lazy(() => import('@/features/financeiro/pages/ComprarLicencasPage').then((m) => ({ default: m.ComprarLicencasPage })));
const LogisticaPage = React.lazy(() => import('@/features/financeiro/pages/LogisticaPage').then((m) => ({ default: m.LogisticaPage })));
const RegrasPagamentoPage = React.lazy(() => import('@/features/financeiro/pages/RegrasPagamentoPage').then((m) => ({ default: m.RegrasPagamentoPage })));
const CuponsPage = React.lazy(() => import('@/features/financeiro/pages/CuponsPage').then((m) => ({ default: m.CuponsPage })));
const VendasPage = React.lazy(() => import('@/features/financeiro/pages/VendasPage').then((m) => ({ default: m.VendasPage })));
const FinanceiroDashboardPage = React.lazy(() => import('@/pages/dashboard/FinanceiroDashboardPage').then((m) => ({ default: m.FinanceiroDashboardPage })));
const LogisticaDashboardPage = React.lazy(() => import('@/pages/dashboard/LogisticaDashboardPage').then((m) => ({ default: m.LogisticaDashboardPage })));
const ChatPage = React.lazy(() => import('@/features/chat/pages/ChatPage').then((m) => ({ default: m.ChatPage })));
const ChatAdminPage = React.lazy(() => import('@/features/chat/pages/ChatAdminPage').then((m) => ({ default: m.ChatAdminPage })));
const CentralEstagioAdminPage = React.lazy(() => import('@/features/estagios/pages/CentralEstagioAdminPage').then((m) => ({ default: m.CentralEstagioAdminPage })));
const CentralEstagioAlunoPage = React.lazy(() => import('@/features/estagios/pages/CentralEstagioAlunoPage').then((m) => ({ default: m.CentralEstagioAlunoPage })));
const FeedPage = React.lazy(() => import('@/features/comunicacao/pages/FeedPage').then((m) => ({ default: m.FeedPage })));
const FeedPostPage = React.lazy(() => import('@/features/comunicacao/pages/FeedPostPage').then((m) => ({ default: m.FeedPostPage })));
const ModeracaoFeedPage = React.lazy(() => import('@/features/comunicacao/pages/ModeracaoFeedPage').then((m) => ({ default: m.ModeracaoFeedPage })));
const AvisosAdminPage = React.lazy(() => import('@/features/comunicacao/pages/AvisosAdminPage').then((m) => ({ default: m.AvisosAdminPage })));

>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
// O estúdio carrega o pdf.js: fica num pedaço separado do bundle, baixado só ao abrir.
const EstudioPage = React.lazy(() =>
  import('@/features/ao_vivo/pages/EstudioPage').then((m) => ({ default: m.EstudioPage })),
);

const RootRedirect: React.FC = () => {
  const { isAuthenticated, getDashboardPath } = useAuthStore();
  if (isAuthenticated) {
    return <Navigate to={getDashboardPath()} replace />;
  }
  return <LandingPage />;
};

/** Player do AVA no modo treinamento (mesma experiência da Sala de Aula Virtual). */
/** Player do AVA em leitura para o Material de Apoio do professor. */
const rotasMaterialApoio = (disciplinaId: string) => ({
  base: `/professor/material-apoio/disciplinas/${disciplinaId}`,
  voltar: '/professor/material-apoio',
  rotuloVoltar: 'Voltar ao Material de Apoio',
  aviso: 'Material de Apoio: consulta do conteúdo do AVA, sem travas e sem gravar progresso.',
});

/** Prévia do editor do professor EAD (inclui rascunhos). */
const rotasPreviaProfessorAva = (disciplinaId: string) => ({
  base: `/professor/ava/disciplinas/${disciplinaId}/previa`,
  voltar: `/professor/ava/disciplinas/${disciplinaId}`,
});

const TreinamentoPlayer: React.FC<{ previa?: boolean }> = ({ previa }) => (
  <AvaDisciplinaPage modo="treinamento" previa={previa} api={treinamentoPlayerApi} onBaixarCertificado={treinamentosApi.baixarCertificado} />
);

export const AppRoutes: React.FC = () => {
  return (
    <React.Suspense fallback={<div className="min-h-screen" />}>
    <Routes>
      {/* Rotas Públicas de Autenticação */}
      <Route path="/auth">
        {/* O login fica no cartão da página inicial; o endereço antigo continua valendo. */}
        <Route path="login" element={<Navigate to="/inicio#entrar" replace />} />
        <Route path="esqueci-senha" element={<EsqueciSenhaPage />} />
        <Route path="redefinir-senha" element={<RedefinirSenhaPage />} />
        <Route index element={<Navigate to="/inicio#entrar" replace />} />
      </Route>

      {/* Validação pública de certificado (fora do layout logado) */}
      <Route path="/certificados/validar" element={<ValidarCertificadoPage />} />
      <Route path="/certificados/validar/:codigo" element={<ValidarCertificadoPage />} />

      {/* Página pública de vendas do EAD: Turmas EAD abertas e inscrição gratuita */}
      <Route path="/inicio" element={<LandingPage />} />
      <Route path="/privacidade" element={<PrivacidadePage />} />
      <Route path="/matricula-ead" element={<RequireModulo modulo="ead_vendas"><LandingPage /></RequireModulo>} />
      <Route path="/matricula-ead/:turmaId" element={<RequireModulo modulo="ead_vendas"><TurmaEadPage /></RequireModulo>} />
      <Route path="/curso-livre/:cursoId" element={<RequireModulo modulo="ead_vendas"><CursoLivrePage /></RequireModulo>} />

      {/* Estúdio ao vivo: tela cheia, fora do layout (o AppLayout é que confere os módulos, então confere aqui).
          O Admin usa o mesmo estúdio pelo painel Admin. */}
      {['/professor/ao-vivo/:id', '/admin/ao-vivo/:id'].map((caminho) => (
      <Route
        key={caminho}
        path={caminho}
        element={
          <RequireRole roles={['admin', 'professor']}>
            <RequireModulo modulo="professores">
              <RequireModulo modulo="ao_vivo">
                <React.Suspense fallback={<div className="min-h-screen bg-slate-950" />}>
                  <EstudioPage />
                </React.Suspense>
              </RequireModulo>
            </RequireModulo>
          </RequireRole>
        }
      />
      ))}

      {/* Rotas Protegidas - Layout Principal */}
      <Route element={<AppLayout />}>
        
        {/* Módulo Admin */}
        <Route element={<RequireRole roles={['admin']} />}>
          <Route path="/admin/dashboard" element={<AdminDashboardPage />} />
          <Route path="/admin/usuarios" element={<UsuariosInternosPage />} />
          <Route path="/admin/usuarios/:usuarioId" element={<UsuarioFichaPage />} />
          <Route path="/admin/perfis-permissoes" element={<ModulePlaceholderPage />} />
          <Route path="/admin/polos-escolas" element={<PolosEscolasPage />} />
          <Route path="/admin/escolas" element={<EscolasPage />} />
          <Route path="/admin/escolas/:escolaId/licencas" element={<LicencasEscolaPage />} />
          <Route path="/admin/professores" element={<ProfessoresPage />} />
          <Route path="/admin/cursos" element={<CursosPage />} />
          <Route path="/admin/cursos/:cursoId" element={<CursoDetalhePage />} />
          <Route path="/admin/disciplinas" element={<DisciplinasPage />} />
          <Route path="/admin/disciplinas/:disciplinaId" element={<DisciplinaDetalhePage />} />
          <Route path="/admin/aulas" element={<AulasAuditoriaPage />} />
          <Route path="/admin/turmas-calendarios" element={<TurmasPage />} />
          <Route path="/admin/turmas-calendarios/nova" element={<NovaTurmaPage />} />
          <Route path="/admin/turmas-calendarios/:turmaId" element={<TurmaDetalhePage />} />
          <Route path="/admin/calendarios" element={<CalendariosPage />} />
          <Route path="/admin/alunos" element={<AlunosPage />} />
          <Route path="/admin/ead" element={<Navigate to="/admin/ava" replace />} />
          <Route path="/admin/ava" element={<AvaConteudoPage />} />
          <Route path="/admin/ead/matriculas" element={<GestaoMatriculasEadPage />} />
          <Route path="/admin/ava/disciplinas/:disciplinaId" element={<AvaDisciplinaEditorPage />} />
          <Route path="/admin/ava/disciplinas/:disciplinaId/previa" element={<AvaDisciplinaPage previa />} />
          <Route path="/admin/ava/disciplinas/:disciplinaId/previa/aulas/:aulaId" element={<AvaDisciplinaPage previa />} />
          <Route path="/admin/presencas" element={<PresencasPage />} />
          <Route path="/admin/licencas" element={<LicencasPage />} />
          <Route path="/admin/transferencias" element={<TransferenciasPage />} />
          <Route path="/admin/auditoria" element={<LogsAuditoriaPage />} />
          <Route path="/admin/configuracoes" element={<ConfiguracoesPage />} />
          <Route path="/admin/execucoes-batch" element={<ExecucoesBatchPage />} />
          <Route path="/admin/chat" element={<ChatAdminPage />} />
          <Route path="/admin/etl" element={<ExecucoesBatchPage />} />
          <Route path="/admin/estagios" element={<CentralEstagioAdminPage />} />
          <Route path="/admin/feed/moderacao" element={<ModeracaoFeedPage />} />
          <Route path="/admin/treinamentos" element={<TreinamentosAdminPage />} />
          <Route path="/admin/treinamentos/:treinamentoId" element={<TreinamentoEditorPage />} />
          <Route path="/admin/treinamentos/:disciplinaId/previa" element={<TreinamentoPlayer previa />} />
          <Route path="/admin/treinamentos/:disciplinaId/previa/aulas/:aulaId" element={<TreinamentoPlayer previa />} />
          <Route path="/admin/avisos" element={<AvisosAdminPage />} />
          {/* Aulas ao vivo pelo painel Admin (o estúdio, em tela cheia, fica fora do layout) */}
          <Route path="/admin/ao-vivo" element={<AoVivoListaPage />} />
          <Route path="/admin/ao-vivo/:id/incluir-ava" element={<IncluirAvaPage />} />
          {/* O painel do canal foi para Parâmetros & Configurações; o endereço antigo só redireciona. */}
          <Route path="/admin/ao-vivo/youtube" element={<Navigate to={ROTA_PAINEL_CANAL} replace />} />
        </Route>

        {/* Módulo 2.4 — Financeiro (admin + perfil financeiro; o backend restringe por área) */}
        <Route element={<RequireRole roles={['admin', 'financeiro']} />}>
          <Route path="/financeiro/dashboard" element={<FinanceiroDashboardPage />} />
          <Route path="/admin/financeiro" element={<PagamentosPage />} />
          <Route path="/admin/vendas" element={<VendasPage />} />
          <Route path="/admin/pedidos" element={<PedidosPage />} />
          <Route path="/admin/regras-pagamento" element={<RegrasPagamentoPage />} />
          <Route path="/admin/cupons" element={<CuponsPage />} />
          <Route path="/admin/gateways" element={<GatewaysPage />} />
        </Route>

        {/* Módulo 2.4 — Logística (admin + perfil logística) */}
        <Route element={<RequireRole roles={['admin', 'logistica']} />}>
          <Route path="/logistica/dashboard" element={<LogisticaDashboardPage />} />
          <Route path="/admin/logistica/pendentes" element={<LogisticaPage modo="pendentes" />} />
          <Route path="/admin/logistica/historico" element={<LogisticaPage modo="historico" />} />
          <Route path="/admin/estoque" element={<EstoquePage />} />
          <Route path="/admin/pedidos-livros" element={<Navigate to="/admin/logistica/pendentes" replace />} />
        </Route>

        {/* Módulo Polo */}
        <Route element={<RequireRole roles={['admin', 'polo']} />}>
          <Route path="/polo/dashboard" element={<PoloDashboardPage />} />
          <Route path="/polo/cursos" element={<CursosPage />} />
          <Route path="/polo/cursos/:cursoId" element={<CursoDetalhePage />} />
          <Route path="/polo/escolas" element={<Navigate to="/polo/escolas/gestao" replace />} />
          <Route path="/polo/escolas/gestao" element={<EscolasPage />} />
          <Route path="/polo/escolas/:escolaId/licencas" element={<LicencasEscolaPage />} />
          <Route path="/polo/alunos" element={<AlunosPage />} />
          <Route path="/polo/alunos/:alunoId/ficha" element={<AlunoFichaPage />} />
          <Route path="/polo/turmas" element={<TurmasPage />} />
          <Route path="/polo/turmas/nova" element={<NovaTurmaPage />} />
          <Route path="/polo/turmas/:turmaId" element={<TurmaDetalhePage />} />
          <Route path="/polo/transferencias" element={<TransferenciasPage />} />
          <Route path="/polo/presencas" element={<FrequenciaUnidadePage />} />
          <Route path="/polo/licencas" element={<LicencasPage />} />
          <Route path="/polo/comprar-licencas" element={<ComprarLicencasPage />} />
          <Route path="/polo/livros" element={<MeusPedidosPage />} />
          <Route path="/polo/solicitacoes" element={<SolicitacoesPoloPage />} />
          <Route path="/polo/estagios" element={<CentralEstagioAdminPage />} />
        </Route>

        {/* Módulo Escola */}
        <Route element={<RequireRole roles={['admin', 'escola']} />}>
          <Route path="/escola/dashboard" element={<EscolaDashboardPage />} />
          <Route path="/escola/cursos" element={<CursosPage />} />
          <Route path="/escola/cursos/:cursoId" element={<CursoDetalhePage />} />
          <Route path="/escola/alunos" element={<AlunosPage />} />
          <Route path="/escola/alunos/:alunoId/ficha" element={<AlunoFichaPage />} />
          <Route path="/escola/turmas" element={<TurmasPage />} />
          <Route path="/escola/turmas/nova" element={<NovaTurmaPage />} />
          <Route path="/escola/turmas/:turmaId" element={<TurmaDetalhePage />} />
          <Route path="/escola/transferencias" element={<TransferenciasPage />} />
          <Route path="/escola/presencas" element={<FrequenciaUnidadePage />} />
          <Route path="/escola/licencas" element={<LicencasPage />} />
          <Route path="/escola/livros" element={<MeusPedidosPage />} />
          <Route path="/escola/solicitacoes" element={<SolicitacoesEscolaPage />} />
          <Route path="/escola/estagios" element={<CentralEstagioAdminPage />} />
        </Route>

        {/* Módulo Professor */}
        <Route element={<RequireRole roles={['admin', 'professor']} />}>
          <Route path="/professor/dashboard" element={<ProfessorDashboardPage />} />
          <Route path="/professor/disciplinas" element={<MinhasDisciplinasProfessorPage />} />
          {/* "Materiais para a turma" agora vive só no Diário de Aulas */}
          <Route path="/professor/conteudos" element={<Navigate to="/professor/aulas" replace />} />
          <Route path="/professor/material-apoio" element={<MaterialApoioPage />} />
          <Route path="/professor/material-apoio/disciplinas/:disciplinaId" element={<AvaDisciplinaPage previa rotas={rotasMaterialApoio} />} />
          <Route path="/professor/material-apoio/disciplinas/:disciplinaId/aulas/:aulaId" element={<AvaDisciplinaPage previa rotas={rotasMaterialApoio} />} />
          {/* Professor AVA (tipo EAD): editor de conteúdo, sem configurações de preço/publicação */}
          <Route element={<RequireProfessorEad />}>
            <Route path="/professor/ava" element={<AvaConteudoPage base="/professor/ava" />} />
            <Route path="/professor/ava/disciplinas/:disciplinaId" element={<AvaDisciplinaEditorPage base="/professor/ava" podeConfigurar={false} />} />
            <Route path="/professor/ava/disciplinas/:disciplinaId/previa" element={<AvaDisciplinaPage previa rotas={rotasPreviaProfessorAva} />} />
            <Route path="/professor/ava/disciplinas/:disciplinaId/previa/aulas/:aulaId" element={<AvaDisciplinaPage previa rotas={rotasPreviaProfessorAva} />} />
            {/* Aula ao vivo finalizada -> aula do AVA */}
            <Route path="/professor/ao-vivo/:id/incluir-ava" element={<IncluirAvaPage />} />
          </Route>
          <Route path="/professor/notas" element={<NotasProfessorPage />} />
          <Route path="/professor/aulas" element={<DiarioAulasPage />} />
          {/* Presença e atas agora vivem no Diário de Aulas */}
          <Route path="/professor/presencas" element={<Navigate to="/professor/aulas" replace />} />
          <Route path="/professor/atas" element={<Navigate to="/professor/aulas" replace />} />
          <Route path="/professor/calendario" element={<ProfessorCalendarioPage />} />
          <Route path="/professor/ao-vivo" element={<AoVivoListaPage />} />
        </Route>

        {/* Módulo Aluno */}
        <Route element={<RequireRole roles={['admin', 'aluno']} />}>
          <Route path="/aluno/dashboard" element={<AlunoDashboardPage />} />
          <Route element={<RequireRole roles={['aluno']} />}>
            <Route path="/aluno/perfil" element={<PerfilAlunoPage />} />
            <Route path="/aluno/transferencias" element={<TransferenciasPage modo="aluno" />} />
            <Route path="/aluno/disciplinas" element={<MinhasDisciplinasPage />} />
            <Route path="/aluno/avaliacoes/:avaliacaoId" element={<RealizarAvaliacaoPage />} />
            <Route path="/aluno/presenca" element={<SemAlunoEad><MinhasPresencasPage /></SemAlunoEad>} />
            <Route path="/aluno/materiais" element={<SemAlunoEad><MateriaisSalaAulaPage /></SemAlunoEad>} />
            <Route path="/aluno/estagio" element={<CentralEstagioAlunoPage />} />
            <Route path="/aluno/ao-vivo" element={<AlunoAoVivoPage />} />
          </Route>
          <Route element={<RequireAlunoEad />}>
            <Route path="/aluno/ava" element={<AvaHomePage />} />
            <Route path="/aluno/ava/disciplinas/:disciplinaId" element={<AvaDisciplinaPage />} />
            <Route path="/aluno/ava/disciplinas/:disciplinaId/aulas/:aulaId" element={<AvaDisciplinaPage />} />
            <Route path="/aluno/ava/conquistas" element={<AvaConquistasPage />} />
            <Route path="/aluno/ava/ranking" element={<AvaRankingPage />} />
          </Route>
          <Route path="/aluno/historico" element={<HistoricoAlunoPage />} />
          <Route path="/aluno/livros" element={<Navigate to="/aluno/materiais" replace />} />
          <Route element={<RequireAlunoEad />}>
            <Route path="/aluno/compras" element={<LojaEadPage />} />
          </Route>
        </Route>

        {/* Chat Interno (todos os perfis) */}
        <Route
          element={<RequireRole roles={['admin', 'polo', 'escola', 'professor', 'aluno', 'financeiro', 'logistica']} />}
        >
          <Route path="/chat" element={<ChatPage />} />
        </Route>

        {/* Feed de Notícias (todos leem, curtem e comentam; a equipe publica e modera os próprios posts) */}
        <Route
          element={<RequireRole roles={['admin', 'polo', 'escola', 'professor', 'aluno', 'financeiro', 'logistica']} />}
        >
          <Route path="/feed" element={<FeedPage />} />
          <Route path="/feed/:postId" element={<FeedPostPage />} />
          {/* Aulas ao vivo abertas a todos (e, para aluno, as da turma) */}
          <Route path="/ao-vivo" element={<AlunoAoVivoPage />} />
          {/* Ficha cadastral do próprio usuário (aberta pelo avatar no topo) */}
          <Route path="/minha-ficha" element={<MinhaFichaPage />} />
        </Route>
        {/* Moderação do Feed: só o Admin (tela em /admin/feed/moderacao) */}
        <Route path="/feed/moderacao" element={<Navigate to="/admin/feed/moderacao" replace />} />

        {/* Treinamentos (Polos, Escolas e Professores) */}
        <Route element={<RequireRole roles={['polo', 'escola', 'professor']} />}>
          <Route path="/treinamentos" element={<TreinamentosCatalogoPage />} />
          <Route path="/treinamentos/:disciplinaId" element={<TreinamentoPlayer />} />
          <Route path="/treinamentos/:disciplinaId/aulas/:aulaId" element={<TreinamentoPlayer />} />
        </Route>

      </Route>

      {/* Rota Raiz & Fallback */}
      <Route path="/" element={<RootRedirect />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
    </React.Suspense>
  );
};
