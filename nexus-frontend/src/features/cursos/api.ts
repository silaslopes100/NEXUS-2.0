import { apiClient } from '@/api/client';
import type { ArquivoEnviado } from '@/lib/uploadDireto';

export type NivelAcademico =
  | 'bacharelado'
  | 'licenciatura'
  | 'tecnologo'
  | 'pos_graduacao'
  | 'mestrado'
  | 'curso_livre';

// 'polo' e 'inativo' existem apenas em cursos importados do legado.
export type ModalidadeCurso = 'hibrido' | 'presencial' | 'ead' | 'polo';
export type StatusCurso = 'ativo' | 'cancelado' | 'inativo';

export const ROTULO_NIVEL: Record<NivelAcademico, string> = {
  bacharelado: 'Bacharelado',
  licenciatura: 'Licenciatura',
  tecnologo: 'Tecnólogo',
  pos_graduacao: 'Pós-graduação',
  curso_livre: 'Curso livre',
  mestrado: 'Mestrado',
};

/** Como o curso livre é vendido no EAD. */
export type ModoVendaEad = 'curso' | 'disciplina' | 'turma';

export const ROTULO_MODO_VENDA: Record<ModoVendaEad, string> = {
  curso: 'Preço único do curso',
  disciplina: 'Por disciplina, sem turma',
  turma: 'Por turma e calendário',
};

export const AJUDA_MODO_VENDA: Record<ModoVendaEad, string> = {
  curso: 'Aparece à venda na página inicial, sem turma: uma compra libera todas as disciplinas.',
  disciplina: 'Aparece à venda na página inicial, sem turma: cada disciplina é comprada à parte (preço da disciplina no AVA) e abre quando o aluno conclui a anterior.',
  turma: 'Vendido pelas Turmas EAD do curso, seguindo o calendário de cada turma.',
};

export const ROTULO_MODALIDADE_CURSO: Record<ModalidadeCurso, string> = {
  hibrido: 'Híbrido',
  presencial: 'Presencial',
  ead: 'EAD (Online)',
  polo: 'Polo (legado)',
};

export const ROTULO_STATUS_CURSO: Record<StatusCurso, string> = {
  ativo: 'Ativo',
  cancelado: 'Cancelado',
  inativo: 'Inativo',
};

export interface Curso {
  id: string;
  nome: string;
  descricao?: string | null;
  nivel_academico?: NivelAcademico | null;
  modalidade?: ModalidadeCurso | null;
  /** RN02: soma das disciplinas ativas (calculada pelo sistema). */
  carga_horaria_total?: number | null;
  aulas_previstas_total?: number | null;
  semestres?: number | null;
  status?: StatusCurso | null;
  /** Calendário Acadêmico que o curso segue (vazio: curso sem calendário). */
  calendario_id?: string | null;
  /** Só vem no detalhe (cursosApi.obter). */
  calendario_nome?: string | null;
  /** Curso livre: preço único na vitrine EAD (vazio = não está à venda). */
  valor_ead?: number | null;
  modo_venda_ead?: ModoVendaEad;
  /** Capa mostrada na página inicial e na página do curso. */
  capa_url?: string | null;
}

export interface CursosPagina {
  items: Curso[];
  total: number;
  limit: number;
  offset: number;
}

export interface CursoCreate {
  nome: string;
  descricao: string;
  nivel_academico: NivelAcademico;
  modalidade: ModalidadeCurso;
  semestres: number;
  status: StatusCurso;
  calendario_id: string | null; // null: curso sem Calendário Acadêmico
  disciplina_ids: string[];
  /** Só para curso livre: preço único da compra do curso inteiro. */
  valor_ead?: number | null;
  modo_venda_ead?: ModoVendaEad;
  /** Capa nova, já enviada ao armazenamento. Ausente: a API mantém a atual. */
  capa?: ArquivoEnviado;
}

/** Rota que prepara o envio direto da capa (ver enviarArquivoDireto). */
export const ROTA_UPLOAD_CAPA = '/cursos-disciplinas/capas/upload';

// Sem disciplina_ids, a API mantém os vínculos atuais do curso.
export type CursoUpdate = Omit<CursoCreate, 'disciplina_ids'> & { disciplina_ids?: string[]; remover_capa?: boolean };

export interface Disciplina {
  id: string;
  curso_id?: string | null;
  nome: string;
  semestre?: number | null;
  ordem: number;
  carga_horaria?: number | null;
  qtd_aulas_prevista?: number | null;
  tipo?: string;
  eh_extra_grade?: boolean;
  /** Preço da disciplina (1 livro + 1 licença) em R$; com preço, fica à venda na compra por Curso. */
  preco?: number | null;
  peso_livro_g?: number | null;
  /** Inativa: fora do catálogo de compra e do preço do Curso. */
  ativo?: boolean;
  /** SKU do kit (livro + licença). */
  sku?: string | null;
  /** Turma EAD: dias para concluir depois de liberada (vazio = padrão do calendário). */
  ead_prazo_dias?: number | null;
}

