"""Schemas do módulo `ao_vivo`."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, model_validator

from app.modules.comunicacao.schemas import ArquivoIn, UploadIn, UploadOut  # noqa: F401 — reexportados

StatusAula = Literal["preparando", "ao_vivo", "encerrada"]
Visibilidade = Literal["unlisted", "public", "private"]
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
    descricao: Optional[str] = Field(default=None, max_length=5000)
    agendada_para: Optional[datetime] = None
    visibilidade: Visibilidade = "unlisted"
    capa: Optional[ArquivoIn] = None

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
    descricao: Optional[str] = None
    agendada_para: Optional[datetime] = None
    visibilidade: Visibilidade = "unlisted"
    capa_url: Optional[str] = None
    youtube_broadcast_id: Optional[str] = None
    # Aviso do YouTube que não impediu o agendamento (ex.: capa recusada pelo canal não verificado).
    youtube_aviso: Optional[str] = None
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


class CanalYoutubeOut(BaseModel):
    # O servidor tem as credenciais do Google configuradas.
    configurado: bool
    conectado: bool
    # URI que precisa estar cadastrada no cliente OAuth do Google (ajuda na configuração).
    redirect_uri: Optional[str] = None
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


class MensagemYoutubeOut(BaseModel):
    ordem: int
    yt_id: str
    autor_nome: str
    autor_imagem: Optional[str] = None
    autor_e_dono: bool = False
    texto: str
    publicado_em: datetime


class ChatYoutubeOut(BaseModel):
    items: List[MensagemYoutubeOut]
    # Cursor para a próxima chamada (``depois``).
    ultimo: int
    # Problema ao falar com o YouTube que não impede de mostrar o que já foi recebido.
    aviso: Optional[str] = None


class EnviarChatYoutubeIn(BaseModel):
    texto: str = Field(min_length=1, max_length=200)
