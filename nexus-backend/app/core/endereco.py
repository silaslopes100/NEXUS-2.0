"""Endereço no Brasil (CEP e UF) ou no exterior (código postal e estado/província livres)."""
from __future__ import annotations

import re
from typing import Optional, Tuple

UFS = (
    "AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS", "MG", "PA",
    "PB", "PR", "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC", "SP", "SE", "TO",
)
MSG_SO_LICENCA = (
    "Fora do Brasil o material é produzido por gráfica local; só a licença é enviada."
)


def _texto(valor: Optional[str]) -> Optional[str]:
    limpo = (valor or "").strip()
    return limpo or None


def validar_endereco(
    pais: Optional[str], cep: Optional[str], uf: Optional[str]
) -> Tuple[str, Optional[str], Optional[str]]:
    """Normaliza (pais, cep, uf). Levanta ValueError com a mensagem para o usuário."""
    pais = (_texto(pais) or "BR").upper()
    if not re.fullmatch(r"[A-Z]{2}", pais):
        raise ValueError("País inválido")
    if pais == "BR":
        cep = re.sub(r"\D", "", cep or "") or None
        if cep is not None and len(cep) != 8:
            raise ValueError("CEP deve ter 8 dígitos")
        uf = (_texto(uf) or "").upper() or None
        if uf is not None and uf not in UFS:
            raise ValueError("UF inválida")
        return pais, cep, uf
    cep, uf = _texto(cep), _texto(uf)
    if cep is not None and len(cep) > 16:
        raise ValueError("Código postal deve ter até 16 caracteres")
    if uf is not None and len(uf) > 60:
        raise ValueError("Estado/Província deve ter até 60 caracteres")
    return pais, cep, uf


def no_brasil(pais: Optional[str]) -> bool:
    return (_texto(pais) or "BR").upper() == "BR"
