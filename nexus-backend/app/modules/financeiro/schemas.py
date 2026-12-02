"""Schemas do módulo Financeiro & Logística (2.4)."""
from __future__ import annotations

from datetime import date, datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

# "kit" = Disciplina (livro + licença), produto vendido a partir da migração 021.
# "troca" = solicitação de troca de licença/livro feita pelo Polo/Escola (migração 026).
# "ead" / "ead_livro" = compra do aluno EAD (disciplina, com ou sem livro físico) — migração 035.
TipoPedido = Literal["livro", "licenca", "kit", "troca", "ead", "ead_livro"]
# Filtro de listagem: além dos tipos, "com_envio" = livro + kit + troca (telas de logística).
# "ead_todos" = ead + ead_livro (vendas para alunos EAD); "polos" = licenca + livro + kit.
TipoFiltro = Literal["livro", "licenca", "kit", "troca", "ead", "ead_livro", "ead_todos", "polos", "com_envio"]
StatusPedido = Literal[
    "aguardando_pagamento",
    "pago_aguardando_envio",
    "enviado",
    "entregue",
    "concluido",
    "cancelado",
    "troca_solicitada",
    "troca",
]
StatusPagamento = Literal["pendente", "pago", "vencido", "cancelado", "estornado", "falhou"]
MeioPagamento = Literal["BOLETO", "PIX", "CREDIT_CARD"]
OrigemStatus = Literal["usuario", "webhook", "cron", "migracao"]


# ---------------------------------------------------------------------------
# Filtros comuns (listas, relatórios e exportações)
# ---------------------------------------------------------------------------

class FiltrosPeriodo(BaseModel):
    data_inicio: Optional[date] = None
    data_fim: Optional[date] = None
    mes: Optional[int] = Field(default=None, ge=1, le=12)
    semestre: Optional[int] = Field(default=None, ge=1, le=2)
    ano: Optional[int] = Field(default=None, ge=2000, le=2100)
    polo_id: Optional[str] = None
    escola_id: Optional[str] = None
    modalidade: Optional[Literal["ead"]] = None
    status: Optional[str] = None
    tipo: Optional[TipoFiltro] = None
    pedido_id: Optional[str] = None
    # Só para pagamentos/boletos (Fase 3D)
    gateway: Optional[str] = None
    meio: Optional[MeioPagamento] = None
    limit: int = Field(default=50, ge=1, le=500)
    offset: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def _intervalo_valido(self) -> "FiltrosPeriodo":
        if self.data_inicio and self.data_fim and self.data_inicio > self.data_fim:
            raise ValueError("data_inicio não pode ser posterior a data_fim")
        return self


# ---------------------------------------------------------------------------
# Produtos
# ---------------------------------------------------------------------------

class ProdutoBase(BaseModel):
    nome: str = Field(min_length=2, max_length=255)
    descricao: Optional[str] = None
    disciplina_id: Optional[str] = None
    preco: float = Field(ge=0)
    peso_g: Optional[int] = Field(default=None, ge=0)
    altura_cm: Optional[float] = Field(default=None, ge=0)
    largura_cm: Optional[float] = Field(default=None, ge=0)
    comprimento_cm: Optional[float] = Field(default=None, ge=0)
    ativo: bool = True


class ProdutoCreate(ProdutoBase):
    tipo: TipoPedido
    sku: str = Field(min_length=2, max_length=64)


class ProdutoUpdate(BaseModel):
    nome: Optional[str] = Field(default=None, min_length=2, max_length=255)
    descricao: Optional[str] = None
    disciplina_id: Optional[str] = None
    preco: Optional[float] = Field(default=None, ge=0)
    peso_g: Optional[int] = Field(default=None, ge=0)
    altura_cm: Optional[float] = Field(default=None, ge=0)
    largura_cm: Optional[float] = Field(default=None, ge=0)
    comprimento_cm: Optional[float] = Field(default=None, ge=0)
    ativo: Optional[bool] = None


