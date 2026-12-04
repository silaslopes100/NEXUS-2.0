import { apiClient } from '@/api/client';
import { ArquivoEnviado, enviarArquivoDireto } from '@/lib/uploadDireto';

export type StatusAula = 'preparando' | 'ao_vivo' | 'encerrada';

export interface Vinculo {
  vinculo_id: string;
  turma_id: string;
  turma_nome: string;
  disciplina_id: string;
  disciplina_nome: string;
  curso_nome?: string | null;
  professor_nome?: string | null;
}

export interface EmbedLive {
  url: string;
  provedor: string;
  embed_id?: string | null;
  embed_url?: string | null;
  thumbnail_url?: string | null;
}

export interface AulaAoVivo {
  id: string;
  vinculo_id: string;
  turma_id: string;
  turma_nome?: string | null;
  disciplina_id: string;
  disciplina_nome?: string | null;
  professor_nome?: string | null;
  titulo: string;
  status: StatusAula;
  youtube_url?: string | null;
  embed?: EmbedLive | null;
  iniciada_em?: string | null;
  encerrada_em?: string | null;
  criado_em?: string | null;
}

export interface SlideArquivo {
  id: string;
  turma_id: string;
  nome: string;
  arquivo_url: string;
  tamanho: number;
  paginas?: number | null;
  criado_em?: string | null;
}

export interface TokenRelay {
  token: string;
  relay_url?: string | null;
  expira_em_s: number;
}

const B = '/ao-vivo';

export const aoVivoApi = {
  minhasTurmas: (busca?: string) =>
    apiClient.get<Vinculo[]>(`${B}/minhas-turmas`, { params: { busca: busca || undefined } }).then((r) => r.data),
  listar: () => apiClient.get<{ items: AulaAoVivo[] }>(B).then((r) => r.data.items),
  criar: (vinculo_id: string, titulo: string) =>
    apiClient.post<AulaAoVivo>(B, { vinculo_id, titulo }).then((r) => r.data),
  obter: (id: string) => apiClient.get<AulaAoVivo>(`${B}/${id}`).then((r) => r.data),
  atualizar: (id: string, dados: { titulo?: string; youtube_url?: string }) =>
    apiClient.patch<AulaAoVivo>(`${B}/${id}`, dados).then((r) => r.data),
  iniciar: (id: string) => apiClient.post<AulaAoVivo>(`${B}/${id}/iniciar`).then((r) => r.data),
  encerrar: (id: string) => apiClient.post<AulaAoVivo>(`${B}/${id}/encerrar`).then((r) => r.data),
  excluir: (id: string) => apiClient.delete(`${B}/${id}`).then(() => undefined),
  tokenRelay: (id: string) => apiClient.post<TokenRelay>(`${B}/${id}/token-relay`).then((r) => r.data),

  slides: (turmaId: string) =>
    apiClient.get<{ items: SlideArquivo[] }>(`${B}/slides`, { params: { turma_id: turmaId } }).then((r) => r.data.items),
  enviarSlides: async (turmaId: string, arquivo: File, paginas: number | null, onProgresso?: (pct: number) => void) => {
    const enviado: ArquivoEnviado = await enviarArquivoDireto(`${B}/slides/upload`, arquivo, arquivo.name, onProgresso);
    return apiClient
      .post<SlideArquivo>(`${B}/slides`, { turma_id: turmaId, arquivo: enviado, paginas })
      .then((r) => r.data);
  },
  excluirSlides: (id: string) => apiClient.delete(`${B}/slides/${id}`),

  aulasNoAr: () => apiClient.get<{ items: AulaAoVivo[] }>(`${B}/aluno/ativas`).then((r) => r.data.items),
};

/** URL do WebSocket do relay: a informada pela API tem prioridade sobre a do build. */
export const urlDoRelay = (daApi?: string | null) =>
  daApi || (import.meta.env.VITE_RELAY_WS_URL as string | undefined) || '';
