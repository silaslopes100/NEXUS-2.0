"""Regras do cupom de desconto: validade, limites e cálculo do desconto."""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any, Dict, Optional, Tuple

from fastapi import HTTPException, status

from app.modules.cupons.repository import get_cupons_repository
from app.modules.cupons.schemas import CupomIn, CupomOut
from app.modules.financeiro.pedidos import arredondar


def cupom_out(row: Dict[str, Any]) -> CupomOut:
    valor_fixo = row.get("valor_desconto") is not None
    return CupomOut(
        id=str(row["id"]), codigo=row["codigo"], tipo="valor" if valor_fixo else "percentual",
        valor=float(row["valor_desconto"] if valor_fixo else row.get("percentual_desconto") or 0),
        valido_de=row.get("valido_de"), valido_ate=row.get("valido_ate"), limite_usos=row.get("limite_usos"),
        uma_vez_por_aluno=bool(row.get("uma_vez_por_aluno")), ativo=row.get("ativo") is not False,
        usos=int(row.get("usos") or 0),
    )


def dados_do_cupom(c: CupomIn) -> Dict[str, Any]:
    return {
        "codigo": c.codigo,
        "percentual_desconto": c.valor if c.tipo == "percentual" else None,
        "valor_desconto": c.valor if c.tipo == "valor" else None,
        "valido_de": c.valido_de, "valido_ate": c.valido_ate, "limite_usos": c.limite_usos,
        "uma_vez_por_aluno": c.uma_vez_por_aluno, "ativo": c.ativo,
    }


def _recusar(motivo: str) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail=motivo)


def calcular_desconto(cupom: Optional[Dict[str, Any]], bruto: Decimal, hoje: date, usos_do_aluno: int) -> Decimal:
    """Desconto em R$ que o cupom dá sobre `bruto`, ou 422 com o motivo da recusa."""
    if not cupom or cupom.get("ativo") is False:
        raise _recusar("Cupom inválido.")
    if cupom.get("valido_de") and hoje < cupom["valido_de"]:
        raise _recusar("Este cupom ainda não está valendo.")
    if cupom.get("valido_ate") and hoje > cupom["valido_ate"]:
        raise _recusar("Este cupom expirou.")
    if cupom.get("limite_usos") is not None and int(cupom.get("usos") or 0) >= cupom["limite_usos"]:
        raise _recusar("Este cupom já atingiu o limite de usos.")
    if cupom.get("uma_vez_por_aluno") and usos_do_aluno > 0:
        raise _recusar("Você já usou este cupom.")
    if cupom.get("valor_desconto") is not None:
        desconto = arredondar(cupom["valor_desconto"])
    else:
        desconto = arredondar(bruto * arredondar(cupom.get("percentual_desconto") or 0) / 100)
    if desconto >= bruto:
        # O gateway não emite cobrança de R$ 0: compra gratuita é bolsa, liberada pela secretaria.
        raise _recusar("Este cupom cobre o valor inteiro da compra. Fale com a secretaria para a liberação.")
    return desconto


def aplicar_cupom(codigo: str, aluno_id: str, bruto: Decimal, hoje: date) -> Tuple[str, Decimal]:
    """Valida o cupom para este aluno e devolve (cupom_id, desconto)."""
    from app.modules.instalacao.service import obter_config

    if not obter_config().modulo_ativo("cupons"):
        raise _recusar("Cupons de desconto não estão disponíveis.")
    repo = get_cupons_repository()
    cupom = repo.por_codigo(codigo.strip())
    usos = repo.usos_do_aluno(str(cupom["id"]), aluno_id) if cupom else 0
    # shortcut: limite checado antes de gravar o pedido; compras simultâneas podem passar 1 ou 2 do limite.
    return str(cupom["id"]), calcular_desconto(cupom, bruto, hoje, usos)
