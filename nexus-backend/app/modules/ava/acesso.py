"""Controle de acesso do AVA: consumo exclusivo do aluno EAD; leitura/edição por admin e professores.

Aluno de Polo/Escola (``alunos.modalidade='polo'``) e usuários de Polo/Escola que também são
alunos (``tambem_aluno``) não acessam o AVA.
"""
from __future__ import annotations

from typing import Any, Dict

from fastapi import Depends, HTTPException, status

from app.core.database import get_db_cursor
from app.modules.ava.repository import uuid_valido
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.roles import perfil_do_usuario
from app.modules.auth.schemas import UserResponse

MENSAGEM_SEM_ACESSO = "A Sala de Aula Virtual é exclusiva para alunos EAD."


def aluno_ead_do_usuario(usuario_id: str) -> Dict[str, Any] | None:
    with get_db_cursor() as cur:
        cur.execute(
            "SELECT id, modalidade, status FROM alunos WHERE usuario_id = %s AND modalidade = 'ead' LIMIT 1",
            (usuario_id,),
        )
        row = cur.fetchone()
    return {"id": str(row["id"]), "modalidade": row["modalidade"], "status": row["status"]} if row else None


async def require_aluno_ead(user: UserResponse = Depends(get_current_user)) -> Dict[str, Any]:
    """Devolve ``{"user", "aluno"}``; 403 para quem não é aluno EAD ativo."""
    if perfil_do_usuario(user) != "aluno":
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail=MENSAGEM_SEM_ACESSO)
    aluno = aluno_ead_do_usuario(str(user.id))
    if not aluno:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail=MENSAGEM_SEM_ACESSO)
    if aluno["status"] == "desistente":
        raise HTTPException(status.HTTP_403_FORBIDDEN,
                            detail="Sua matrícula precisa ser regularizada para acessar a Sala de Aula Virtual.")
    return {"user": user, "aluno": aluno}


def professor_do_usuario(usuario_id: str) -> Dict[str, Any] | None:
    """Linha ativa de ``professores`` do usuário (``id``, ``tipo``), ou ``None``."""
    with get_db_cursor() as cur:
        cur.execute(
            "SELECT id, COALESCE(tipo, 'polo') AS tipo FROM professores "
            "WHERE usuario_id = %s AND status = 'ativo' LIMIT 1",
            (usuario_id,),
        )
        row = cur.fetchone()
    return {"id": str(row["id"]), "tipo": row["tipo"]} if row else None


def eh_professor_ead(user: UserResponse) -> bool:
    if perfil_do_usuario(user) != "professor":
        return False
    professor = professor_do_usuario(str(user.id))
    return bool(professor and professor["tipo"] == "ead")


async def require_ava_leitura(user: UserResponse = Depends(get_current_user)) -> Dict[str, Any]:
    """Aluno EAD, ou leitura em pré-visualização (``previa=True``: sem travas e sem gravar progresso).

    - admin e professor EAD: qualquer disciplina, incluindo rascunhos (``rascunhos=True``);
    - professor Polo (Material de Apoio): só conteúdo publicado das disciplinas a que está vinculado
      (``restrito_a_vinculo=True``, conferido pelo serviço ao resolver a disciplina).
    """
    perfil = perfil_do_usuario(user)
    if perfil == "admin":
        return {"user": user, "aluno": None, "previa": True, "rascunhos": True}
    if perfil == "professor":
        professor = professor_do_usuario(str(user.id))
        if not professor:
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Cadastro de professor inativo.")
        ead = professor["tipo"] == "ead"
        return {"user": user, "aluno": None, "previa": True, "rascunhos": ead, "restrito_a_vinculo": not ead}
    return await require_aluno_ead(user)


async def require_editor_ava(user: UserResponse = Depends(get_current_user)) -> UserResponse:
    """Edição do conteúdo do AVA: admin ou professor do tipo EAD."""
    perfil = perfil_do_usuario(user)
    if perfil == "admin" or eh_professor_ead(user):
        return user
    raise HTTPException(status.HTTP_403_FORBIDDEN,
                        detail="Somente administradores e professores EAD podem editar o AVA.")


# ---------------------------------------------------------------------------
# Professor EAD: edita só conteúdo de disciplina (treinamentos continuam exclusivos do admin).
# ---------------------------------------------------------------------------

_SQL_DONO = {
    "capitulo": "SELECT cap.disciplina_id FROM ava_capitulos cap WHERE cap.id = %s",
    "aula": "SELECT cap.disciplina_id FROM ava_aulas a JOIN ava_capitulos cap ON cap.id = a.capitulo_id "
            "WHERE a.id = %s",
    "item": "SELECT cap.disciplina_id FROM ava_aula_itens i JOIN ava_aulas a ON a.id = i.aula_id "
            "JOIN ava_capitulos cap ON cap.id = a.capitulo_id WHERE i.id = %s",
}


def _exigir_conteudo_de_disciplina(user: UserResponse, tipo: str, ident: str) -> None:
    if perfil_do_usuario(user) == "admin":
        return
    if not uuid_valido(ident):
        return  # o serviço responde 404
    with get_db_cursor() as cur:
        cur.execute(_SQL_DONO[tipo], (ident,))
        row = cur.fetchone()
    if row and not row["disciplina_id"]:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Treinamentos só podem ser editados pelo administrador.")


async def editor_capitulo(capitulo_id: str, user: UserResponse = Depends(require_editor_ava)) -> UserResponse:
    _exigir_conteudo_de_disciplina(user, "capitulo", capitulo_id)
    return user


async def editor_aula(aula_id: str, user: UserResponse = Depends(require_editor_ava)) -> UserResponse:
    _exigir_conteudo_de_disciplina(user, "aula", aula_id)
    return user


async def editor_item(item_id: str, user: UserResponse = Depends(require_editor_ava)) -> UserResponse:
    _exigir_conteudo_de_disciplina(user, "item", item_id)
    return user
