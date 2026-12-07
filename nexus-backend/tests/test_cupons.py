"""Regras do cupom de desconto (compra do aluno EAD)."""
from datetime import date
from decimal import Decimal

import pytest
from fastapi import HTTPException

from app.modules.cupons.service import calcular_desconto

HOJE = date(2026, 12, 7)


def _cupom(**extra):
    return {"id": "c1", "codigo": "PROMO", "percentual_desconto": Decimal("10"), "valor_desconto": None,
            "ativo": True, "usos": 0, **extra}


def test_desconto_percentual_e_valor_fixo():
    assert calcular_desconto(_cupom(), Decimal("199.90"), HOJE, 0) == Decimal("19.99")
    assert calcular_desconto(_cupom(valor_desconto=Decimal("50")), Decimal("199.90"), HOJE, 0) == Decimal("50.00")


@pytest.mark.parametrize("cupom, usos_aluno, motivo", [
    (None, 0, "inválido"),
    (_cupom(ativo=False), 0, "inválido"),
    (_cupom(valido_de=date(2026, 12, 8)), 0, "ainda não"),
    (_cupom(valido_ate=date(2026, 12, 6)), 0, "expirou"),
    (_cupom(limite_usos=5, usos=5), 0, "limite"),
    (_cupom(uma_vez_por_aluno=True), 1, "já usou"),
    (_cupom(valor_desconto=Decimal("200")), 0, "valor inteiro"),
    (_cupom(percentual_desconto=Decimal("100")), 0, "valor inteiro"),
])
def test_cupom_recusado(cupom, usos_aluno, motivo):
    with pytest.raises(HTTPException) as erro:
        calcular_desconto(cupom, Decimal("199.90"), HOJE, usos_aluno)
    assert erro.value.status_code == 422 and motivo in erro.value.detail


def test_validade_inclui_o_primeiro_e_o_ultimo_dia():
    cupom = _cupom(valido_de=HOJE, valido_ate=HOJE, limite_usos=5, usos=4, uma_vez_por_aluno=True)
    assert calcular_desconto(cupom, Decimal("100"), HOJE, 0) == Decimal("10.00")
