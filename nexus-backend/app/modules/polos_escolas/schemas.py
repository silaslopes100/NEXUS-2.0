"""Schemas Pydantic v2 do módulo `polos_escolas` do NEXUS 2.0."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.core.documentos import (
    DocumentoInternacional,
    documento_valido,
    normalizar_documento,
    validar_identificacao,
)
from app.core.endereco import validar_endereco


# =========================================================================
# Comuns
# =========================================================================

class MessageResponse(BaseModel):
    message: str


def _doc(doc: DocumentoInternacional) -> Dict[str, Optional[str]]:
    """Argumentos de validar_identificacao a partir dos campos do documento internacional."""
    return {
        "doc_tipo": doc.doc_internacional_tipo,
        "doc_numero": doc.doc_internacional_numero,
        "doc_pais": doc.doc_internacional_pais,
    }


class EnderecoSchema(BaseModel):
    logradouro: str = ""
    numero: str = ""
    complemento: str = ""
    bairro: str = ""
    cidade: str = ""
    estado: str = ""
    cep: str = ""
    pais: str = "BR"


class EnderecoInput(EnderecoSchema):
    """Endereço recebido da API: CEP/UF brasileiros ou código postal/estado livres no exterior."""

    @model_validator(mode="after")
    def _validar(self):
        pais, cep, estado = validar_endereco(self.pais, self.cep, self.estado)
        self.pais, self.cep, self.estado = pais, cep or "", estado or ""
        return self


class DadosFiscaisSchema(BaseModel):
    """Pagador das cobranças nos gateways (Asaas, PagBank, Mercado Pago)."""

    documento_fiscal: Optional[str] = Field(default=None, description="CPF ou CNPJ (com ou sem máscara)")
    razao_social: Optional[str] = Field(default=None, max_length=255)
    email_financeiro: Optional[EmailStr] = None
    telefone_financeiro: Optional[str] = Field(default=None, max_length=32)

    @field_validator("documento_fiscal")
    @classmethod
    def _documento(cls, valor: Optional[str]) -> Optional[str]:
        if valor is None or not valor.strip():
            return None
        if not documento_valido(valor):
            raise ValueError("CPF/CNPJ inválido")
        return normalizar_documento(valor)

    @field_validator("razao_social", "telefone_financeiro", mode="before")
    @classmethod
    def _vazio_para_none(cls, valor):
        return valor.strip() or None if isinstance(valor, str) else valor

    @field_validator("email_financeiro", mode="before")
    @classmethod
    def _email_vazio(cls, valor):
        return None if isinstance(valor, str) and not valor.strip() else valor


# =========================================================================
# 1. Polos
# =========================================================================

class PoloCreateRequest(BaseModel):
    """Cria o Polo. O coordenador pode ser um usuário existente (coordenador_usuario_id)
    ou criado automaticamente a partir dos campos manuais (coordenador_*)."""

    nome: str = Field(min_length=2)
    endereco: Optional[EnderecoInput] = None
    dados_fiscais: Optional[DadosFiscaisSchema] = None

    # Opção 1: vincular usuário existente (promovido a coordenador_polo se necessário)
    coordenador_usuario_id: Optional[str] = None

    # Opção 2: criar novo usuário coordenador (campos manuais)
    coordenador_nome: Optional[str] = None
    coordenador_cpf: Optional[str] = None
    coordenador_doc: Optional[DocumentoInternacional] = None  # alternativa ao CPF (estrangeiro)
    coordenador_email: Optional[EmailStr] = None
    coordenador_senha: Optional[str] = Field(default=None, min_length=8)

    @model_validator(mode="after")
    def _validar_coordenador(self):
        # Normaliza strings vazias vindas do frontend para None
        if self.coordenador_usuario_id is not None and not self.coordenador_usuario_id.strip():
            self.coordenador_usuario_id = None
        if not self.coordenador_usuario_id:
            if not (self.coordenador_nome and self.coordenador_email and self.coordenador_senha):
                raise ValueError("Informe 'coordenador_usuario_id' OU os campos 'coordenador_nome', 'coordenador_cpf' (ou documento internacional), 'coordenador_email' e 'coordenador_senha'")
            doc = self.coordenador_doc or DocumentoInternacional()
            self.coordenador_cpf = validar_identificacao(self.coordenador_cpf, **_doc(doc))
        return self


class PoloUpdateRequest(BaseModel):
    """Atualiza o Polo. Permite trocar o usuário coordenador vinculado."""

    nome: Optional[str] = None
    endereco: Optional[EnderecoInput] = None
    dados_fiscais: Optional[DadosFiscaisSchema] = None
    status: Optional[str] = Field(default=None, pattern="^(ativo|inativo)$")

    # NOVO: vincular um usuário existente (perfil coordenador_polo)
    coordenador_usuario_id: Optional[str] = None

    # Sincronização de dados do coordenador (comportamento existente)
    coordenador_nome: Optional[str] = None
    coordenador_cpf: Optional[str] = None
    coordenador_doc: Optional[DocumentoInternacional] = None
    coordenador_email: Optional[EmailStr] = None
    coordenador_senha: Optional[str] = Field(default=None, min_length=8)


class PoloResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    nome: str
    endereco: EnderecoSchema
    status: str = "ativo"
    coordenador_id: Optional[str] = None
    coordenador_nome: Optional[str] = None
    coordenador_cpf: Optional[str] = None
    coordenador_doc: Optional[DocumentoInternacional] = None
    coordenador_email: Optional[str] = None
    dados_fiscais: DadosFiscaisSchema = Field(default_factory=DadosFiscaisSchema)
    criado_em: Optional[datetime] = None
    atualizado_em: Optional[datetime] = None


class PoloListResponse(BaseModel):
    total: int
    items: List[PoloResponse]
    limit: int
    offset: int


# =========================================================================
# 2. Escolas
# =========================================================================

class EscolaCreateRequest(BaseModel):
    """Cria a escola e cria ou vincula seu secretário."""

    nome: str = Field(min_length=2)
    endereco: Optional[EnderecoInput] = None
    secretario_usuario_id: Optional[str] = None
    secretario_nome: Optional[str] = Field(default=None, min_length=1)
    secretario_cpf: Optional[str] = Field(default=None, max_length=14)
    secretario_doc: Optional[DocumentoInternacional] = None  # alternativa ao CPF (estrangeiro)
    secretario_email: Optional[EmailStr] = None
    secretario_senha: Optional[str] = Field(default=None, min_length=8)

    @model_validator(mode="after")
    def _validar_secretario(self):
        if self.secretario_usuario_id is not None:
            self.secretario_usuario_id = self.secretario_usuario_id.strip() or None
        if self.secretario_usuario_id:
            if any((self.secretario_nome, self.secretario_cpf, self.secretario_doc, self.secretario_email,
                    self.secretario_senha)):
                raise ValueError("Informe um usuário existente ou os dados de um novo secretário, não ambos")
        elif not all((self.secretario_nome, self.secretario_email, self.secretario_senha)):
            raise ValueError("Informe um usuário existente ou todos os dados do novo secretário")
        else:
            doc = self.secretario_doc or DocumentoInternacional()
            self.secretario_cpf = validar_identificacao(self.secretario_cpf, **_doc(doc))
        return self


class EscolaUpdateRequest(BaseModel):
    """Atualiza a Escola. Permite trocar de polo e vincular outro secretário."""

    nome: Optional[str] = None
    endereco: Optional[EnderecoInput] = None
    status: Optional[str] = Field(default=None, pattern="^(ativo|inativo)$")

    # NOVO: permitir mover a escola para outro polo
    polo_id: Optional[str] = None

    # NOVO: vincular um usuário existente (perfil secretario_escola)
    secretario_usuario_id: Optional[str] = None

    # Sincronização de dados do secretário (comportamento existente)
    secretario_nome: Optional[str] = None
    secretario_cpf: Optional[str] = None
    secretario_doc: Optional[DocumentoInternacional] = None
    secretario_email: Optional[EmailStr] = None
    secretario_senha: Optional[str] = Field(default=None, min_length=8)


class EscolaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    polo_id: Optional[str] = None  # escolas migradas sem polo no legado
    polo_nome: Optional[str] = None
    nome: str
    endereco: EnderecoSchema
    status: str = "ativo"
    secretario_id: Optional[str] = None
    secretario_nome: Optional[str] = None
    secretario_cpf: Optional[str] = None
    secretario_doc: Optional[DocumentoInternacional] = None
    secretario_email: Optional[str] = None
    total_turmas: int = 0
    criado_em: Optional[datetime] = None
    atualizado_em: Optional[datetime] = None


class EscolaListResponse(BaseModel):
    total: int
    items: List[EscolaResponse]
    limit: int
    offset: int


class TurmaEscolaCreateRequest(BaseModel):
    nome: str = Field(min_length=2)
    curso_id: Optional[str] = None
    data_inicio: Optional[date] = None
    data_fim: Optional[date] = None


class TurmaEscolaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    escola_id: str
    polo_id: Optional[str] = None
    curso_id: Optional[str] = None
    nome: str
    data_inicio: Optional[date] = None
    data_fim: Optional[date] = None
    total_alunos: int = 0
    criado_em: Optional[datetime] = None


class TurmaEscolaListResponse(BaseModel):
    total: int
    items: List[TurmaEscolaResponse]
    limit: int
    offset: int


class AulaEscolaResponse(BaseModel):
    id: str
    professor_id: str
    professor_nome: str = ""
    materia_id: Optional[str] = None
    data_aula: date
    conteudo: Optional[str] = None
    total_aulas_previstas: Optional[int] = None
    criado_em: Optional[datetime] = None


class AulaEscolaListResponse(BaseModel):
    total: int
    items: List[AulaEscolaResponse]
    limit: int
    offset: int


# =========================================================================
# 3. Vinculação de Usuários (NOVO)
# =========================================================================

class UsuarioVinculavelResponse(BaseModel):
    """Usuário elegível para ser vinculado a um Polo ou Escola."""
    model_config = ConfigDict(from_attributes=True)

    id: str
    nome: str
    sobrenome: Optional[str] = ""
    email: Optional[str] = None
    cpf: Optional[str] = None
    perfil_nome: Optional[str] = None
    polo_id: Optional[str] = None
    escola_id: Optional[str] = None
    status: Optional[str] = None


class UsuarioVinculavelListResponse(BaseModel):
    total: int
    items: List[UsuarioVinculavelResponse]
    limit: int
    offset: int


# =========================================================================
# 4. Dashboard do Polo (RN-03, RN-04)
# =========================================================================

class DashboardPoloKpisResponse(BaseModel):
    total_licencas_compradas: int
    total_licencas_vendidas_alunos: int
    total_licencas_nao_vendidas: int
    total_nao_vendidas_escolas: int
    total_nao_vendidas_polo: int
    taxa_conversao_global: float
    taxa_distribuicao: float


class ResumoOperacionalPoloResponse(BaseModel):
    """Contagens operacionais do Polo (tela de detalhe)."""

    escolas: int
    turmas: int
    professores: int
    alunos: int
    aulas: int
    licencas_estoque: int
    licencas_atribuidas: int
    licencas_movimentacoes: int
    pedidos_licencas: int
    pedidos_livros: int


class FunilSerieItem(BaseModel):
    escola_id: Optional[str] = None
    escola_nome: str
    compradas: int = 0
    distribuidas_escolas: int = 0
    vendidas_alunos: int = 0
    nao_vendidas_escolas: int = 0
    nao_vendidas_polo: int = 0


class DashboardFunilResponse(BaseModel):
    polo_id: str
    series: List[FunilSerieItem]


class TreemapNode(BaseModel):
    nome: str
    valor: int
    tipo: str
    filhos: List["TreemapNode"] = Field(default_factory=list)


TreemapNode.model_rebuild()


class DashboardTreemapResponse(BaseModel):
    polo_id: str
    raiz: TreemapNode


class DrilldownAluno(BaseModel):
    nivel: str = "Aluno"
    aluno_id: str
    nome: str
    qtd_comprada: int = 0
    qtd_vendida: int
    qtd_nao_vendida: int = 0
    percentual_ociosidade: float = 0.0


class DrilldownEscola(BaseModel):
    nivel: str = "Escola"
    escola_id: str
    nome: str
    qtd_comprada: int
    qtd_vendida: int
    qtd_nao_vendida: int
    percentual_ociosidade: float
    alunos: List[DrilldownAluno] = Field(default_factory=list)


class DrilldownPolo(BaseModel):
    nivel: str = "Polo"
    polo_id: str
    nome: str
    qtd_comprada: int
    qtd_vendida: int
    qtd_nao_vendida: int
    percentual_ociosidade: float
    escolas: List[DrilldownEscola] = Field(default_factory=list)


class DashboardDrilldownResponse(BaseModel):
    polo: DrilldownPolo


class AlertaResponse(BaseModel):
    nivel: str
    escopo: str
    referencia_id: str
    referencia_nome: str
    mensagem: str


class AlertaListResponse(BaseModel):
    total: int
    items: List[AlertaResponse]


# =========================================================================
# 5. Relatório Dinâmico Hierárquico
# =========================================================================

class RelatorioDrilldownLinha(BaseModel):
    nivel: str
    campo: str
    descricao: str
    formula: str


class RelatorioDrilldownTotais(BaseModel):
    total_vendidas_por_escola: int
    total_nao_vendidas_por_escola: int
    total_nao_vendidas_por_polo: int


class RelatorioDrilldownResponse(BaseModel):
    polo_id: str
    linhas: List[RelatorioDrilldownLinha]
    totais: RelatorioDrilldownTotais


# =========================================================================
# 6. Fluxo de Licenças (RN-02)
# =========================================================================

# Estoque por disciplina (Fase 3A): `disciplina_id` ausente/None = saldo "Sem disciplina".

class LicencaCompraRequest(BaseModel):
    quantidade: int = Field(gt=0)
    fornecedor: str = Field(min_length=1)
    valor_unitario: float = Field(ge=0)
    data: date
    disciplina_id: Optional[str] = None


class LicencaDistribuirRequest(BaseModel):
    escola_id: str
    quantidade: int = Field(gt=0)
    disciplina_id: Optional[str] = None


class LicencaVenderRequest(BaseModel):
    aluno_id: str
    quantidade: int = Field(gt=0, le=1)
    disciplina_id: Optional[str] = None


class LicencaDevolverEscolaRequest(BaseModel):
    quantidade: int = Field(gt=0)
    disciplina_id: Optional[str] = None


class LicencaDevolverAlunoRequest(BaseModel):
    """Devolução da licença do aluno. Com várias licenças ativas, informe `licenca_id`."""

    aluno_id: Optional[str] = None
    licenca_id: Optional[str] = None


class LicencaReclassificarRequest(BaseModel):
    """Move saldo do Polo entre disciplinas (padrão: do balde "Sem disciplina")."""

    de_disciplina_id: Optional[str] = None
    para_disciplina_id: Optional[str] = None
    quantidade: int = Field(gt=0)


class EstoqueDisciplinaItem(BaseModel):
    materia_id: Optional[str] = None
    disciplina_nome: Optional[str] = None
    quantidade_disponivel: int = 0
    quantidade_vendida: int = 0


class EstoqueDisciplinaResponse(BaseModel):
    polo_id: Optional[str] = None
    escola_id: Optional[str] = None
    total_disponivel: int
    total_vendida: int
    items: List[EstoqueDisciplinaItem]


class LicencaAlunoAtivaResponse(BaseModel):
    id: str
    aluno_id: str
    escola_id: Optional[str] = None
    polo_id: Optional[str] = None
    materia_id: Optional[str] = None
    disciplina_nome: Optional[str] = None
    numero_licenca: Optional[str] = None  # código de acesso do aluno (login por licença)
    ativada_em: Optional[datetime] = None


class LicencaDistribuirAlunosRequest(BaseModel):
    """Polo → alunos de uma turma (1 licença da disciplina por aluno)."""

    disciplina_id: str
    turma_id: str
    aluno_ids: List[str] = Field(min_length=1, max_length=500)


class LicencaAlunoNumero(BaseModel):
    licenca_id: str
    aluno_id: str
    aluno_nome: Optional[str] = None
    numero_licenca: str


class LicencaDistribuirAlunosResponse(BaseModel):
    distribuidas: int
    ja_possuiam: int
    licencas: List[LicencaAlunoNumero]


class LicencaLiberarItem(BaseModel):
    disciplina_id: str
    quantidade: int = Field(gt=0, le=100000)


class LicencaLiberarRequest(BaseModel):
    """Admin libera licenças ao Polo sem cobrança (registro de liberação)."""

    itens: List[LicencaLiberarItem] = Field(min_length=1)
    enviar_livros: bool = False  # cria pedido kit R$ 0,00 para a logística enviar os livros
    observacao: Optional[str] = Field(default=None, max_length=500)


class MovimentacaoLicencaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    tipo: str
    polo_id: Optional[str] = None
    escola_id: Optional[str] = None
    aluno_id: Optional[str] = None
    materia_id: Optional[str] = None
    disciplina_nome: Optional[str] = None
    quantidade: int
    valor_unitario: Optional[float] = None
    status: str
    actor_id: Optional[str] = None
    observacao: Optional[str] = None
    criado_em: Optional[datetime] = None


class MovimentacaoListResponse(BaseModel):
    total: int
    items: List[MovimentacaoLicencaResponse]
    limit: int
    offset: int


# =========================================================================
# 7. Dashboard da Escola
# =========================================================================

class DashboardEscolaKpisResponse(BaseModel):
    licencas_recebidas: int
    licencas_vendidas: int
    licencas_nao_vendidas: int
    taxa_conversao: float
    taxa_ociosidade: float


class ResumoOperacionalEscolaResponse(BaseModel):
    """Contagens operacionais da Escola (drawer de detalhe)."""

    alunos: int
    aulas: int
    licencas_estoque: int
    licencas_alunos: int
    licencas_atribuidas: int
    licencas_movimentacoes: int
    pedidos_licencas: int
    pedidos_livros: int
    professores: int
    turmas: int


class DonutResponse(BaseModel):
    vendidas: int
    nao_vendidas: int


class TopAlunoResponse(BaseModel):
    aluno_id: str
    nome: str
    qtd_licencas: int


class AlunoDrilldownEscolaResponse(BaseModel):
    aluno_id: str
    nome: str
    qtd_licencas: int
    data_venda_ativacao: Optional[datetime] = None
    status: str


class AlunoDrilldownEscolaListResponse(BaseModel):
    total: int
    items: List[AlunoDrilldownEscolaResponse]
    limit: int
    offset: int


class EvolucaoMesItem(BaseModel):
    ano: int
    mes: int
    vendidas: int
    distribuidas: int


class EvolucaoResponse(BaseModel):
    escola_id: str
    items: List[EvolucaoMesItem]


# =========================================================================
# 8. Financeiro
# =========================================================================

class CompraLicencaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    polo_id: str
    fornecedor: Optional[str] = None
    quantidade: int
    valor_unitario: Optional[float] = None
    valor_total: Optional[float] = None
    data_compra: date
    boleto_id: Optional[str] = None
    criado_em: Optional[datetime] = None


class CompraLicencaListResponse(BaseModel):
    total: int
    items: List[CompraLicencaResponse]
    limit: int
    offset: int


class BoletoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    polo_id: str
    compra_id: Optional[str] = None
    valor: Optional[float] = None
    status: str
    data_vencimento: Optional[date] = None
    asaas_id: Optional[str] = None
    url_pdf: Optional[str] = None
    criado_em: Optional[datetime] = None


class BoletoListResponse(BaseModel):
    total: int
    items: List[BoletoResponse]
    limit: int
    offset: int


# =========================================================================
# 9. Alunos do Polo
# =========================================================================

class AlunoPoloResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    usuario_id: Optional[str] = None
    numero_matricula: Optional[str] = None
    data_nascimento: Optional[date] = None
    nome: str
    sobrenome: Optional[str] = ""
    email: Optional[str] = None
    cpf: Optional[str] = None
    escola_id: Optional[str] = None
    modalidade: str = "polo"
    status: str = "ativo"
    convite_enviado: Optional[bool] = None
    quantidade_presencas: int = 0
    percentual_presenca: float = 0.0
    criado_em: Optional[datetime] = None


class AlunoPoloListResponse(BaseModel):
    total: int
    items: List[AlunoPoloResponse]
    limit: int
    offset: int


class AlunoUpdateRequest(BaseModel):
    nome: Optional[str] = None
    sobrenome: Optional[str] = None
    email: Optional[EmailStr] = None
    escola_id: Optional[str] = None
    modalidade: Optional[str] = Field(default=None, pattern="^(polo|escola|ead)$")
    status: Optional[str] = Field(default=None, pattern="^(ativo|inativo|desistente)$")


class NotaCreateRequest(BaseModel):
    materia_id: str
    valor: float = Field(ge=0, le=10)
    descricao: Optional[str] = None


class AlunoCreateRequest(DocumentoInternacional):
    nome: str = Field(min_length=1)
    sobrenome: Optional[str] = ""
    cpf: Optional[str] = Field(default=None, max_length=14)  # ou documento internacional
    email: EmailStr
    data_nascimento: date
    escola_id: Optional[str] = None
    modalidade: str = Field(default="polo", pattern="^(polo|escola|ead)$")

    @model_validator(mode="after")
    def _identificacao(self):
        self.cpf = validar_identificacao(self.cpf, **_doc(self))
        return self


class AlunoVincularUsuarioRequest(BaseModel):
    usuario_id: str = Field(min_length=1)
    data_nascimento: date
    escola_id: Optional[str] = None
    modalidade: str = Field(default="polo", pattern="^(polo|escola|ead)$")


class TrocaPoloRequest(BaseModel):
    polo_destino_id: str


class MigracaoModalidadeRequest(BaseModel):
    modalidade_destino: str = Field(pattern="^(polo|escola|ead)$")


class RequisicaoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    aluno_id: str
    tipo: str
    polo_origem_id: Optional[str] = None
    polo_destino_id: Optional[str] = None
    modalidade_destino: Optional[str] = None
    status: str
    solicitado_por: Optional[str] = None
    criado_em: Optional[datetime] = None


class RequisicaoListResponse(BaseModel):
    total: int
    items: List[RequisicaoResponse]
    limit: int
    offset: int


class AlunoDesistenteResponse(BaseModel):
    aluno_id: str
    nome: str
    polo_id: Optional[str] = None
    ultima_movimentacao_em: Optional[datetime] = None
    dias_sem_movimentacao: int


class AlunoDesistenteListResponse(BaseModel):
    total: int
    items: List[AlunoDesistenteResponse]


# =========================================================================
# 10. Professores
# =========================================================================

class ProfessorDashboardResponse(BaseModel):
    quantidade_aulas: int
    horas_aulas: float


class ProfessorListItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    usuario_id: str
    nome: str
    email: Optional[str] = None
    polo_id: Optional[str] = None
    escola_id: Optional[str] = None
    status: str = "ativo"
    quantidade_aulas: int = 0
    horas_totais: int = 0


class ProfessorListResponse(BaseModel):
    total: int
    items: List[ProfessorListItemResponse]
    limit: int
    offset: int


class ProfessorCardResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    usuario_id: str
    nome: str
    email: Optional[str] = None
    polo_id: Optional[str] = None
    escola_id: Optional[str] = None
    materias: List[str] = Field(default_factory=list)
    data_inicio: Optional[date] = None
    quantidade_aulas: int = 0
    horas_totais: int = 0
    valor_hora_aula: Optional[float] = None
    pix: Optional[str] = None
    conteudo_programatico: Optional[str] = None
    status: str = "ativo"


class AnexoAulaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    aula_id: str
    nome: str
    url: str
    tipo: Optional[str] = None
    data_aula: Optional[date] = None
    materia_id: Optional[str] = None
    criado_em: Optional[datetime] = None


class AtaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    aula_id: str
    professor_id: str
    conteudo: Optional[str] = None
    url_pdf: Optional[str] = None
    criado_em: Optional[datetime] = None


class ChamadaAlunoResponse(BaseModel):
    aluno_id: str
    nome: str
    presencas: int
    total_aulas_previstas: int
    percentual_presenca: float


class ChamadaResponse(BaseModel):
    materia_id: str
    itens: List[ChamadaAlunoResponse]


class ProfessorUpdateRequest(BaseModel):
    perfil: Optional[str] = None
    materias: Optional[List[str]] = None
    polo_id: Optional[str] = None
    escola_id: Optional[str] = None
    data_inicio: Optional[date] = None
    quantidade_aulas: Optional[int] = None
    horas_totais: Optional[int] = None
    pix: Optional[str] = None
    valor_hora_aula: Optional[float] = None
    conteudo_programatico: Optional[str] = None
    status: Optional[str] = Field(default=None, pattern="^(ativo|inativo)$")


class ProfessorCreateRequest(DocumentoInternacional):
    nome: str = Field(min_length=1)
    cpf: Optional[str] = Field(default=None, max_length=14)  # ou documento internacional
    email: EmailStr
    senha: str = Field(min_length=8)
    escola_id: Optional[str] = None
    materias: List[str] = Field(default_factory=list)
    data_inicio: Optional[date] = None
    quantidade_aulas: int = 0
    horas_totais: int = 0
    valor_hora_aula: Optional[float] = None
    pix: Optional[str] = None
    conteudo_programatico: Optional[str] = None

    @model_validator(mode="after")
    def _identificacao(self):
        self.cpf = validar_identificacao(self.cpf, **_doc(self))
        return self


class FeedPostCreateRequest(BaseModel):
    titulo: str = Field(min_length=1)
    conteudo: str = Field(min_length=1)
    tags: List[str] = Field(default_factory=list)
    polo_id: Optional[str] = None


class FeedPostResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    autor_id: str
    titulo: str
    conteudo: str
    tags: List[str] = Field(default_factory=list)
    polo_id: Optional[str] = None
    criado_em: Optional[datetime] = None


class LembreteCreateRequest(BaseModel):
    titulo: str = Field(min_length=1)
    mensagem: str = Field(min_length=1)
    data_expiracao: Optional[date] = None
    usuario_id: Optional[str] = None


class LembreteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    usuario_id: Optional[str] = None
    titulo: str
    mensagem: str
    data_expiracao: Optional[date] = None
    lido: bool = False
    criado_em: Optional[datetime] = None


class CalendarioEadCreateRequest(BaseModel):
    materia_id: str
    data_liberacao: date
    semestre: int
    ano: int


class CalendarioEadResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    materia_id: str
    data_liberacao: date
    semestre: int
    ano: int
    criado_por: Optional[str] = None
    criado_em: Optional[datetime] = None


# =========================================================================
# 11. Treinamentos
# =========================================================================

class TreinamentoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    titulo: str
    descricao: Optional[str] = None
    url_conteudo: Optional[str] = None
    carga_horaria: Optional[int] = None
    criado_em: Optional[datetime] = None


class TreinamentoInscricaoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    treinamento_id: str
    professor_id: str
    status: str = "inscrito"
    concluido_em: Optional[datetime] = None
    criado_em: Optional[datetime] = None


# =========================================================================
# 12. Perfil
# =========================================================================

class PerfilUsuarioResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    nome: str
    sobrenome: Optional[str] = ""
    email: Optional[str] = None
    telefone: Optional[str] = None
    celular: Optional[str] = None
    foto_url: Optional[str] = None
    perfil_nome: Optional[str] = None
    polo_id: Optional[str] = None
    escola_id: Optional[str] = None


class PerfilUpdateRequest(BaseModel):
    nome: Optional[str] = None
    sobrenome: Optional[str] = None
    telefone: Optional[str] = None
    celular: Optional[str] = None


class PerfilFotoResponse(BaseModel):
    foto_url: str


class PerfilSenhaUpdateRequest(BaseModel):
    senha_atual: str
    nova_senha: str = Field(min_length=8)