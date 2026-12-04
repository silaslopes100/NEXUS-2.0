/** Chamadas à API do Console (mesmo domínio; sessão em cookie httpOnly). */

export class ErroApi extends Error {
  constructor(public status: number, mensagem: string) {
    super(mensagem);
  }
}

async function requisicao<T>(metodo: string, caminho: string, corpo?: unknown): Promise<T> {
  const ehFormulario = corpo instanceof FormData;
  const resposta = await fetch(`/api${caminho}`, {
    method: metodo,
    credentials: 'same-origin',
    // Cabeçalho exigido pela API em toda escrita (proteção contra CSRF).
    headers: {
      'X-Console-Requisicao': '1',
      ...(corpo !== undefined && !ehFormulario ? { 'Content-Type': 'application/json' } : {}),
    },
    body: corpo === undefined ? undefined : ehFormulario ? (corpo as FormData) : JSON.stringify(corpo),
  });
  if (resposta.status === 204) return undefined as T;
  const dados = await resposta.json().catch(() => ({}));
  if (!resposta.ok) {
    const detalhe = (dados as { detail?: unknown }).detail;
    const mensagem = Array.isArray(detalhe)
      ? detalhe.map((d: { msg?: string }) => d.msg ?? String(d)).join('; ')
      : typeof detalhe === 'string'
        ? detalhe
        : `Erro ${resposta.status}`;
    throw new ErroApi(resposta.status, mensagem);
  }
  return dados as T;
}

export const api = {
  get: <T>(caminho: string) => requisicao<T>('GET', caminho),
  post: <T>(caminho: string, corpo?: unknown) => requisicao<T>('POST', caminho, corpo ?? {}),
  put: <T>(caminho: string, corpo: unknown) => requisicao<T>('PUT', caminho, corpo),
};

// ------------------------------------------------------------------ tipos

export interface Operador {
  id: string;
  nome: string;
  email: string;
}

export interface Cliente {
  id: string;
  nome: string;
  slug: string;
  status: 'ativo' | 'suspenso';
  observacoes: string | null;
  criado_em: string;
  instalacao_id: string | null;
  api_url: string | null;
  front_url: string | null;
  tem_deploy_hook: boolean | null;
  ultimo_status: (StatusInstalacao & { ok?: boolean; erro?: string; etapa?: string }) | null;
  ultimo_status_em: string | null;
  versao_publicada: number | null;
  publicada_em: string | null;
  edicao: string | null;
  nome_plataforma: string | null;
  ultima_versao: number | null;
  ultima_status: string | null;
  licenca_valida_ate: string | null;
  licenca_numero: number | null;
  licenca_situacao: SituacaoLicenca;
}

export interface StatusInstalacao {
  instalacao_id: string;
  versao_app: string;
  versao_config: number;
  edicao: string;
  migracoes: string[] | null;
}

export interface Catalogo {
  perfis_fixos: string[];
  perfis_opcionais: { chave: string; modulo: string | null }[];
  modulos: { chave: string; nome: string; descricao: string; depende_de: string[]; perfis: string[] }[];
  edicoes: {
    chave: string;
    nome: string;
    descricao: string;
    modulos_permitidos: string[];
    modulos_obrigatorios: string[];
    modulos_padrao: string[];
    perfis_permitidos: string[];
    perfis_padrao: string[];
  }[];
}

export interface TesteConexao {
  ok: boolean;
  etapa?: 'catalogo' | 'assinatura';
  erro?: string;
  status?: StatusInstalacao;
  catalogo?: Catalogo;
}

export interface DadosConfig {
  edicao: 'completo' | 'ead';
  marca: { nome: string; nome_curto: string; subtitulo: string; instituicao: string; prefixo_codigos: string };
  tema: { cor_primaria: string; cor_destaque: string; padrao: 'escuro' | 'claro'; permitir_alternar: boolean };
  logos: { logo?: string | null; logo_negativo?: string | null; icone?: string | null };
  modulos_ativos: string[];
  perfis_ativos: string[];
}

export interface VersaoConfig {
  id: string;
  versao: number;
  status: 'rascunho' | 'publicada' | 'falhou';
  versao_instalacao: number | null;
  erro: string | null;
  redeploy_disparado: boolean;
  criado_em: string;
  publicada_em: string | null;
  criado_por_nome: string | null;
  publicada_por_nome: string | null;
  nome_plataforma: string | null;
  edicao: string | null;
}

export interface ResultadoPublicacao {
  versao: number;
  versao_instalacao: number;
  precisa_redeploy: boolean;
  redeploy_disparado: boolean;
  erro_redeploy: string | null;
}

export interface RegistroAuditoria {
  id: number;
  acao: string;
  detalhes: Record<string, unknown> | null;
  ip: string | null;
  criado_em: string;
  operador_nome: string | null;
  cliente_nome: string | null;
  cliente_id: string | null;
}

export const dataHora = (valor?: string | null) =>
  valor ? new Date(valor).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' }) : '—';

// ------------------------------------------------------------------ provisionamento e atualizações

export type StatusJob = 'pendente' | 'em_andamento' | 'aguardando_acao' | 'concluido' | 'falhou' | 'cancelado';

export interface EventoJob {
  id: number;
  passo: string | null;
  nivel: 'info' | 'aviso' | 'erro';
  mensagem: string;
  criado_em: string;
}

