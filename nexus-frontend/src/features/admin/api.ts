import { apiClient } from '@/api/client';
import {
  UsuarioAdmin,
  UsuarioFicha,
  ResumoMetricasUsuario,
  UsuarioListResponse,
  UsuarioCreatePayload,
  UsuarioUpdatePayload,
  PerfilItem,
  PermissaoItem,
  LogAuditoriaListResponse,
  Configuracao,
  EtlSyncRunListResponse,
  EtlErro,
  AdminDashboardMetrics,
  CertificadoDashboardItem,
  DashboardExecutivo,
  FiltrosDashboard,
  ListaDashboard,
  MatriculaDashboardItem,
  OrdenacaoRanking,
  PesosRanking,
  RankingPolos,
  AbaHistorico,
  AcessoPayload,
  ContatoEmergenciaPayload,
  DadosPessoaisPayload,
  EnderecoPayload,
  HistoricoResponse,
  IdentificacaoPayload,
  PodeExcluir,
  VinculoAlunoPayload,
  VinculoProfessorPayload,
<<<<<<< HEAD
=======
  PapelEntrada,
  PapelUsuario,
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
} from '@/types/admin';

/** Seções editáveis da ficha cadastral (PUT /admin/usuarios/{id}/{secao}). */
export type PayloadSecao = {
  identificacao: IdentificacaoPayload;
  'dados-pessoais': DadosPessoaisPayload;
  endereco: EnderecoPayload;
  'contato-emergencia': ContatoEmergenciaPayload;
  acesso: AcessoPayload;
  'vinculo-aluno': VinculoAlunoPayload;
  'vinculo-professor': VinculoProfessorPayload;
};
export type SecaoFicha = keyof PayloadSecao;

const semVazios = (filtros: FiltrosDashboard = {}) =>
  Object.fromEntries(Object.entries(filtros).filter(([, v]) => v !== '' && v !== undefined && v !== null));

export interface ListUsuariosParams {
  q?: string;
  perfil_id?: string;
  perfil?: string;
  status?: string;
  limit?: number;
  offset?: number;
}

export interface ListAuditLogsParams {
  usuario_id?: string;
  entidade?: string;
  acao?: string;
  data_inicio?: string;
  data_fim?: string;
  limit?: number;
  offset?: number;
}

export interface EmailConfig {
  host: string;
  porta: number;
  usuario: string;
  remetente_email: string;
  remetente_nome: string;
  senha_configurada: boolean;
  origem: 'banco' | 'ambiente' | 'nenhum';
}

export interface EventoNotificacao {
  evento: string;
  rotulo: string;
  sino: boolean;
  email: boolean;
}

