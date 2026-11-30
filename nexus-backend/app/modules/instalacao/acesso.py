"""Regras de acesso que dependem do que a instalação contratou (perfis e edição)."""
from __future__ import annotations

from typing import Optional

from fastapi import HTTPException, status

from app.modules.auth.roles import perfil_canonico
from app.modules.instalacao.service import obter_config

_NOMES = {
    "polo": "Polo",
    "escola": "Escola",
    "professor": "Professor",
    "financeiro": "Financeiro",
    "logistica": "Logística",
}


def perfil_disponivel(perfil_nome: Optional[str]) -> bool:
    """Admin, aluno e perfis fora do catálogo estão sempre disponíveis."""
    return obter_config().perfil_ativo(perfil_canonico(perfil_nome))


def exigir_perfil_disponivel(perfil_nome: Optional[str], *, status_code: int = status.HTTP_403_FORBIDDEN) -> None:
    if not perfil_disponivel(perfil_nome):
        canonico = perfil_canonico(perfil_nome)
        raise HTTPException(
            status_code=status_code,
            detail=f"O perfil {_NOMES.get(canonico, canonico)} não está disponível nesta plataforma.",
        )


def exigir_modalidade_disponivel(modalidade: Optional[str]) -> None:
    """Na edição "Só EAD" não existem alunos presenciais (polo/escola)."""
    cfg = obter_config()
    if modalidade and modalidade != "ead" and not cfg.modulo_ativo("presencial"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Esta plataforma atende apenas alunos EAD.",
        )
