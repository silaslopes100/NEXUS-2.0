import { apiClient } from '@/api/client';
import { ArquivoEnviado, enviarArquivoDireto } from '@/lib/uploadDireto';

export type StatusAula = 'preparando' | 'ao_vivo' | 'encerrada';
export type Visibilidade = 'unlisted' | 'public' | 'private';

export const VISIBILIDADES: Record<Visibilidade, string> = {
  unlisted: 'Não listado (só com o link)',
  public: 'Público',
  private: 'Privado',
};
/** 'todos': aula aberta (só o Admin cria), qualquer usuário logado assiste. */
export type PublicoAula = 'turma' | 'todos';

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
  publico: PublicoAula;
  vinculo_id?: string | null;
  turma_id?: string | null;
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
  descricao?: string | null;
  agendada_para?: string | null;
  visibilidade: Visibilidade;
  capa_url?: string | null;
  youtube_broadcast_id?: string | null;
  youtube_aviso?: string | null;
  ava_aula_id?: string | null;
}

export interface MensagemYoutube {
  /** Cursor crescente: a próxima chamada pede só o que veio depois. */
  ordem: number;
  yt_id: string;
  autor_nome: string;
  autor_imagem?: string | null;
  autor_e_dono: boolean;
  texto: string;
  publicado_em: string;
}

export interface ChatYoutube {
  items: MensagemYoutube[];
  ultimo: number;
  aviso?: string | null;
}

export interface CanalYoutube {
  configurado: boolean;
  conectado: boolean;
  redirect_uri?: string | null;
  canal_id?: string | null;
  canal_titulo?: string | null;
  canal_imagem?: string | null;
  conectado_em?: string | null;
  erro?: string | null;
}

export interface DadosAula {
  titulo?: string;
  descricao?: string;
  agendada_para?: string | null;
  visibilidade?: Visibilidade;
  capa?: ArquivoEnviado;
}

export interface NovaAula extends DadosAula {
  publico: PublicoAula;
  vinculo_id?: string;
  disciplina_id?: string;
  titulo: string;
}

export interface EdicaoAula extends DadosAula {
  limpar_agendamento?: boolean;
  remover_capa?: boolean;
}

export interface IncluirAvaPayload {
  capitulo_id: string;
  titulo: string;
  youtube_url?: string;
  publicado: boolean;
}

export interface SlideArquivo {
  id: string;
  turma_id?: string | null;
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
  criar: (dados: NovaAula) => apiClient.post<AulaAoVivo>(B, dados).then((r) => r.data),
  obter: (id: string) => apiClient.get<AulaAoVivo>(`${B}/${id}`).then((r) => r.data),
  atualizar: (id: string, dados: EdicaoAula) =>
    apiClient.patch<AulaAoVivo>(`${B}/${id}`, dados).then((r) => r.data),
  iniciar: (id: string) => apiClient.post<AulaAoVivo>(`${B}/${id}/iniciar`).then((r) => r.data),
  encerrar: (id: string) => apiClient.post<AulaAoVivo>(`${B}/${id}/encerrar`).then((r) => r.data),
  excluir: (id: string) => apiClient.delete(`${B}/${id}`).then(() => undefined),
  chatYoutube: (id: string, depois: number) =>
    apiClient.get<ChatYoutube>(`${B}/${id}/chat-youtube`, { params: { depois } }).then((r) => r.data),
  enviarChatYoutube: (id: string, texto: string) =>
    apiClient.post(`${B}/${id}/chat-youtube`, { texto }).then(() => undefined),
  agendarYoutube: (id: string) => apiClient.post<AulaAoVivo>(`${B}/${id}/youtube`).then((r) => r.data),
  enviarCapa: (arquivo: File, onProgresso?: (pct: number) => void) =>
    enviarArquivoDireto(`${B}/capas/upload`, arquivo, arquivo.name, onProgresso),

  canalYoutube: () => apiClient.get<CanalYoutube>(`${B}/youtube/canal`).then((r) => r.data),
  conectarYoutube: () =>
    apiClient
      .post<{ url: string }>(`${B}/youtube/conectar`, { volta: window.location.origin })
      .then((r) => r.data.url),
  desconectarYoutube: () => apiClient.delete(`${B}/youtube/canal`).then(() => undefined),
  tokenRelay: (id: string) => apiClient.post<TokenRelay>(`${B}/${id}/token-relay`).then((r) => r.data),
  /** Aula finalizada -> aula do AVA da disciplina (Admin e professor EAD). */
  incluirAva: (id: string, dados: IncluirAvaPayload) =>
    apiClient
      .post<{ ava_aula_id: string; disciplina_id: string }>(`${B}/${id}/incluir-ava`, dados)
      .then((r) => r.data),

  /** Sem turma (aula aberta): os slides enviados pelo próprio Admin. */
  slides: (turmaId?: string | null) =>
    apiClient
      .get<{ items: SlideArquivo[] }>(`${B}/slides`, { params: { turma_id: turmaId || undefined } })
      .then((r) => r.data.items),
  enviarSlides: async (turmaId: string | null | undefined, arquivo: File, paginas: number | null, onProgresso?: (pct: number) => void) => {
    const enviado: ArquivoEnviado = await enviarArquivoDireto(`${B}/slides/upload`, arquivo, arquivo.name, onProgresso);
    return apiClient
      .post<SlideArquivo>(`${B}/slides`, { turma_id: turmaId || null, arquivo: enviado, paginas })
      .then((r) => r.data);
  },
  excluirSlides: (id: string) => apiClient.delete(`${B}/slides/${id}`),

  /** Aulas no ar que o usuário pode assistir: abertas a todos + (aluno) as das suas turmas. */
  aulasNoAr: () => apiClient.get<{ items: AulaAoVivo[] }>(`${B}/no-ar`).then((r) => r.data.items),
  aulasAgendadas: () => apiClient.get<{ items: AulaAoVivo[] }>(`${B}/aluno/agendadas`).then((r) => r.data.items),
};

/** Base das telas do docente: o Admin usa o painel Admin. */
export const baseAoVivo = (ehAdmin: boolean) => (ehAdmin ? '/admin/ao-vivo' : '/professor/ao-vivo');

/** URL do WebSocket do relay: a informada pela API tem prioridade sobre a do build. */
export const urlDoRelay = (daApi?: string | null) =>
  daApi || (import.meta.env.VITE_RELAY_WS_URL as string | undefined) || '';

/** "2026-12-04T19:30" (input datetime-local, horário do navegador) <-> ISO em UTC. */
export const paraInputLocal = (iso?: string | null) => {
  if (!iso) return '';
  const d = new Date(iso);
  const p = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`;
};
export const doInputLocal = (valor: string) => (valor ? new Date(valor).toISOString() : null);
