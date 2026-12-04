/** Tipos das dashboards por perfil (backend: app/modules/dashboards). */

export interface ResumoUnidade {
  alunos_matriculados: number;
  alunos_ativos: number;
  alunos_em_turma: number;
  novos_alunos: number;
  desistencias: number;
  chamadas: number;
  presencas: number;
  alunos_em_risco: number;
  turmas_ativas: number;
  turmas_planejadas: number;
  formaturas_60d: number;
  turmas_prazo_vencido: number;
  turmas_atrasadas: number;
  aulas_restantes_formacao: number;
  aulas_previstas_periodo: number;
  aulas_cumpridas_periodo: number;
  aulas_ministradas_periodo: number;
  horas_ministradas_periodo: number;
  licencas_disponiveis: number;
  licencas_vendidas: number;
  professores_ativos: number;
  escolas_ativas: number;
  frequencia_pct: number | null;
  taxa_evasao_pct: number | null;
  cumprimento_aulas_pct: number | null;
  taxa_distribuicao_licencas_pct: number | null;
  frequencia_minima_pct: number;
}

export interface EscolaDoPolo {
  id: string;
  nome: string;
  status: string;
  cidade?: string | null;
  alunos_matriculados: number;
  alunos_ativos: number;
  turmas_ativas: number;
  aulas_restantes_formacao: number;
  proxima_formatura: string | null;
  licencas_disponiveis: number;
  frequencia_pct: number | null;
}

export type SituacaoTurma = 'planejada' | 'em_andamento' | 'concluida' | 'cancelada';

export interface TurmaFormacao {
  id: string;
  codigo: string | null;
  nome: string;
  modalidade: string | null;
  turno: string | null;
  data_inicio: string | null;
  data_fim: string | null;
  situacao: SituacaoTurma;
  curso_nome: string | null;
  escola_nome: string | null;
  polo_nome: string | null;
  total_alunos: number;
  aulas_previstas: number;
  aulas_cumpridas: number;
  aulas_atrasadas: number;
  aulas_restantes: number;
  horas_previstas: number;
  horas_cumpridas: number;
  proxima_aula: string | null;
  dias_para_formacao: number | null;
  andamento_pct: number | null;
  frequencia_pct: number | null;
  prazo_vencido: boolean;
}

export interface AlunoUnidade {
  id: string;
  nome: string | null;
  email: string | null;
  numero_matricula: string | null;
  status: string;
  modalidade: string | null;
  escola_nome: string | null;
  turmas: string | null;
  chamadas: number;
  presencas: number;
  faltas: number;
  ultima_presenca: string | null;
  frequencia_pct: number | null;
  em_risco: boolean;
}

export interface ProfessorUnidade {
  id: string;
  nome: string | null;
  email: string | null;
  status: string;
  disciplinas: number;
  turmas: number;
  aulas: number;
  horas: number;
  atas_pendentes: number;
  frequencia_media_pct: number | null;
}

export interface AulaResumo {
  id: string;
  data_prevista: string;
  numero: number;
  horas_previstas: number;
  disciplina_nome: string;
  turma_nome: string;
  turma_id: string;
  horario_inicio?: string | null;
  local_aulas?: string | null;
}

export interface PresencaPorMateria {
  professor_disciplina_id: string;
  disciplina_nome: string;
  turma_nome: string | null;
  aulas_com_chamada: number;
  chamadas: number;
  presencas: number;
  faltas: number;
  frequencia_pct: number | null;
}

export interface AulaMinistrada {
  id: string;
  data_aula: string;
  numero_aula: number;
  tipo: string;
  horas: number;
  ata: string | null;
  observacoes: string | null;
  disciplina_nome: string;
  turma_nome: string | null;
  chamada_total: number;
  chamada_presentes: number;
  materiais: number;
}

export interface MaterialAula {
  id: string;
  data_aula: string | null;
  descricao: string | null;
  arquivo_nome: string | null;
  arquivo_url: string | null;
  arquivo_mime_type: string | null;
  tem_arquivo: boolean;
  criado_em: string;
  disciplina_nome: string;
  turma_nome: string | null;
}

export interface AlunoEmRisco {
  id: string;
  nome: string | null;
  turma_nome: string | null;
  chamadas: number;
  presencas: number;
  frequencia_pct: number | null;
}

export interface ProfessorDetalhe {
  perfil: {
    id: string;
    nome: string | null;
    email: string | null;
    telefone: string | null;
    celular: string | null;
    status: string;
    data_inicio: string | null;
    polo_nome: string | null;
    escola_nome: string | null;
    lotacoes: string | null;
  };
  kpis: {
    aulas: number;
    horas: number;
    atas_registradas: number;
    atas_pendentes: number;
    frequencia_media_pct: number | null;
    presencas: number;
    faltas: number;
    alunos_em_risco: number;
    materiais: number;
  };
  turmas: TurmaFormacao[];
  presenca_por_materia: PresencaPorMateria[];
  aulas: AulaMinistrada[];
  materiais: MaterialAula[];
  atas_pendentes: AulaResumo[];
  proximas_aulas: AulaResumo[];
  alunos_em_risco: AlunoEmRisco[];
  frequencia_minima_pct: number;
}

export interface ChamadaAula {
  id: string;
  data_aula: string;
  numero_aula: number;
  ata: string | null;
  disciplina_nome: string;
  turma_nome: string | null;
  presentes: number;
  total: number;
  alunos: { aluno_id: string; nome: string | null; numero_matricula: string | null; presente: boolean }[];
}

export interface FrequenciaDisciplinaAluno {
  disciplina_id: string;
  disciplina_nome: string;
  turma_id: string | null;
  turma_nome: string | null;
  chamadas: number;
  presencas: number;
  faltas: number;
  aulas_previstas_total: number;
  frequencia_pct: number | null;
  em_risco: boolean;
  faltas_restantes: number | null;
}

