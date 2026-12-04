"""Schemas do módulo `ao_vivo`."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from app.modules.comunicacao.schemas import ArquivoIn, UploadIn, UploadOut  # noqa: F401 — reexportados

StatusAula = Literal["preparando", "ao_vivo", "encerrada"]
Visibilidade = Literal["unlisted", "public", "private"]


class VinculoOut(BaseModel):
    """Turma + disciplina em que o professor pode transmitir."""
    vinculo_id: str
    turma_id: str
    turma_nome: str
    disciplina_id: str
    disciplina_nome: str
    curso_nome: Optional[str] = None
    professor_nome: Optional[str] = None


class AulaCreate(BaseModel):
    vinculo_id: uuid.UUID
    titulo: str = Field(min_length=1, max_length=200)
    descricao: Optional[str] = Field(default=None, max_length=5000)
    agendada_para: Optional[datetime] = None
    visibilidade: Visibilidade = "unlisted"
    capa: Optional[ArquivoIn] = None
    # Cria a transmissão no canal do YouTube da escola (precisa do canal conectado).
    publicar_youtube: bool = False


class AulaUpdate(BaseModel):
    titulo: Optional[str] = Field(default=None, min_length=1, max_length=200)
    # "" limpa o link. Não vale para aulas agendadas pelo NEXUS (o link é o da transmissão criada).
    youtube_url: Optional[str] = Field(default=None, max_length=500)
    # "" limpa a descrição.
    descricao: Optional[str] = Field(default=None, max_length=5000)
    agendada_para: Optional[datetime] = None
    limpar_agendamento: bool = False
    visibilidade: Optional[Visibilidade] = None
    capa: Optional[ArquivoIn] = None
    remover_capa: bool = False


class EmbedOut(BaseModel):
    url: str
    provedor: str
    embed_id: Optional[str] = None
    embed_url: Optional[str] = None
    thumbnail_url: Optional[str] = None


class AulaOut(BaseModel):
    id: str
    vinculo_id: str
    turma_id: str
    turma_nome: Optional[str] = None
    disciplina_id: str
    disciplina_nome: Optional[str] = None
    professor_nome: Optional[str] = None
    titulo: str
    status: StatusAula
    youtube_url: Optional[str] = None
    embed: Optional[EmbedOut] = None
    iniciada_em: Optional[datetime] = None
    encerrada_em: Optional[datetime] = None
    criado_em: Optional[datetime] = None
    descricao: Optional[str] = None
    agendada_para: Optional[datetime] = None
    visibilidade: Visibilidade = "unlisted"
    capa_url: Optional[str] = None
    youtube_broadcast_id: Optional[str] = None
    # Aviso do YouTube que não impediu o agendamento (ex.: capa recusada) ou falha ao agendar na criação.
    youtube_aviso: Optional[str] = None


class AulaListOut(BaseModel):
    items: List[AulaOut]


class TokenRelayOut(BaseModel):
    token: str
    relay_url: Optional[str] = None
    expira_em_s: int


class SlideCreate(BaseModel):
    turma_id: uuid.UUID
    arquivo: ArquivoIn
    paginas: Optional[int] = Field(default=None, ge=1, le=2000)


class SlideOut(BaseModel):
    id: str
    turma_id: str
    nome: str
    arquivo_url: str
    tamanho: int
    paginas: Optional[int] = None
    criado_em: Optional[datetime] = None


class SlideListOut(BaseModel):
    items: List[SlideOut]


class CanalYoutubeOut(BaseModel):
    # O servidor tem as credenciais do Google configuradas.
    configurado: bool
    conectado: bool
    canal_id: Optional[str] = None
    canal_titulo: Optional[str] = None
    canal_imagem: Optional[str] = None
    conectado_em: Optional[datetime] = None
    erro: Optional[str] = None


class ConectarYoutubeIn(BaseModel):
    # Origem do frontend para onde o Google devolve o admin (validada contra CORS_ORIGINS).
    volta: str = Field(max_length=300)


class ConectarYoutubeOut(BaseModel):
    url: str


class ChaveYoutubeOut(BaseModel):
    rtmp_url: str
    stream_key: str
