"""Schemas do módulo `ao_vivo`."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field

from app.modules.comunicacao.schemas import ArquivoIn, UploadIn, UploadOut  # noqa: F401 — reexportados

StatusAula = Literal["preparando", "ao_vivo", "encerrada"]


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


class AulaUpdate(BaseModel):
    titulo: Optional[str] = Field(default=None, min_length=1, max_length=200)
    # "" limpa o link.
    youtube_url: Optional[str] = Field(default=None, max_length=500)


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
