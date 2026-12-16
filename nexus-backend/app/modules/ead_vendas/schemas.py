"""Contratos da vitrine pública EAD e da loja de disciplinas do aluno."""
from __future__ import annotations

from datetime import date, datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

from app.core.documentos import DocumentoInternacional, documento_valido, normalizar_documento

# Estado da disciplina na loja do aluno.
# "bolsa" = bolsista com a disciplina liberada sem custo; "encerrada" = bolsista com o prazo vencido.
EstadoDisciplina = Literal["disponivel", "aguardando", "em_breve", "pendente", "comprada", "concluida", "recompra",
                           "bolsa", "encerrada"]
# Estado do curso livre (preço único) na loja: "comprado" libera todas as disciplinas.
EstadoCurso = Literal["disponivel", "em_breve", "pendente", "comprado"]
ModoVendaCurso = Literal["curso", "disciplina"]


def _um_dos_dois(dados: BaseModel, a: str, b: str) -> BaseModel:
    if bool(getattr(dados, a)) == bool(getattr(dados, b)):
        raise ValueError(f"Informe {a} ou {b} (só um dos dois).")
    return dados


# ---------------------------------------------------------------------------
# Vitrine (pública)
# ---------------------------------------------------------------------------

class TurmaVitrineOut(BaseModel):
    id: str
    nome: str
    codigo: Optional[str] = None
    turno: Optional[str] = None
    curso_id: str
    curso_nome: str
    curso_descricao: Optional[str] = None
    capa_url: Optional[str] = None  # capa do curso
    nivel_academico: Optional[str] = None
    carga_horaria_total: Optional[int] = None
    semestres: Optional[int] = None
    data_inicio: Optional[date] = None
    data_fim: Optional[date] = None
    vagas: Optional[int] = None
    vagas_restantes: Optional[int] = None  # None = sem limite
    total_disciplinas: int = 0
    valor_minimo: Optional[float] = None


class DisciplinaVitrineOut(BaseModel):
    id: str
    nome: str
    semestre: Optional[int] = None
    carga_horaria: int = 0
    valor_ead: float
    livro_disponivel: bool = False
    valor_livro_ead: float
    prazo_dias: Optional[int] = None
    libera_em_prevista: Optional[date] = None  # None = após concluir/vencer a anterior


class TurmaVitrineDetalheOut(TurmaVitrineOut):
    liberacao: str = "sequencial"  # sequencial | todas_no_inicio
    disciplinas: List[DisciplinaVitrineOut] = Field(default_factory=list)


class CursoLivreVitrineOut(BaseModel):
    """Curso livre à venda sem turma.

    curso: o preço único (valor_ead) libera todas as disciplinas;
    disciplina: cada uma é comprada à parte (a partir de valor_minimo) e abre ao concluir a anterior.
    """
    id: str
    nome: str
    descricao: Optional[str] = None
    carga_horaria_total: Optional[int] = None
    total_disciplinas: int = 0
    modo_venda: ModoVendaCurso = "curso"
    valor_ead: Optional[float] = None
    valor_minimo: Optional[float] = None
    capa_url: Optional[str] = None


class DisciplinaCursoLivreOut(BaseModel):
    id: str
    nome: str
    carga_horaria: int = 0
    total_aulas: int = 0
    valor_ead: Optional[float] = None  # só no modo disciplina


class CursoLivreDetalheOut(CursoLivreVitrineOut):
    disciplinas: List[DisciplinaCursoLivreOut] = Field(default_factory=list)


class InscricaoIn(DocumentoInternacional):
    # Inscrição numa Turma EAD ou num curso livre (exatamente um dos dois).
    turma_id: Optional[str] = None
    curso_id: Optional[str] = None
    nome: str = Field(min_length=2, max_length=120)
    sobrenome: str = Field(min_length=1, max_length=160)
    email: EmailStr
    cpf: Optional[str] = Field(default=None, max_length=18)  # ou documento internacional
    celular: str = Field(min_length=10, max_length=20)
    data_nascimento: date
    senha: str = Field(min_length=8, max_length=128)
    aceite_termos: bool
    site: Optional[str] = Field(default=None, max_length=200)  # honeypot: humanos deixam vazio

    @model_validator(mode="after")
    def _turma_ou_curso(self):
        return _um_dos_dois(self, "turma_id", "curso_id")


# ---------------------------------------------------------------------------
# Loja (aluno EAD)
# ---------------------------------------------------------------------------

class EnderecoIn(BaseModel):
    cep: str = Field(min_length=8, max_length=10)
    logradouro: str = Field(min_length=2, max_length=255)
    numero: str = Field(min_length=1, max_length=32)
    complemento: Optional[str] = Field(default=None, max_length=255)
    bairro: Optional[str] = Field(default=None, max_length=255)
    cidade: str = Field(min_length=2, max_length=255)
    uf: str = Field(min_length=2, max_length=2)