export interface DisciplinaInput {
  curso_id: string | null;
  semestre: number | null;
  nome: string;
  ordem: number;
  carga_horaria: number | null;
  qtd_aulas_prevista: number | null;
  tipo: string;
  eh_extra_grade: boolean;
  preco?: number | null;
  peso_livro_g?: number | null;
  ead_prazo_dias?: number | null;
  ativo?: boolean;
  /** Vazio: gerado automaticamente. */
  sku?: string | null;
}

export interface ProfessorVinculadoDisciplina {
  professor_id: string;
  usuario_id?: string | null;
  nome: string;
  email?: string | null;
  polo_nome?: string | null;
  escola_nome?: string | null;
  valor_hora_aula?: number | null;
  quantidade_aulas: number;
}

export interface Turma {
  id: string;
  codigo?: string | null;
  nome: string;
  modalidade?: 'presencial' | 'ead';
  situacao?: 'planejada' | 'em_andamento' | 'concluida' | 'cancelada';
  total_alunos?: number;
  data_inicio?: string | null;
  data_fim?: string | null;
  polo_id?: string | null;
  escola_id?: string | null;
}

export interface CursoDetalhes {
  disciplinas: Disciplina[];
  turmas: Turma[];
}

export const cursosApi = {
  listar: async (): Promise<Curso[]> => {
    const { data } = await apiClient.get<Curso[]>('/cursos-disciplinas/cursos');
    return data;
  },

  listarPaginado: async (params: {
    q?: string;
    limit: number;
    offset: number;
  }): Promise<CursosPagina> => {
    const { data } = await apiClient.get<CursosPagina>(
      '/cursos-disciplinas/cursos/paginados',
      { params }
    );
    return data;
  },

  obter: async (cursoId: string): Promise<Curso> => {
    const { data } = await apiClient.get<Curso>(`/cursos-disciplinas/cursos/${cursoId}`);
    return data;
  },

  criar: async (payload: CursoCreate): Promise<Curso> => {
    const { data } = await apiClient.post<Curso>('/cursos-disciplinas/cursos', payload);
    return data;
  },

  atualizar: async (cursoId: string, payload: CursoUpdate): Promise<Curso> => {
    const { data } = await apiClient.put<Curso>(`/cursos-disciplinas/cursos/${cursoId}`, payload);
    return data;
  },

  excluir: async (cursoId: string): Promise<void> => {
    await apiClient.delete(`/cursos-disciplinas/cursos/${cursoId}`);
  },

  listarDisciplinas: async (cursoId?: string): Promise<Disciplina[]> => {
    const { data } = await apiClient.get<Disciplina[]>('/cursos-disciplinas/disciplinas', {
      params: cursoId ? { curso_id: cursoId } : undefined,
    });
    return data;
  },

  listarProfessoresDisciplina: async (
    disciplinaId: string
  ): Promise<ProfessorVinculadoDisciplina[]> => {
    const { data } = await apiClient.get<ProfessorVinculadoDisciplina[]>(
      `/cursos-disciplinas/disciplinas/${disciplinaId}/professores`
    );
    return data;
  },

  criarDisciplina: async (payload: DisciplinaInput): Promise<Disciplina> => {
    const { data } = await apiClient.post<Disciplina>('/cursos-disciplinas/disciplinas', payload);
    return data;
  },

  atualizarDisciplina: async (
    disciplinaId: string,
    payload: DisciplinaInput
  ): Promise<Disciplina> => {
    const { data } = await apiClient.put<Disciplina>(
      `/cursos-disciplinas/disciplinas/${disciplinaId}`,
      payload
    );
    return data;
  },

  excluirDisciplina: async (disciplinaId: string): Promise<void> => {
    await apiClient.delete(`/cursos-disciplinas/disciplinas/${disciplinaId}`);
  },

  listarTurmas: async (cursoId: string): Promise<Turma[]> => {
    const { data } = await apiClient.get<Turma[]>('/turmas', { params: { curso_id: cursoId } });
    return data;
  },

  detalhesCurso: async (cursoId: string): Promise<CursoDetalhes> => {
    const { data } = await apiClient.get<CursoDetalhes>(
      `/turmas/cursos/${cursoId}/detalhes`
    );
    return data;
  },
};

export const cursosApiErrorMessage = (error: unknown, fallback: string): string => {
  const detail = (error as { response?: { data?: { detail?: unknown } } })?.response?.data?.detail;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) {
    return detail.map((item: { msg?: string }) => item.msg).filter(Boolean).join('; ') || fallback;
  }
  return fallback;
};