export const adminApi = {
  // Dashboard
  async getDashboardMetrics(): Promise<AdminDashboardMetrics> {
    const response = await apiClient.get<AdminDashboardMetrics>('/admin/dashboard/metrics');
    return response.data;
  },

  async getDashboardExecutivo(filtros?: FiltrosDashboard): Promise<DashboardExecutivo> {
    const response = await apiClient.get<DashboardExecutivo>('/admin/dashboard/executivo', {
      params: semVazios(filtros),
    });
    return response.data;
  },

  async getPesosRanking(): Promise<PesosRanking> {
    return (await apiClient.get<PesosRanking>('/admin/dashboard/ranking-polos/config')).data;
  },

  async salvarPesosRanking(pesos: Omit<PesosRanking, 'atualizado_em'>): Promise<PesosRanking> {
    return (await apiClient.put<PesosRanking>('/admin/dashboard/ranking-polos/config', pesos)).data;
  },

  async getRankingPolos(filtros?: FiltrosDashboard, ordenar_por: OrdenacaoRanking = 'indice'): Promise<RankingPolos> {
    const response = await apiClient.get<RankingPolos>('/admin/dashboard/ranking-polos', {
      params: { ...semVazios(filtros), ordenar_por },
    });
    return response.data;
  },

  async exportarRankingPolos(
    filtros: FiltrosDashboard | undefined,
    ordenar_por: OrdenacaoRanking,
    formato: 'pdf' | 'xlsx',
  ): Promise<{ blob: Blob; disposition?: string }> {
    const response = await apiClient.get<Blob>('/admin/dashboard/ranking-polos/exportar', {
      params: { ...semVazios(filtros), ordenar_por, formato },
      responseType: 'blob',
    });
    return { blob: response.data, disposition: response.headers['content-disposition'] as string | undefined };
  },

  async listMatriculasDashboard(filtros?: FiltrosDashboard): Promise<ListaDashboard<MatriculaDashboardItem>> {
    const response = await apiClient.get<ListaDashboard<MatriculaDashboardItem>>('/admin/dashboard/matriculas', {
      params: semVazios(filtros),
    });
    return response.data;
  },

  async listCertificadosDashboard(filtros?: FiltrosDashboard): Promise<ListaDashboard<CertificadoDashboardItem>> {
    const response = await apiClient.get<ListaDashboard<CertificadoDashboardItem>>('/admin/dashboard/certificados', {
      params: semVazios(filtros),
    });
    return response.data;
  },

  // Usuários
  async listUsuarios(params?: ListUsuariosParams): Promise<UsuarioListResponse> {
    const response = await apiClient.get<UsuarioListResponse>('/admin/usuarios', { params });
    return response.data;
  },

  async getUsuario(id: string): Promise<UsuarioAdmin> {
    const response = await apiClient.get<UsuarioAdmin>(`/admin/usuarios/${id}`);
    return response.data;
  },

  async getUsuarioFicha(id: string): Promise<UsuarioFicha> {
    const response = await apiClient.get<UsuarioFicha>(`/admin/usuarios/${id}/ficha`);
    return response.data;
  },

  async getUsuarioFoto(id: string): Promise<Blob> {
    const response = await apiClient.get<Blob>(`/admin/usuarios/${id}/foto`, {
      responseType: 'blob',
    });
    return response.data;
  },

  async uploadUsuarioFoto(id: string, foto: File): Promise<{ foto_url: string }> {
    const formData = new FormData();
    formData.append('foto', foto);
    const response = await apiClient.post<{ foto_url: string }>(
      `/admin/usuarios/${id}/foto`,
      formData,
      { headers: { 'Content-Type': 'multipart/form-data' } },
    );
    return response.data;
  },

  async getResumoUsuario(id: string): Promise<ResumoMetricasUsuario> {
    const response = await apiClient.get<ResumoMetricasUsuario>(`/admin/usuarios/${id}/resumo`);
    return response.data;
  },

  async createUsuario(payload: UsuarioCreatePayload): Promise<UsuarioAdmin> {
    const response = await apiClient.post<UsuarioAdmin>('/admin/usuarios', payload);
    return response.data;
  },

  async updateUsuario(id: string, payload: UsuarioUpdatePayload): Promise<UsuarioAdmin> {
    const response = await apiClient.put<UsuarioAdmin>(`/admin/usuarios/${id}`, payload);
    return response.data;
  },

  async updateUsuarioPermissoes(id: string, permissoes: string[]): Promise<UsuarioAdmin> {
    const response = await apiClient.put<UsuarioAdmin>(`/admin/usuarios/${id}/permissoes`, {
      permissoes,
    });
    return response.data;
  },

  async resetUsuarioSenha(id: string, nova_senha: string): Promise<{ message: string }> {
    const response = await apiClient.post<{ message: string }>(`/admin/usuarios/${id}/reset-senha`, {
      nova_senha,
    });
    return response.data;
  },

  async salvarSecaoFicha<S extends SecaoFicha>(id: string, secao: S, payload: PayloadSecao[S]): Promise<UsuarioAdmin> {
    const response = await apiClient.put<UsuarioAdmin>(`/admin/usuarios/${id}/${secao}`, payload);
    return response.data;
  },

<<<<<<< HEAD
=======
  async listarPapeis(id: string): Promise<PapelUsuario[]> {
    const response = await apiClient.get<{ papeis: PapelUsuario[] }>(`/admin/usuarios/${id}/papeis`);
    return response.data.papeis;
  },

  async salvarPapeis(id: string, papeis: PapelEntrada[]): Promise<PapelUsuario[]> {
    const response = await apiClient.put<{ papeis: PapelUsuario[] }>(`/admin/usuarios/${id}/papeis`, { papeis });
    return response.data.papeis;
  },

>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
  async inativarUsuario(id: string, motivo: string, status: 'inativo' | 'bloqueado'): Promise<UsuarioAdmin> {
    const response = await apiClient.post<UsuarioAdmin>(`/admin/usuarios/${id}/inativar`, { motivo, status });
    return response.data;
  },

  async reativarUsuario(id: string): Promise<UsuarioAdmin> {
    const response = await apiClient.post<UsuarioAdmin>(`/admin/usuarios/${id}/reativar`);
    return response.data;
  },

  async podeExcluirUsuario(id: string): Promise<PodeExcluir> {
    const response = await apiClient.get<PodeExcluir>(`/admin/usuarios/${id}/pode-excluir`);
    return response.data;
  },

  async historicoUsuario(
    id: string, aba: AbaHistorico, params?: { limit?: number; offset?: number },
  ): Promise<HistoricoResponse> {
    const response = await apiClient.get<HistoricoResponse>(`/admin/usuarios/${id}/historico/${aba}`, { params });
    return response.data;
  },

  async deleteUsuario(id: string): Promise<{ message: string }> {
    const response = await apiClient.delete<{ message: string }>(`/admin/usuarios/${id}`);
    return response.data;
  },

  // Perfis e Permissões
  async listPerfis(): Promise<PerfilItem[]> {
    const response = await apiClient.get<PerfilItem[]>('/admin/perfis');
    return response.data;
  },

  async listPermissoes(): Promise<PermissaoItem[]> {
    const response = await apiClient.get<PermissaoItem[]>('/admin/permissoes');
    return response.data;
  },

  // Logs de Auditoria
  async listAuditLogs(params?: ListAuditLogsParams): Promise<LogAuditoriaListResponse> {
    const response = await apiClient.get<LogAuditoriaListResponse>('/admin/logs-auditoria', { params });
    return response.data;
  },

  // Configurações
  async listConfiguracoes(): Promise<Configuracao[]> {
    const response = await apiClient.get<Configuracao[]>('/admin/configuracoes');
    return response.data;
  },

  async getConfiguracao(chave: string): Promise<Configuracao> {
    const response = await apiClient.get<Configuracao>(`/admin/configuracoes/${encodeURIComponent(chave)}`);
    return response.data;
  },

  async setConfiguracao(chave: string, valor: any): Promise<Configuracao> {
    const response = await apiClient.put<Configuracao>(
      `/admin/configuracoes/${encodeURIComponent(chave)}`,
      { valor }
    );
    return response.data;
  },

  // Servidor de e-mail (SMTP); a senha nunca volta do servidor.
  async getEmail(): Promise<EmailConfig> {
    return (await apiClient.get<EmailConfig>('/admin/email')).data;
  },

  async setEmail(dados: Omit<EmailConfig, 'senha_configurada' | 'origem' | 'remetente_email'> & { remetente_email: string | null; senha: string | null }): Promise<EmailConfig> {
    return (await apiClient.put<EmailConfig>('/admin/email', dados)).data;
  },

  async testarEmail(para: string): Promise<{ mensagem: string }> {
    return (await apiClient.post<{ mensagem: string }>('/admin/email/teste', { para })).data;
  },

  // Tipos de notificação com sino/e-mail em vigor; salvar é setConfiguracao(CHAVE_NOTIFICACOES, ...).
  async getNotificacoesEventos(): Promise<EventoNotificacao[]> {
    return (await apiClient.get<EventoNotificacao[]>('/notificacoes/eventos')).data;
  },

  // Execuções Batch ETL
  async listEtlExecucoes(params?: { status?: string; limit?: number; offset?: number }): Promise<EtlSyncRunListResponse> {
    const response = await apiClient.get<EtlSyncRunListResponse>('/admin/etl/execucoes', { params });
    return response.data;
  },

  async getEtlExecucaoErros(execucaoId: number, params?: { limit?: number; offset?: number }): Promise<EtlErro[]> {
    const response = await apiClient.get<EtlErro[]>(`/admin/etl/execucoes/${execucaoId}/erros`, { params });
    return response.data;
  },
};