class ProdutoResponse(ProdutoBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    tipo: TipoPedido
    sku: str
    criado_em: Optional[datetime] = None
    atualizado_em: Optional[datetime] = None


class ProdutoListResponse(BaseModel):
    total: int
    items: List[ProdutoResponse]


# ---------------------------------------------------------------------------
# Pedidos
# ---------------------------------------------------------------------------

class EnderecoEntrega(BaseModel):
    nome: Optional[str] = Field(default=None, max_length=255)
    cep: Optional[str] = Field(default=None, max_length=16)
    logradouro: Optional[str] = Field(default=None, max_length=255)
    numero: Optional[str] = Field(default=None, max_length=32)
    complemento: Optional[str] = Field(default=None, max_length=255)
    bairro: Optional[str] = Field(default=None, max_length=255)
    cidade: Optional[str] = Field(default=None, max_length=255)
    uf: Optional[str] = Field(default=None, max_length=2)
    telefone: Optional[str] = Field(default=None, max_length=32)


class PedidoItemIn(BaseModel):
    produto_id: str
    quantidade: int = Field(ge=1, le=100000)


class PedidoCreate(BaseModel):
    tipo: TipoPedido
    polo_id: Optional[str] = None  # Polo: assume o do usuário
    escola_id: Optional[str] = None
    itens: List[PedidoItemIn] = Field(min_length=1)
    endereco: Optional[EnderecoEntrega] = None  # padrão: endereço do Polo
    observacao: Optional[str] = Field(default=None, max_length=2000)


class PedidoStatusUpdate(BaseModel):
    """Mudança manual de status (baixa de pagamento offline, conclusão ou cancelamento)."""

    status: Literal["pago_aguardando_envio", "concluido", "cancelado"]
    observacao: Optional[str] = Field(default=None, max_length=2000)
    motivo_cancelamento: Optional[str] = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def _motivo_obrigatorio(self) -> "PedidoStatusUpdate":
        if self.status == "cancelado" and not (self.motivo_cancelamento or "").strip():
            raise ValueError("Informe o motivo do cancelamento")
        return self


class PedidoItemResponse(BaseModel):
    id: str
    produto_id: Optional[str] = None
    disciplina_id: Optional[str] = None
    descricao: Optional[str] = None
    quantidade: int
    valor_unitario: float
    valor_total: float


class PedidoHistoricoResponse(BaseModel):
    id: str
    status_de: Optional[str] = None
    status_para: str
    usuario_id: Optional[str] = None
    origem: str
    observacao: Optional[str] = None
    criado_em: Optional[datetime] = None


class EnvioResponse(BaseModel):
    id: str
    transportadora: Optional[str] = None
    codigo_rastreio: Optional[str] = None
    volumes: int = 1
    peso_total_g: Optional[int] = None
    etiqueta_gerada_em: Optional[datetime] = None
    enviado_por: Optional[str] = None
    enviado_em: Optional[datetime] = None
    observacao: Optional[str] = None


class PedidoEadInfo(BaseModel):
    """Compra de disciplina do aluno EAD ligada ao pedido (tipos ead / ead_livro)."""
    disciplina_id: Optional[str] = None
    disciplina_nome: Optional[str] = None
    turma_nome: Optional[str] = None
    status_pagamento: Optional[str] = None
    liberada_em: Optional[datetime] = None
    numero_matricula: Optional[str] = None
    aluno_email: Optional[str] = None


class PedidoResponse(BaseModel):
    id: str
    numero: str
    tipo: TipoPedido
    status: StatusPedido
    polo_id: Optional[str] = None
    polo_nome: Optional[str] = None
    escola_id: Optional[str] = None
    escola_nome: Optional[str] = None
    aluno_id: Optional[str] = None
    aluno_nome: Optional[str] = None
    solicitante_id: Optional[str] = None
    valor_bruto: float = 0
    desconto: float = 0
    valor_total: float = 0
    fornecedor: Optional[str] = None
    endereco: EnderecoEntrega = Field(default_factory=EnderecoEntrega)
    observacao: Optional[str] = None
    pago_em: Optional[datetime] = None
    cancelado_em: Optional[datetime] = None
    motivo_cancelamento: Optional[str] = None
    enviado_em: Optional[datetime] = None
    entregue_em: Optional[datetime] = None
    criado_em: Optional[datetime] = None
    atualizado_em: Optional[datetime] = None
    itens: List[PedidoItemResponse] = Field(default_factory=list)
    historico: List[PedidoHistoricoResponse] = Field(default_factory=list)
    envios: List[EnvioResponse] = Field(default_factory=list)
    # Troca de licença/livro (tipo "troca")
    troca_motivo: Optional[str] = None
    troca_descricao: Optional[str] = None
    troca_itens: List["TrocaItemResponse"] = Field(default_factory=list)
    ead: Optional[PedidoEadInfo] = None


class PedidoListResponse(BaseModel):
    total: int
    items: List[PedidoResponse]
    limit: int
    offset: int


# ---------------------------------------------------------------------------
# Pagamentos
# ---------------------------------------------------------------------------

class PagamentoResponse(BaseModel):
    id: str
    pedido_id: Optional[str] = None
    pedido_numero: Optional[str] = None
    polo_id: Optional[str] = None
    polo_nome: Optional[str] = None
    escola_id: Optional[str] = None
    aluno_id: Optional[str] = None
    gateway: Optional[str] = None
    ambiente: Optional[str] = None
    gateway_payment_id: Optional[str] = None
    billing_type: Optional[str] = None
    valor: Optional[float] = None
    valor_liquido: Optional[float] = None
    status: Optional[str] = None
    parcelas: Optional[int] = None
    boleto_url: Optional[str] = None
    invoice_url: Optional[str] = None
    linha_digitavel: Optional[str] = None
    pix_copia_cola: Optional[str] = None
    vencimento_em: Optional[date] = None
    pago_em: Optional[datetime] = None
    cancelado_em: Optional[datetime] = None
    descricao: Optional[str] = None
    criado_em: Optional[datetime] = None


class PagamentoListResponse(BaseModel):
    total: int
    items: List[PagamentoResponse]
    limit: int
    offset: int


# ---------------------------------------------------------------------------
# Gateways e cobrança (Fase 2)
# ---------------------------------------------------------------------------

GatewayNome = Literal["asaas", "pagbank", "mercadopago", "fake"]  # fake = Simulador (só sandbox)
Ambiente = Literal["sandbox", "producao"]


class SimularPagamentoRequest(BaseModel):
    status: Literal["pago", "vencido", "cancelado"]


class CobrancaRequest(BaseModel):
    meio: Literal["BOLETO", "PIX"]
    gateway: Optional[GatewayNome] = None  # padrão: gateway marcado como padrão no ambiente


class GatewayConfigUpdate(BaseModel):
    """Só os campos enviados são alterados. Credencial vazia ("") remove o valor."""

    credenciais: Optional[dict[str, Optional[str]]] = None
    webhook_token: Optional[str] = Field(default=None, max_length=500)
    ativo: Optional[bool] = None
    padrao: Optional[bool] = None


# ---------------------------------------------------------------------------
# Fase 3B: regras de pagamento e checkout
# ---------------------------------------------------------------------------

MeioCobranca = Literal["BOLETO", "PIX"]


class RegraPagamentoBase(BaseModel):
    nome: str = Field(min_length=2, max_length=128)
    aplica_tipo_pedido: Optional[TipoPedido] = None  # None = todos
    aplica_polo_id: Optional[str] = None  # None = todos os Polos
    meios_permitidos: List[MeioCobranca] = Field(default_factory=lambda: ["BOLETO", "PIX"], min_length=1)
    gateway_preferido: Optional[GatewayNome] = None  # None = gateway padrão do ambiente
    dias_vencimento: int = Field(default=3, ge=1, le=60)
    multa_pct: float = Field(default=0, ge=0, le=100)
    juros_mes_pct: float = Field(default=0, ge=0, le=100)
    desconto_antecipado_pct: float = Field(default=0, ge=0, le=100)
    valor_minimo: float = Field(default=0, ge=0)
    prioridade: int = Field(default=100, ge=0, le=10000)  # menor = avaliada primeiro
    ativo: bool = True

    @model_validator(mode="after")
    def _meios_unicos(self) -> "RegraPagamentoBase":
        self.meios_permitidos = list(dict.fromkeys(self.meios_permitidos))
        return self


class RegraPagamentoCreate(RegraPagamentoBase):
    pass


class RegraPagamentoUpdate(BaseModel):
    nome: Optional[str] = Field(default=None, min_length=2, max_length=128)
    aplica_tipo_pedido: Optional[TipoPedido] = None
    aplica_polo_id: Optional[str] = None
    meios_permitidos: Optional[List[MeioCobranca]] = Field(default=None, min_length=1)
    gateway_preferido: Optional[GatewayNome] = None
    dias_vencimento: Optional[int] = Field(default=None, ge=1, le=60)
    multa_pct: Optional[float] = Field(default=None, ge=0, le=100)
    juros_mes_pct: Optional[float] = Field(default=None, ge=0, le=100)
    desconto_antecipado_pct: Optional[float] = Field(default=None, ge=0, le=100)
    valor_minimo: Optional[float] = Field(default=None, ge=0)
    prioridade: Optional[int] = Field(default=None, ge=0, le=10000)
    ativo: Optional[bool] = None


class RegraPagamentoResponse(BaseModel):
    id: str
    nome: str
    aplica_tipo_pedido: Optional[str] = None
    aplica_polo_id: Optional[str] = None
    polo_nome: Optional[str] = None
    meios_permitidos: List[str]
    gateway_preferido: Optional[str] = None
    dias_vencimento: int
    multa_pct: float = 0
    juros_mes_pct: float = 0
    desconto_antecipado_pct: float = 0
    valor_minimo: float = 0
    prioridade: int
    ativo: bool
    generica: bool = False  # sem filtros: fallback que garante o checkout
    criado_em: Optional[datetime] = None
    atualizado_em: Optional[datetime] = None


class CheckoutOpcoesResponse(BaseModel):
    regra_id: Optional[str] = None
    regra_nome: str
    meios: List[str]
    dias_vencimento: int
    vencimento: date
    multa_pct: float = 0
    juros_mes_pct: float = 0
    desconto_antecipado_pct: float = 0


class CheckoutRequest(PedidoCreate):
    """Cria o pedido e já gera a cobrança (boleto/PIX)."""

    meio: MeioCobranca


class CheckoutResponse(BaseModel):
    pedido: PedidoResponse
    pagamento: Optional[PagamentoResponse] = None
    # Preenchido quando o pedido foi criado mas a cobrança falhou (pode tentar de novo no detalhe).
    erro_cobranca: Optional[str] = None


# ---------------------------------------------------------------------------
# Fase 3C: logística
# ---------------------------------------------------------------------------

class EnvioCreate(BaseModel):
    transportadora: str = Field(min_length=2, max_length=64)
    codigo_rastreio: Optional[str] = Field(default=None, max_length=64)
    volumes: int = Field(default=1, ge=1, le=999)
    peso_total_g: Optional[int] = Field(default=None, ge=0)
    observacao: Optional[str] = Field(default=None, max_length=2000)


# ---------------------------------------------------------------------------
# Estoque Central de livros (por Disciplina)
# ---------------------------------------------------------------------------

class EstoqueItemResponse(BaseModel):
    disciplina_id: str
    disciplina_nome: str
    sku: Optional[str] = None
    curso_id: Optional[str] = None
    curso_nome: Optional[str] = None
    semestre: Optional[int] = None
    disciplina_ativa: bool = True
    quantidade: int = 0
    atualizado_em: Optional[datetime] = None


class EstoqueListResponse(BaseModel):
    total: int
    items: List[EstoqueItemResponse]


class EstoqueEntradaRequest(BaseModel):
    quantidade: int = Field(gt=0, le=1_000_000)
    observacao: Optional[str] = Field(default=None, max_length=500)


class EstoqueAjusteRequest(BaseModel):
    """Define o saldo contado no inventário; o motivo fica no histórico."""

    quantidade: int = Field(ge=0, le=1_000_000)
    observacao: str = Field(min_length=3, max_length=500)


class EstoqueMovimentacaoResponse(BaseModel):
    id: str
    disciplina_id: str
    tipo: Literal["entrada", "ajuste", "baixa_envio", "troca_entrada", "troca_saida"]
    quantidade: int
    saldo_apos: int
    pedido_id: Optional[str] = None
    pedido_numero: Optional[str] = None
    usuario_id: Optional[str] = None
    usuario_nome: Optional[str] = None
    observacao: Optional[str] = None
    criado_em: Optional[datetime] = None


# ---------------------------------------------------------------------------
# Troca de licença/livro (Polo e Escola)
# ---------------------------------------------------------------------------

MotivoTroca = Literal["disciplina_errada", "mudanca_turma", "livro_defeito", "outro"]


class TrocaItemIn(BaseModel):
    disciplina_devolver_id: str
    disciplina_receber_id: str
    quantidade: int = Field(ge=1, le=100000)

    @model_validator(mode="after")
    def _distintas(self) -> "TrocaItemIn":
        if self.disciplina_devolver_id == self.disciplina_receber_id:
            raise ValueError("A disciplina a receber deve ser diferente da disciplina a devolver")
        return self


class TrocaCreate(BaseModel):
    itens: List[TrocaItemIn] = Field(min_length=1, max_length=50)
    motivo: MotivoTroca
    descricao: Optional[str] = Field(default=None, max_length=2000)
    endereco: Optional["EnderecoEntrega"] = None  # padrão: endereço do Polo

    @model_validator(mode="after")
    def _descricao_quando_outro(self) -> "TrocaCreate":
        if self.motivo == "outro" and not (self.descricao or "").strip():
            raise ValueError("Descreva o motivo da troca")
        return self


class TrocaRecusa(BaseModel):
    motivo: str = Field(min_length=3, max_length=2000)


class TrocaItemResponse(BaseModel):
    id: Optional[str] = None
    disciplina_devolver_id: str
    disciplina_devolver_nome: Optional[str] = None
    disciplina_receber_id: str
    disciplina_receber_nome: Optional[str] = None
    quantidade: int


class EntregaConfirmar(BaseModel):
    observacao: Optional[str] = Field(default=None, max_length=2000)


class PedidoUpdate(BaseModel):
    """Edição do pedido. Itens só enquanto aguarda pagamento e sem cobrança pendente."""

    endereco: Optional[EnderecoEntrega] = None
    observacao: Optional[str] = Field(default=None, max_length=2000)
    itens: Optional[List[PedidoItemIn]] = Field(default=None, min_length=1)


# ---------------------------------------------------------------------------
# Fase 3D: vendas
# ---------------------------------------------------------------------------

class VendasStatusItem(BaseModel):
    status: str
    pedidos: int
    valor: float


class VendasPoloItem(BaseModel):
    polo_id: Optional[str] = None
    polo_nome: Optional[str] = None
    pedidos_pagos: int
    receita: float


class VendasKpisResponse(BaseModel):
    pedidos: int  # exceto cancelados
    pedidos_pagos: int
    receita_paga: float
    a_receber: float  # pedidos aguardando pagamento
    vencido: float  # cobranças vencidas de pedidos ainda não pagos
    ticket_medio: float
    receita_licencas: float
    receita_livros: float
    receita_kits: float = 0  # Disciplinas (livro + licença)
    receita_ead: float = 0  # vendas para alunos EAD (disciplina, com ou sem livro)
    vendas_ead: int = 0
    vendas_ead_livro: int = 0
    licencas_vendidas: int
    livros_vendidos: int
    por_status: List[VendasStatusItem]
    top_polos: List[VendasPoloItem]


class VendasSerieItem(BaseModel):
    mes: str  # YYYY-MM
    pedidos: int
    pedidos_pagos: int
    receita: float


PedidoResponse.model_rebuild()
TrocaCreate.model_rebuild()