export interface ResumoAluno {
  aluno: {
    id: string;
    nome: string | null;
    numero_matricula: string | null;
    status: string;
    modalidade: string | null;
    polo_nome: string | null;
    escola_nome: string | null;
  };
  frequencia_pct: number | null;
  presencas: number;
  faltas: number;
  frequencia_minima_pct: number;
  media_geral: number | null;
  disciplinas_aprovadas: number;
  disciplinas_cursando: number;
  certificados_total: number;
  por_disciplina: FrequenciaDisciplinaAluno[];
  turmas: TurmaFormacao[];
  proximas_aulas: Omit<AulaResumo, 'id' | 'turma_id'>[];
  licencas: { id: string; numero_licenca: string | null; ativada_em: string | null; expirada_em: string | null; disciplina_nome: string | null }[];
  certificados: { id: string; emitido_em: string | null; url_arquivo: string | null; curso_nome: string | null }[];
}

/** 'ao_vivo': aula ao vivo (extra), sempre com a disciplina; turma "Todos os alunos" quando aberta. */
export type TipoItemCalendario = 'realizada' | 'pendente' | 'prevista' | 'registrada' | 'ao_vivo' | 'formatura';

export interface ItemCalendario {
  tipo: TipoItemCalendario;
  disciplina_nome: string | null;
  turma_nome: string | null;
  numero: number | null;
  horas: number | null;
}

export interface CalendarioAulas {
  mes: string;
  inicio: string;
  fim: string;
  dias: { data: string; itens: ItemCalendario[] }[];
}

/** `type` (e não interface) para ser compatível com LinhaMensal do gráfico. */
export type SerieMensalUnidade = {
  mes: string;
  novos_alunos: number;
  desistencias: number;
  aulas: number;
  frequencia_pct: number;
};

export interface Periodo {
  data_inicio: string;
  data_fim: string;
}

/* ------------------------------------------------------------------ */
/* Finanças e Logística                                                */
/* ------------------------------------------------------------------ */

export interface ValorPorChave { chave: string; qtd: number; valor: number }

export interface DashboardFinanceiro {
  periodo: { inicio: string; fim: string };
  periodo_anterior: { inicio: string; fim: string };
  vendas: import('@/features/financeiro/types').VendasKpis;
  variacao: { receita_paga: number | null; pedidos_pagos: number | null; ticket_medio: number | null; recebido: number | null };
  caixa: {
    pagamentos: number;
    recebido: number;
    taxas_gateway: number;
    dias_medio_pagamento: number | null;
    por_meio: ValorPorChave[];
    por_gateway: ValorPorChave[];
  };
  contas_a_receber: {
    vencido_1_30: number;
    vencido_31_60: number;
    vencido_60_mais: number;
    vencido_total: number;
    a_vencer_7: number;
    a_vencer_8_30: number;
    a_vencer_30_mais: number;
    cobrancas_vencidas: number;
    cobrancas_abertas: number;
    total_aberto: number;
    devedores: { polo_id: string | null; polo_nome: string; cobrancas: number; valor: number; vencimento_mais_antigo: string | null }[];
  };
  inadimplencia_pct: number | null;
  ocorrencias: {
    pedidos_cancelados: number;
    valor_cancelado: number;
    cobrancas_canceladas: number;
    segundas_vias: number;
    estornos: number;
    valor_estornado: number;
    cobrancas_falhas: number;
    webhooks_erro: number;
  };
  por_uf: { uf: string; pedidos: number; receita: number }[];
  por_disciplina: { disciplina_id: string | null; nome: string | null; quantidade: number; receita: number }[];
}

export type SerieFinanceira = { mes: string; vendido: number; recebido: number; vencido: number };

export interface PedidoFila {
  id: string;
  numero: string;
  tipo: string;
  status?: string;
  valor_total?: number;
  pago_em?: string | null;
  criado_em?: string;
  enviado_em?: string | null;
  transportadora?: string | null;
  codigo_rastreio?: string | null;
  destino: string | null;
  entrega_cidade: string | null;
  entrega_uf: string | null;
  dias: number;
}

export interface DashboardLogistica {
  periodo: { inicio: string; fim: string };
  fila_total: number;
  fila_ate_2: number;
  fila_3_7: number;
  fila_mais_7: number;
  fila_dias_mais_antigo: number | null;
  fila_kit: number;
  fila_livro: number;
  fila_ead_livro: number;
  fila_troca: number;
  transito_total: number;
  transito_mais_15: number;
  transito_dias_medio: number | null;
  enviados: number;
  entregues: number;
  trocas_concluidas: number;
  dias_pago_envio: number | null;
  mediana_pago_envio: number | null;
  dias_envio_entrega: number | null;
  mediana_envio_entrega: number | null;
  etiquetas_pendentes: number;
  mais_antigos: PedidoFila[];
  transito_atrasado: PedidoFila[];
  transportadoras: { transportadora: string; envios: number; volumes: number; peso_g: number }[];
  destinos: { uf: string; cidade: string; envios: number }[];
  trocas_por_motivo: { motivo: string; trocas: number; livros: number }[];
  estoque: {
    titulos: number;
    unidades: number;
    zerados: number;
    negativos: number;
    baixas_periodo: number;
    ruptura: { disciplina_id: string; nome: string; sku: string | null; demanda: number; saldo: number; falta: number }[];
    sem_saldo: { disciplina_id: string; nome: string; sku: string | null; saldo: number }[];
  };
}

export type SerieLogistica = { mes: string; enviados: number; entregues: number; dias_pago_envio: number };
