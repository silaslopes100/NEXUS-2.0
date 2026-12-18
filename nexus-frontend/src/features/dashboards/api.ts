import { apiClient } from '@/api/client';
import { baixarArquivo } from '@/lib/download';
import {
  AlunoUnidade, CalendarioAulas, ChamadaAula, EscolaDoPolo, Periodo, ProfessorDetalhe, ProfessorUnidade,
  ResumoAluno, ResumoUnidade, SerieMensalUnidade, TurmaFormacao,
  DashboardFinanceiro, DashboardLogistica, SerieFinanceira, SerieLogistica,
} from '@/types/dashboards';
import { AlertaItem } from '@/types/polos';

export interface FiltroAlunos extends Partial<Periodo> {
  escola_id?: string;
  busca?: string;
  situacao?: string;
  em_risco?: boolean;
  pagina?: number;
  limite?: number;
}

/** Unidade: `polo/{id}` ou `escola/{id}`. */
export type Unidade = { tipo: 'polo' | 'escola'; id: string };
const base = (u: Unidade) => `/dashboards/${u.tipo}/${u.id}`;

/** Layout pessoal de um painel (só ids de blocos, ordem, tamanho e visibilidade). */
export type Painel = 'admin' | 'financeiro' | 'logistica' | 'polo' | 'escola' | 'professor' | 'aluno';
export type Tamanho = 'P' | 'M' | 'G' | 'inteiro';
export interface ItemLayout { id: string; tamanho: Tamanho; oculto: boolean }

export const dashboardsApi = {
  layout: {
    obter: async (painel: Painel) => (await apiClient.get<{ itens: ItemLayout[] } | null>(`/dashboards/layout/${painel}`)).data,
    salvar: async (painel: Painel, itens: ItemLayout[]) => { await apiClient.put(`/dashboards/layout/${painel}`, { itens }); },
    restaurar: async (painel: Painel) => { await apiClient.delete(`/dashboards/layout/${painel}`); },
  },

  resumo: async (u: Unidade, params: Partial<Periodo> & { escola_id?: string }) =>
    (await apiClient.get<ResumoUnidade>(`${base(u)}/resumo`, { params })).data,

  serie: async (u: Unidade, params: { escola_id?: string; meses?: number } = {}) =>
    (await apiClient.get<SerieMensalUnidade[]>(`${base(u)}/serie`, { params })).data,

  turmas: async (u: Unidade, params: { escola_id?: string } = {}) =>
    (await apiClient.get<TurmaFormacao[]>(`${base(u)}/turmas`, { params })).data,

  alunos: async (u: Unidade, params: FiltroAlunos) =>
    (await apiClient.get<{ items: AlunoUnidade[]; total: number }>(`${base(u)}/alunos`, { params })).data,

  professores: async (u: Unidade, params: Partial<Periodo> & { escola_id?: string }) =>
    (await apiClient.get<ProfessorUnidade[]>(`${base(u)}/professores`, { params })).data,

  escolasDoPolo: async (poloId: string, params: Partial<Periodo>) =>
    (await apiClient.get<EscolaDoPolo[]>(`/dashboards/polo/${poloId}/escolas`, { params })).data,

  /** `professorId = 'me'` para o professor logado. */
  professorDetalhe: async (professorId: string, params: Partial<Periodo>) =>
    (await apiClient.get<ProfessorDetalhe>(`/dashboards/professor/${professorId}/detalhe`, { params, timeout: 30000 })).data,

  chamada: async (professorId: string, aulaId: string) =>
    (await apiClient.get<ChamadaAula>(`/dashboards/professor/${professorId}/aulas/${aulaId}/chamada`)).data,

  baixarMaterial: async (professorId: string, materialId: string, nome: string) => {
    const { data } = await apiClient.get<Blob>(
      `/dashboards/professor/${professorId}/materiais/${materialId}/arquivo`, { responseType: 'blob', timeout: 60000 },
    );
    baixarArquivo(data, nome);
  },

  /** Alertas de licenças já existentes (RN-04): /polos|escolas/{id}/dashboard/alertas. */
  alertasLicencas: async (u: Unidade) =>
    (await apiClient.get<{ total: number; items: AlertaItem[] }>(`/${u.tipo === 'polo' ? 'polos' : 'escolas'}/${u.id}/dashboard/alertas`)).data,

  /** Filtros do módulo financeiro (data_inicio/fim, mes, semestre, ano, polo_id, escola_id). */
  financeiro: async (params: Record<string, string | undefined>) =>
    (await apiClient.get<DashboardFinanceiro>('/dashboards/financeiro', { params, timeout: 30000 })).data,
  financeiroSerie: async (params: Record<string, string | undefined>) =>
    (await apiClient.get<SerieFinanceira[]>('/dashboards/financeiro/serie', { params })).data,
  logistica: async (params: Record<string, string | undefined>) =>
    (await apiClient.get<DashboardLogistica>('/dashboards/logistica', { params, timeout: 30000 })).data,
  logisticaSerie: async (params: Record<string, string | undefined>) =>
    (await apiClient.get<SerieLogistica[]>('/dashboards/logistica/serie', { params })).data,

  aluno: async () => (await apiClient.get<ResumoAluno>('/dashboards/aluno/me/resumo')).data,

  calendario: async (params: { mes: string; polo_id?: string; escola_id?: string; escopo?: 'professor' | 'aluno' }) =>
    (await apiClient.get<CalendarioAulas>('/dashboards/calendario', { params })).data,
};
