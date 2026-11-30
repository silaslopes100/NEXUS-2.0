"""Retrato estrutural do schema public (tabelas, colunas, restrições, índices, funções, triggers, sequences).

Usado para comparar bancos sem depender da ordem do texto do pg_dump: os testes de integração e a
verificação de deriva (uma migração mudou a estrutura de um banco que já deveria tê-la?).
"""
from __future__ import annotations

import hashlib
from typing import Any, Dict, List, Set, Tuple

_CONSULTAS = {
    "colunas": """
        SELECT c.relname, a.attname, format_type(a.atttypid, a.atttypmod), a.attnotnull,
               coalesce(pg_get_expr(d.adbin, d.adrelid), '')
          FROM pg_attribute a
          JOIN pg_class c ON c.oid = a.attrelid AND c.relkind IN ('r', 'p')
          JOIN pg_namespace n ON n.oid = c.relnamespace AND n.nspname = 'public'
          LEFT JOIN pg_attrdef d ON d.adrelid = a.attrelid AND d.adnum = a.attnum
         WHERE a.attnum > 0 AND NOT a.attisdropped""",
    "restricoes": """
        SELECT conrelid::regclass::text, conname, pg_get_constraintdef(oid)
          FROM pg_constraint WHERE connamespace = 'public'::regnamespace""",
    "indices": """
        SELECT tablename, indexname, indexdef FROM pg_indexes WHERE schemaname = 'public'""",
    "funcoes": """
        SELECT p.proname, pg_get_function_identity_arguments(p.oid), md5(pg_get_functiondef(p.oid))
          FROM pg_proc p WHERE p.pronamespace = 'public'::regnamespace""",
    "triggers": """
        SELECT tgrelid::regclass::text, tgname, pg_get_triggerdef(oid)
          FROM pg_trigger WHERE NOT tgisinternal AND tgrelid::regclass::text NOT LIKE 'pg_%'""",
    "sequences": """
        SELECT sequencename, data_type::text, increment_by FROM pg_sequences WHERE schemaname = 'public'""",
}


def retrato(cur) -> Dict[str, Set[Tuple[Any, ...]]]:
    """Conjunto de tuplas por tipo de objeto (aceita cursor de tupla ou de dicionário)."""
    saida: Dict[str, Set[Tuple[Any, ...]]] = {}
    for chave, sql in _CONSULTAS.items():
        cur.execute(sql)
        linhas = cur.fetchall()
        saida[chave] = {tuple(l.values()) if isinstance(l, dict) else tuple(l) for l in linhas}
    return saida


def diferencas(a: Dict[str, Set[tuple]], b: Dict[str, Set[tuple]]) -> List[str]:
    """Descrição legível do que existe só em ``a`` (-) ou só em ``b`` (+)."""
    linhas: List[str] = []
    for chave in _CONSULTAS:
        for item in sorted(a.get(chave, set()) - b.get(chave, set()), key=str):
            linhas.append(f"- {chave}: {item}")
        for item in sorted(b.get(chave, set()) - a.get(chave, set()), key=str):
            linhas.append(f"+ {chave}: {item}")
    return linhas


def impressao_digital(r: Dict[str, Set[tuple]]) -> str:
    return hashlib.sha256(repr({k: sorted(v, key=str) for k, v in sorted(r.items())}).encode()).hexdigest()
