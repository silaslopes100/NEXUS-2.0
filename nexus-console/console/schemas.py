"""Formatos de entrada da API do Console."""
from __future__ import annotations

import re
from typing import List, Literal, Optional
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator

from console.config import config

_HEX = r"^#[0-9A-Fa-f]{6}$"
_UUID = r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
SLUG = r"^[a-z0-9](?:[a-z0-9-]{1,58}[a-z0-9])$"


def validar_url(valor: str) -> str:
    valor = valor.strip().rstrip("/")
    partes = urlparse(valor)
    local = partes.hostname in ("localhost", "127.0.0.1")
    if partes.scheme not in ("https", "http") or not partes.hostname or partes.query or partes.fragment:
        raise ValueError("Informe uma URL completa, sem parâmetros (ex.: https://api.escola.com.br).")
    if partes.scheme == "http" and (config.producao or not local):
        raise ValueError("Use https (http só para localhost em desenvolvimento).")
    return valor


class Login(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    senha: str = Field(min_length=1, max_length=200)
    codigo: str = Field(min_length=6, max_length=8)


class ClienteNovo(BaseModel):
    nome: str = Field(min_length=2, max_length=160)
    slug: str = Field(pattern=SLUG)
    observacoes: Optional[str] = Field(None, max_length=2000)


class ClienteEdicao(BaseModel):
    nome: str = Field(min_length=2, max_length=160)
    status: Literal["ativo", "suspenso"]
    observacoes: Optional[str] = Field(None, max_length=2000)


class InstalacaoDados(BaseModel):
    instalacao_id: str = Field(pattern=SLUG)
    api_url: str
    front_url: Optional[str] = None
    # None = mantém o atual; "" = remove; URL = troca.
    deploy_hook: Optional[str] = None

    @field_validator("api_url")
    @classmethod
    def _api(cls, v: str) -> str:
        return validar_url(v)

    @field_validator("front_url")
    @classmethod
    def _front(cls, v: Optional[str]) -> Optional[str]:
        return validar_url(v) if v else None

    @field_validator("deploy_hook")
    @classmethod
    def _hook(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v == "":
            return v
        v = v.strip()
        if not re.fullmatch(r"https://api\.vercel\.com/v1/integrations/deploy/[A-Za-z0-9_/-]+", v):
            raise ValueError("Use a URL de um Deploy Hook da Vercel (https://api.vercel.com/v1/integrations/deploy/...).")
        return v


class TesteInstalacao(BaseModel):
    instalacao_id: str = Field(pattern=SLUG)
    api_url: str

    @field_validator("api_url")
    @classmethod
    def _api(cls, v: str) -> str:
        return validar_url(v)


# ---------------------------------------------------------------- configuração da marca/módulos
# Mesmos limites de nexus-backend/app/modules/instalacao/schemas.py (a instalação valida de novo).


class Marca(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nome: str = Field(min_length=1, max_length=60)
    nome_curto: str = Field(min_length=1, max_length=20)
    subtitulo: str = Field("", max_length=120)
    instituicao: str = Field("", max_length=120)
    prefixo_codigos: str = Field("NX", pattern=r"^[A-Z]{2,4}$")


class Tema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    cor_primaria: str = Field(pattern=_HEX)
    cor_destaque: str = Field(pattern=_HEX)
    padrao: Literal["escuro", "claro"] = "escuro"
    permitir_alternar: bool = True

    @field_validator("cor_primaria", "cor_destaque")
    @classmethod
    def _maiusculas(cls, v: str) -> str:
        return v.upper()


class Logos(BaseModel):
    """IDs dos arquivos enviados ao Console (o envio à instalação acontece na publicação)."""
    model_config = ConfigDict(extra="forbid")
    logo: Optional[str] = Field(None, pattern=_UUID)
    logo_negativo: Optional[str] = Field(None, pattern=_UUID)
    icone: Optional[str] = Field(None, pattern=_UUID)


class ConfigDados(BaseModel):
    model_config = ConfigDict(extra="forbid")
    edicao: Literal["completo", "ead"]
    marca: Marca
    tema: Tema
    logos: Logos = Field(default_factory=Logos)
    modulos_ativos: List[str]
    perfis_ativos: List[str]


# ---------------------------------------------------------------- provisionamento e atualizações

_DOMINIO = r"^(?=.{4,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$"


class Provisionar(BaseModel):
    model_config = ConfigDict(extra="forbid")
    admin_nome: str = Field(min_length=3, max_length=120)
    admin_email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=255)
    regiao: Optional[str] = Field(None, pattern=r"^[a-z0-9-]{3,40}$")
    dominio_api: Optional[str] = None
    dominio_front: Optional[str] = None
    # Validade da licença inicial (período de teste ou até o primeiro pagamento).
    dias_teste: int = Field(30, ge=1, le=365)

    @field_validator("admin_email")
    @classmethod
    def _email(cls, v: str) -> str:
        return v.strip().lower()

    @field_validator("dominio_api", "dominio_front")
    @classmethod
    def _dominio(cls, v: Optional[str]) -> Optional[str]:
        if not v or not v.strip():
            return None
        v = v.strip().lower()
        if not re.fullmatch(_DOMINIO, v):
            raise ValueError("Domínio inválido (ex.: app.escola.com.br, sem https://).")
        return v


class NovaAtualizacao(BaseModel):
    clientes: List[str] = Field(min_length=1, max_length=200)


class Desfazer(BaseModel):
    confirmacao: str


class ConfirmacaoExclusao(BaseModel):
    confirmacao: str


# ------------------------------------------------------------------ licença e cobrança


def _so_digitos(valor: Optional[str]) -> Optional[str]:
    return re.sub(r"\D", "", valor) if valor else valor


class Contrato(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plano: Literal["mensal", "trimestral", "semestral", "anual"]
    valor: float = Field(gt=0, le=1_000_000)
    meio: Literal["BOLETO", "PIX", "UNDEFINED"] = "UNDEFINED"
    carencia_dias: int = Field(7, ge=0, le=60)
    aviso_dias: int = Field(15, ge=0, le=60)
    antecedencia_cobranca_dias: int = Field(10, ge=1, le=60)
    pagador_nome: str = Field(min_length=3, max_length=160)
    pagador_documento: str
    pagador_email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=255)
    pagador_telefone: Optional[str] = None
    ativo: bool = True

    @field_validator("pagador_documento")
    @classmethod
    def _documento(cls, v: str) -> str:
        digitos = _so_digitos(v) or ""
        if len(digitos) not in (11, 14):
            raise ValueError("Informe o CPF (11 dígitos) ou o CNPJ (14 dígitos) de quem paga.")
        return digitos

    @field_validator("pagador_telefone")
    @classmethod
    def _telefone(cls, v: Optional[str]) -> Optional[str]:
        digitos = _so_digitos(v)
        if digitos and not 10 <= len(digitos) <= 13:
            raise ValueError("Telefone inválido.")
        return digitos or None

    @field_validator("pagador_email")
    @classmethod
    def _email_min(cls, v: str) -> str:
        return v.strip().lower()


class AjusteLicenca(BaseModel):
    model_config = ConfigDict(extra="forbid")
    valida_ate: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    motivo: Literal["manual", "cortesia"]
    observacao: str = Field(min_length=5, max_length=500)
    confirmacao: str


class PagamentoManual(BaseModel):
    model_config = ConfigDict(extra="forbid")
    data: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    observacao: str = Field(min_length=3, max_length=300)


class CargaPolo(BaseModel):
    model_config = ConfigDict(extra="ignore")
    ativo: bool = False
    polo_id: Optional[str] = Field(None, pattern=_UUID)


class CargaCursos(BaseModel):
    model_config = ConfigDict(extra="ignore")
    ativo: bool = False
    curso_ids: List[str] = Field(default_factory=list, max_length=500)

    @field_validator("curso_ids")
    @classmethod
    def _ids(cls, v: List[str]) -> List[str]:
        if any(not re.match(_UUID, i) for i in v):
            raise ValueError("Identificador de curso inválido.")
        return v


class CargaInicial(BaseModel):
    """Tabelas relacionadas não vêm da tela: o servidor sempre inclui todas (console.carga.normalizar)."""
    model_config = ConfigDict(extra="forbid")
    polo: CargaPolo = Field(default_factory=CargaPolo)
    cursos: CargaCursos = Field(default_factory=CargaCursos)