export interface Job {
  id: string;
  tipo: 'provisionamento' | 'atualizacao' | 'carga';
  cliente_id: string;
  cliente_nome?: string | null;
  lote_id: string | null;
  status: StatusJob;
  passo: string;
  erro: string | null;
  tentativas: number;
  criado_em: string;
  concluido_em: string | null;
  tem_convite: boolean;
  passos: { chave: string; titulo: string }[];
  acao_manual?: string;
  api_url?: string;
  front_url?: string;
  admin_email?: string;
  versao?: string;
  eventos?: EventoJob[];
}

export interface SituacaoProvedores {
  pendencias: string[];
  versao: string | null;
  repositorio: string | null;
  ref: string;
  regiao_neon: string;
}

export interface ClienteProvisionado {
  cliente_id: string;
  nome: string;
  slug: string;
  api_url: string;
  front_url: string | null;
  status: 'ativo' | 'suspenso';
  versao_publicada: string | null;
  ultimo_status: (StatusInstalacao & { ok?: boolean }) | null;
  ultimo_status_em: string | null;
  tem_banco: boolean;
  tem_projetos: boolean;
}

export interface PainelAtualizacoes {
  versao: string | null;
  ref: string;
  pendencias: string[];
  clientes: ClienteProvisionado[];
  lotes: { lote_id: string; criado_em: string; total: number; concluidos: number; falhas: number; restantes: number; versao: string }[];
}

export interface Lote {
  lote_id: string;
  jobs: Job[];
}

// ------------------------------------------------------------------ licença de uso e cobrança

export type SituacaoLicenca = 'sem_licenca' | 'ativa' | 'aviso' | 'carencia' | 'suspensa';
export type Plano = 'mensal' | 'trimestral' | 'semestral' | 'anual';

export interface Contrato {
  plano: Plano;
  valor: number | string;
  meio: 'BOLETO' | 'PIX' | 'UNDEFINED';
  carencia_dias: number;
  aviso_dias: number;
  antecedencia_cobranca_dias: number;
  pagador_nome: string;
  pagador_documento: string;
  pagador_email: string;
  pagador_telefone: string | null;
  ativo: boolean;
}

export interface Cobranca {
  id: string;
  asaas_id: string | null;
  status: 'pendente' | 'pago' | 'vencido' | 'cancelado' | 'estornado';
  valor: number | string;
  vencimento: string;
  periodo_inicio: string;
  periodo_fim: string;
  invoice_url: string | null;
  boleto_url: string | null;
  pix_copia_cola: string | null;
  pago_em: string | null;
  forma_pagamento: string | null;
  alerta: string | null;
}

export interface LicencaEmitida {
  id: string;
  numero: number;
  valida_ate: string;
  motivo: 'inicial' | 'pagamento' | 'manual' | 'cortesia';
  observacao: string | null;
  emitida_em: string;
  enviada_em: string | null;
  erro_envio: string | null;
  emitida_por_nome: string | null;
}

export interface PainelLicenca {
  situacao: SituacaoLicenca;
  valida_ate: string | null;
  suspensao_em: string | null;
  numero: number | null;
  envio_pendente: boolean;
  erro_envio: string | null;
  contrato: Contrato | null;
  licencas: LicencaEmitida[];
  cobrancas: Cobranca[];
  asaas_configurado: boolean;
}

/** "2026-12-31" -> "31/12/2026" (sem passar por Date, que mudaria o dia pelo fuso). */
export const dataBr = (iso?: string | null) => (iso ? iso.slice(0, 10).split('-').reverse().join('/') : '—');

export const moeda = (valor: number | string) =>
  Number(valor).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });

// ------------------------------------------------------------------ carga inicial (rollout por polo)

export interface GrupoCarga {
  chave: 'polo' | 'cursos';
  tabela: string;
  titulo: string;
  descricao: string;
  selecao: 'um' | 'varios';
  relacionadas: { tabela: string; motivo: string }[];
}

export interface CatalogoCarga {
  configurada: boolean;
  grupos: GrupoCarga[];
}

export interface PoloOrigem {
  id: string;
  nome: string;
  cidade: string | null;
  uf: string | null;
  status: string | null;
  escolas: number;
  usuarios: number;
  alunos: number;
  professores: number;
}

export interface CursoOrigem {
  id: string;
  nome: string;
  modalidade: string | null;
  status: string | null;
  nivel_academico: string | null;
  calendario: string | null;
  disciplinas: number;
  avaliacoes: number;
  materiais: number;
  aulas_ava: number;
}

export interface ParametrosCarga {
  polo: { ativo: boolean; polo_id: string | null; tabelas: string[] };
  cursos: { ativo: boolean; curso_ids: string[]; tabelas: string[] };
}

export interface CargaCliente {
  parametros: ParametrosCarga;
  atualizado_em: string | null;
  atualizado_por_nome: string | null;
  origem_configurada: boolean;
  /** Token do Blob privado da base atual (para copiar os arquivos dos materiais). */
  origem_arquivos_configurada: boolean;
  /** Por que não dá para executar a carga agora numa instalação existente (null = pode). */
  impedimento_execucao: string | null;
  /** Execução avulsa mais recente (não cancelada), para acompanhar. */
  job_atual: string | null;
  execucao: {
    job_id: string;
    tipo: 'provisionamento' | 'carga';
    concluido_em: string | null;
    resultado: Record<string, { lidos: number; inseridos: number }>;
    /** Cópia dos arquivos (null enquanto não terminou). */
    arquivos: { total: number; copiados: number; falhas: number } | null;
  } | null;
}
