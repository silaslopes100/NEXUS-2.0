"""Schemas do módulo `ao_vivo`."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, model_validator

from app.modules.comunicacao.schemas import ArquivoIn, UploadIn, UploadOut  # noqa: F401 — reexportados

StatusAula = Literal["preparando", "ao_vivo", "encerrada"]
# 'turma': alunos da turma do vínculo. 'todos': aula aberta (só o Admin cria), qualquer usuário logado assiste.
PublicoAula = Literal["turma", "todos"]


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
    publico: PublicoAula = "turma"
    vinculo_id: Optional[uuid.UUID] = None
    # Aula aberta: a disciplina (matéria) que aparece no calendário e no AVA.
    disciplina_id: Optional[uuid.UUID] = None
    titulo: str = Field(min_length=1, max_length=200)

    @model_validator(mode="after")
    def _coerente(self) -> "AulaCreate":
        if self.publico == "turma" and not self.vinculo_id:
            raise ValueError("Escolha a turma e a disciplina.")
        if self.publico == "todos" and not self.disciplina_id:
            raise ValueError("Escolha a disciplina da aula aberta.")
        return self


class IncluirAvaIn(BaseModel):
    """Inclui a aula ao vivo finalizada como aula do AVA da disciplina (vídeo da live no YouTube)."""
    capitulo_id: uuid.UUID
    titulo: str = Field(min_length=1, max_length=200)
    # Link da gravação no YouTube; se vazio, usa o link público da live.
    youtube_url: Optional[str] = Field(default=None, max_length=500)
    publicado: bool = True


class IncluirAvaOut(BaseModel):
    ava_aula_id: str
    disciplina_id: str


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
    publico: PublicoAula = "turma"
    vinculo_id: Optional[str] = None
    turma_id: Optional[str] = None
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
    ava_aula_id: Optional[str] = None


class AulaListOut(BaseModel):
    items: List[AulaOut]


class TokenRelayOut(BaseModel):
    token: str
    relay_url: Optional[str] = None
    expira_em_s: int


class SlideCreate(BaseModel):
    # Vazio: slides de aula aberta (ficam com quem enviou; só o Admin).
    turma_id: Optional[uuid.UUID] = None
    arquivo: ArquivoIn
    paginas: Optional[int] = Field(default=None, ge=1, le=2000)


class SlideOut(BaseModel):
    id: str
    turma_id: Optional[str] = None
    nome: str
    arquivo_url: str
    tamanho: int
    paginas: Optional[int] = None
    criado_em: Optional[datetime] = None


class SlideListOut(BaseModel):
    items: List[SlideOut]
