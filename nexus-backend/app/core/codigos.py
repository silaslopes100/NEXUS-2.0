"""Códigos legíveis gerados pelo sistema (número da licença e número de matrícula do aluno).

O prefixo (``NX`` por padrão) vem da marca da instalação (``marca.prefixo_codigos``), validado
como 2 a 4 letras maiúsculas.
"""
from __future__ import annotations

import re
import secrets
from typing import Optional

# Sem caracteres ambíguos (0/O, 1/I/L): fácil de ditar e digitar por alunos leigos.
ALFABETO_LICENCA = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
_BLOCO = "[2-9A-HJKMNP-Z]{4}"
_RE_PREFIXO = re.compile(r"[A-Z]{2,4}")


def prefixo_codigos() -> str:
    from app.core.marca import marca

    prefixo = marca().prefixo_codigos
    # Revalidado aqui porque entra como literal em SQL (sql_nova_matricula).
    if not _RE_PREFIXO.fullmatch(prefixo):
        raise RuntimeError(f"Prefixo de códigos inválido: {prefixo!r}")
    return prefixo


def sql_nova_matricula() -> str:
    """Expressão SQL do próximo número de matrícula: ``<PREFIXO>-<ANO>-<7 dígitos>``."""
    return (
        f"'{prefixo_codigos()}-' || to_char(now(), 'YYYY') || '-' "
        "|| lpad(nextval('seq_matricula_aluno')::text, 7, '0')"
    )


def gerar_numero_licenca() -> str:
    """PREFIXO-XXXX-XXXX com 8 caracteres aleatórios fortes (~8,5×10^11 combinações)."""
    corpo = "".join(secrets.choice(ALFABETO_LICENCA) for _ in range(8))
    return f"{prefixo_codigos()}-{corpo[:4]}-{corpo[4:]}"


def normalizar_numero_licenca(texto: Optional[str]) -> Optional[str]:
    """Aceita minúsculas, espaços, sem hífens e sem prefixo ("nx 7k4p 92qd", "7k4p92qd"); None se inválido."""
    prefixo = prefixo_codigos()
    regex = re.compile(rf"{prefixo}({_BLOCO})({_BLOCO})")
    bruto = re.sub(r"[^0-9A-Za-z]", "", texto or "").upper()
    # Tenta como digitado e com o prefixo acrescentado (o corpo pode começar com as letras do prefixo).
    for candidato in (bruto, prefixo + bruto):
        m = regex.fullmatch(candidato)
        if m:
            return f"{prefixo}-{m.group(1)}-{m.group(2)}"
    return None


def mascarar_numero_licenca(numero: Optional[str]) -> str:
    """Para logs: NX-7K4P-****."""
    if not numero or "-" not in numero:
        return "****"
    visivel = numero.rsplit("-", 1)[0]
    return f"{visivel}-****"
