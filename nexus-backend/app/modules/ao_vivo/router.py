"""Endpoints do módulo `ao_vivo` (/ao-vivo).

Professor (e admin): turmas em que pode transmitir, sessões de aula ao vivo, token curto para o
nexus-relay e PDFs de slides. Aluno: aulas no ar das suas turmas.

As rotas fixas (``/minhas-turmas``, ``/slides``, ``/aluno``) vêm antes de ``/{aula_id}``.
"""
from __future__ import annotations

import uuid
from typing import Optional

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status
from fastapi.responses import FileResponse

from app.modules.ao_vivo.repository import AoVivoRepositoryInterface, get_ao_vivo_repository
from app.modules.ao_vivo.schemas import (
    AulaCreate,
    AulaListOut,
    AulaOut,
    AulaUpdate,
    IncluirAvaIn,
    IncluirAvaOut,
    SlideCreate,
    SlideListOut,
    SlideOut,
    TokenRelayOut,
    UploadIn,
    UploadOut,
    VinculoOut,
)
from app.modules.ao_vivo.service import SLIDES_UPLOAD, AoVivoService
from app.modules.auth.dependencies import get_current_user, require_role
from app.modules.auth.schemas import UserResponse
from app.modules.ava.acesso import require_editor_ava

router = APIRouter(prefix="/ao-vivo", tags=["Aulas ao vivo"])

_docente = [Depends(require_role(["admin", "professor"]))]
_aluno = [Depends(require_role(["aluno"]))]


def get_service(repo: AoVivoRepositoryInterface = Depends(get_ao_vivo_repository)) -> AoVivoService:
    return AoVivoService(repo)


# ---------------------------------------------------------------------------
# Professor: turmas e slides
# ---------------------------------------------------------------------------

@router.get("/minhas-turmas", response_model=list[VinculoOut], dependencies=_docente)
async def minhas_turmas(busca: Optional[str] = Query(default=None, max_length=100),
                        user: UserResponse = Depends(get_current_user), service: AoVivoService = Depends(get_service)):
    """Turmas e disciplinas em que o professor pode transmitir (admin: todas, filtradas pela busca)."""
    return service.minhas_turmas(user, busca)


@router.post("/slides/upload", response_model=UploadOut, dependencies=_docente)
async def preparar_upload_slides(payload: UploadIn):
    """Valida o PDF pretendido e devolve o token para envio direto ao armazenamento."""
    return SLIDES_UPLOAD.emitir_upload(payload.nome, payload.mime, payload.tamanho)


@router.post("/slides/local", dependencies=_docente)
async def upload_local(pathname: str, arquivo: UploadFile = File(...)):
    """Somente desenvolvimento (sem CHAT_BLOB_READ_WRITE_TOKEN)."""
    return await SLIDES_UPLOAD.salvar_local(pathname, arquivo)


@router.get("/slides/local/{arquivo}")
async def ler_local(arquivo: str):
    """Somente desenvolvimento: serve o PDF salvo em disco (nome aleatório de 128 bits)."""
    return FileResponse(SLIDES_UPLOAD.caminho_local(arquivo), headers={"Cache-Control": "private, max-age=3600"})


@router.get("/slides", response_model=SlideListOut, dependencies=_docente)
async def listar_slides(turma_id: Optional[uuid.UUID] = None, user: UserResponse = Depends(get_current_user),
                        service: AoVivoService = Depends(get_service)):
    return {"items": service.listar_slides(user, str(turma_id) if turma_id else None)}


@router.post("/slides", response_model=SlideOut, status_code=status.HTTP_201_CREATED, dependencies=_docente)
async def registrar_slides(dados: SlideCreate, user: UserResponse = Depends(get_current_user),
                           service: AoVivoService = Depends(get_service)):
    return service.criar_slide(user, dados)


@router.delete("/slides/{slide_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=_docente)
async def excluir_slides(slide_id: uuid.UUID, user: UserResponse = Depends(get_current_user),
                         service: AoVivoService = Depends(get_service)):
    await service.excluir_slide(user, str(slide_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# Aluno
# ---------------------------------------------------------------------------

@router.get("/aluno/ativas", response_model=AulaListOut, dependencies=_aluno)
async def aulas_no_ar_aluno(user: UserResponse = Depends(get_current_user),
                            service: AoVivoService = Depends(get_service)):
    """Aulas no ar nas turmas do aluno + aulas abertas a todos."""
    return {"items": service.aulas_no_ar(user)}


@router.get("/no-ar", response_model=AulaListOut)
async def aulas_no_ar(user: UserResponse = Depends(get_current_user), service: AoVivoService = Depends(get_service)):
    """Qualquer usuário logado: aulas abertas no ar (e, para aluno, as das suas turmas)."""
    return {"items": service.aulas_no_ar(user)}


# ---------------------------------------------------------------------------
# Professor: sessões
# ---------------------------------------------------------------------------

@router.get("", response_model=AulaListOut, dependencies=_docente)
async def listar(user: UserResponse = Depends(get_current_user), service: AoVivoService = Depends(get_service)):
    return {"items": service.listar(user)}


@router.post("", response_model=AulaOut, status_code=status.HTTP_201_CREATED, dependencies=_docente)
async def criar(dados: AulaCreate, user: UserResponse = Depends(get_current_user),
                service: AoVivoService = Depends(get_service)):
    return service.criar(user, dados)


@router.get("/{aula_id}", response_model=AulaOut, dependencies=_docente)
async def detalhe(aula_id: uuid.UUID, user: UserResponse = Depends(get_current_user),
                  service: AoVivoService = Depends(get_service)):
    return service.detalhe(user, str(aula_id))


@router.patch("/{aula_id}", response_model=AulaOut, dependencies=_docente)
async def atualizar(aula_id: uuid.UUID, dados: AulaUpdate, user: UserResponse = Depends(get_current_user),
                    service: AoVivoService = Depends(get_service)):
    return service.atualizar(user, str(aula_id), dados)


@router.post("/{aula_id}/iniciar", response_model=AulaOut, dependencies=_docente)
async def iniciar(aula_id: uuid.UUID, user: UserResponse = Depends(get_current_user),
                  service: AoVivoService = Depends(get_service)):
    return service.mudar_status(user, str(aula_id), "iniciar")


@router.post("/{aula_id}/encerrar", response_model=AulaOut, dependencies=_docente)
async def encerrar(aula_id: uuid.UUID, user: UserResponse = Depends(get_current_user),
                   service: AoVivoService = Depends(get_service)):
    return service.mudar_status(user, str(aula_id), "encerrar")


@router.post("/{aula_id}/incluir-ava", response_model=IncluirAvaOut, status_code=status.HTTP_201_CREATED)
async def incluir_ava(aula_id: uuid.UUID, dados: IncluirAvaIn, user: UserResponse = Depends(require_editor_ava),
                      service: AoVivoService = Depends(get_service)):
    """Aula finalizada -> aula do AVA da disciplina (Admin e professor EAD)."""
    return service.incluir_ava(user, str(aula_id), dados)


@router.post("/{aula_id}/token-relay", response_model=TokenRelayOut, dependencies=_docente)
async def token_relay(aula_id: uuid.UUID, user: UserResponse = Depends(get_current_user),
                      service: AoVivoService = Depends(get_service)):
    """Token curto (2 min) para o estúdio abrir a transmissão no nexus-relay."""
    return service.token_relay(user, str(aula_id))