class EnderecoOut(BaseModel):
    cep: Optional[str] = None
    logradouro: Optional[str] = None
    numero: Optional[str] = None
    complemento: Optional[str] = None
    bairro: Optional[str] = None
    cidade: Optional[str] = None
    uf: Optional[str] = None
    pais: str = "BR"


class DisciplinaLojaOut(BaseModel):
    id: str
    nome: str
    semestre: Optional[int] = None
    carga_horaria: int = 0
    capa_url: Optional[str] = None
    descricao: Optional[str] = None
    total_aulas: int = 0
    valor_ead: float
    livro_disponivel: bool = False
    valor_livro_ead: float
    estado: EstadoDisciplina
    libera_em: Optional[date] = None
    data_limite: Optional[date] = None
    prazo_dias: Optional[int] = None
    pedido_id: Optional[str] = None
    com_livro: bool = False


class TurmaLojaOut(BaseModel):
    id: str
    bolsista: bool = False
    nome: str
    codigo: Optional[str] = None
    curso_id: str
    curso_nome: str
    data_inicio: Optional[date] = None
    data_fim: Optional[date] = None
    disciplinas: List[DisciplinaLojaOut] = Field(default_factory=list)


class CursoLivreLojaOut(CursoLivreVitrineOut):
    estado: EstadoCurso
    pedido_id: Optional[str] = None  # pagamento em aberto
    disciplinas: List[DisciplinaLojaOut] = Field(default_factory=list)  # só no modo disciplina


class LojaOut(BaseModel):
    nome: str
    turmas: List[TurmaLojaOut] = Field(default_factory=list)
    outras_turmas: List[TurmaVitrineOut] = Field(default_factory=list)
    cursos_livres: List[CursoLivreLojaOut] = Field(default_factory=list)  # os do aluno
    outros_cursos_livres: List[CursoLivreVitrineOut] = Field(default_factory=list)  # à venda
    endereco: EnderecoOut = Field(default_factory=EnderecoOut)
    tem_cpf: bool = True  # False: o checkout pede um responsável pelo pagamento


class CheckoutIn(BaseModel):
    # Compra de uma disciplina (da turma) ou de um curso livre inteiro (exatamente um dos dois).
    disciplina_id: Optional[str] = None
    curso_id: Optional[str] = None
    turma_id: Optional[str] = None
    com_livro: bool = False
    meio: Literal["PIX", "BOLETO"] = "PIX"
    endereco: Optional[EnderecoIn] = None
    # Aluno sem CPF (estrangeiro): quem paga informa CPF/CNPJ. Usado só na cobrança, não é salvo.
    responsavel_pagamento: Optional["ResponsavelPagamentoIn"] = None
    cupom: Optional[str] = Field(default=None, max_length=40)

    @model_validator(mode="after")
    def _disciplina_ou_curso(self):
        return _um_dos_dois(self, "disciplina_id", "curso_id")


class ResponsavelPagamentoIn(BaseModel):
    nome: str = Field(min_length=2, max_length=255)
    documento: str = Field(description="CPF ou CNPJ (com ou sem máscara)")
    email: EmailStr
    endereco: EnderecoIn  # brasileiro: o boleto exige

    @field_validator("documento")
    @classmethod
    def _documento(cls, v: str) -> str:
        if not documento_valido(v):
            raise ValueError("CPF/CNPJ do responsável inválido")
        return normalizar_documento(v)


CheckoutIn.model_rebuild()


class CupomLojaIn(BaseModel):
    codigo: str = Field(min_length=1, max_length=40)
    disciplina_id: Optional[str] = None
    curso_id: Optional[str] = None
    turma_id: Optional[str] = None
    com_livro: bool = False

    @model_validator(mode="after")
    def _disciplina_ou_curso(self):
        return _um_dos_dois(self, "disciplina_id", "curso_id")


class CupomLojaOut(BaseModel):
    codigo: str
    valor_bruto: float
    desconto: float
    valor_total: float


class PedidoAlunoOut(BaseModel):
    id: str
    numero: str
    tipo: str
    status: str
    valor_total: float
    criado_em: Optional[datetime] = None
    pago_em: Optional[datetime] = None
    enviado_em: Optional[datetime] = None
    entregue_em: Optional[datetime] = None
    disciplina_id: Optional[str] = None
    disciplina_nome: Optional[str] = None
    com_livro: bool = False
    pagamento_id: Optional[str] = None
    pagamento_status: Optional[str] = None
    billing_type: Optional[str] = None
    vencimento_em: Optional[date] = None
    pix_copia_cola: Optional[str] = None
    pix_qrcode_base64: Optional[str] = None
    boleto_url: Optional[str] = None
    invoice_url: Optional[str] = None
    linha_digitavel: Optional[str] = None
    transportadora: Optional[str] = None
    codigo_rastreio: Optional[str] = None
