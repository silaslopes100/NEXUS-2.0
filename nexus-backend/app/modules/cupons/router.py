"""Cadastro dos cupons (admin e financeiro). O aluno aplica o cupom na loja EAD (/ead/loja/cupom)."""
from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status

from app.modules.auth.dependencies import require_area
from app.modules.cupons.repository import get_cupons_repository
from app.modules.cupons.schemas import CupomIn, CupomOut
from app.modules.cupons.service import cupom_out, dados_do_cupom

router = APIRouter(prefix="/cupons", tags=["Cupons de Desconto"], dependencies=[Depends(require_area("financeiro"))])


def _codigo_livre(codigo: str, cupom_id: str | None = None) -> None:
    existente = get_cupons_repository().por_codigo(codigo)
    if existente and str(existente["id"]) != cupom_id:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=f"Já existe um cupom com o código {codigo}.")


@router.get("", response_model=List[CupomOut])
async def listar():
    return [cupom_out(r) for r in get_cupons_repository().listar()]


@router.post("", response_model=CupomOut, status_code=status.HTTP_201_CREATED)
async def criar(dados: CupomIn):
    _codigo_livre(dados.codigo)
    repo = get_cupons_repository()
    return cupom_out(repo.obter(repo.salvar(dados_do_cupom(dados))))


@router.put("/{cupom_id}", response_model=CupomOut)
async def atualizar(cupom_id: str, dados: CupomIn):
    repo = get_cupons_repository()
    if not repo.obter(cupom_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Cupom não encontrado.")
    _codigo_livre(dados.codigo, cupom_id)
    return cupom_out(repo.obter(repo.salvar(dados_do_cupom(dados), cupom_id)))
