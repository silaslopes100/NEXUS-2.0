"""Busca por número de matrícula tolerante a formato.

A matrícula é gravada como ``NX-2026-0001234``, mas quem digita costuma usar só
os números (``20260001234``), sem hífens (``NX20260001234``) ou com espaços.
Por isso a comparação ignora caixa e tudo que não for letra ou dígito, nos dois
lados: ``2026 0001234``, ``nx-2026-0001234`` e ``0001234`` encontram o aluno.
"""
from __future__ import annotations

import re
from typing import Optional

_NAO_ALFANUMERICO = re.compile(r"[^0-9a-z]")

# Padrão LIKE que nunca casa: a coluna normalizada só tem [0-9a-z].
_NUNCA_CASA = "-"


def normalizar_matricula(texto: Optional[str]) -> str:
    """``"NX-2026-0001234"`` -> ``"nx20260001234"``."""
    return _NAO_ALFANUMERICO.sub("", (texto or "").lower())


def sql_matricula(coluna: str, placeholder: str = "%s") -> str:
    """Condição SQL que compara a matrícula normalizada; o parâmetro vem de ``like_matricula``.

    Usar só com ``cursor.execute(sql, params)`` (o ``%%`` não aparece aqui de propósito:
    o padrão é montado em Python, não dentro do SQL).
    """
    return f"regexp_replace(lower(coalesce({coluna}, '')), '[^0-9a-z]', '', 'g') LIKE {placeholder}"


def like_matricula(termo: Optional[str]) -> str:
    """Parâmetro para ``sql_matricula``. Termo sem letras nem dígitos não casa com nenhuma matrícula."""
    normalizado = normalizar_matricula(termo)
    return f"%{normalizado}%" if normalizado else _NUNCA_CASA


def matricula_contem(numero: Optional[str], termo: Optional[str]) -> bool:
    """Equivalente em Python de ``sql_matricula`` (repositórios em memória e filtros locais)."""
    normalizado = normalizar_matricula(termo)
    return bool(normalizado) and normalizado in normalizar_matricula(numero)
