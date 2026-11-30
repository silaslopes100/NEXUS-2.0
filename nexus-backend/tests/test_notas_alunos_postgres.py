"""Listagem de notas do admin (/notas-historico/notas/admin) num PostgreSQL real, sobre o esquema de
uma escola nova (db/base.sql): paginação, ordem, filtros e busca por nome, CPF e matrícula.

Usa a fixture ``escola_postgres`` (tests/conftest.py), que pula sem NEXUS_TEST_POSTGRES_DSN.
"""
from __future__ import annotations

import uuid
from contextlib import closing
from datetime import datetime, timedelta, timezone

import psycopg2

from app.modules import notas_historico

INICIO = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _popular(dsn: str) -> dict:
    """32 alunos com uma nota de Teologia cada; o aluno 00 tem ainda uma nota de História mais recente
    ("extra") e o aluno 01 uma de História sem data de atualização ("sem-data")."""
    ids = {"teologia": str(uuid.uuid4()), "historia": str(uuid.uuid4())}
    with closing(psycopg2.connect(dsn)) as conn, conn, conn.cursor() as cur:
        cur.execute(
            "INSERT INTO disciplinas (id, nome, sku) VALUES (%s, 'Teologia', 'TEO-001'), (%s, 'História', 'HIS-001')",
            (ids["teologia"], ids["historia"]),
        )
        for i in range(32):
            usuario, aluno, nota = (str(uuid.uuid4()) for _ in range(3))
            ids[f"aluno-{i:02}"], ids[f"nota-{i:02}"] = aluno, nota
            cur.execute(
                "INSERT INTO usuarios (id, nome, sobrenome, email, cpf) VALUES (%s, %s, 'Teste', %s, %s)",
                (usuario, "Joana" if i == 12 else f"Pessoa {i:02}", f"pessoa{i:02}@example.com", f"12345678{i:03}"),
            )
            cur.execute(
                "INSERT INTO alunos (id, usuario_id, numero_matricula) VALUES (%s, %s, %s)",
                (aluno, usuario, f"NX-2026-{i:07d}"),
            )
            cur.execute(
                "INSERT INTO notas (id, aluno_id, disciplina_id, origem, valor, atualizado_em) "
                "VALUES (%s, %s, %s, 'manual', 7, %s)",
                (nota, aluno, ids["teologia"], INICIO + timedelta(hours=i)),
            )
        ids["extra"], ids["sem-data"] = str(uuid.uuid4()), str(uuid.uuid4())
        cur.execute(
            "INSERT INTO notas (id, aluno_id, disciplina_id, origem, valor, atualizado_em) VALUES "
            "(%s, %s, %s, 'manual', 8, %s), (%s, %s, %s, 'manual', 9, NULL)",
            (ids["extra"], ids["aluno-00"], ids["historia"], INICIO + timedelta(days=60),
             ids["sem-data"], ids["aluno-01"], ids["historia"]),
        )
    return ids


def _listar(q=None, aluno_id=None, disciplina_id=None, disciplina_nome=None, limit=30, offset=0):
    return notas_historico._listar_notas_admin(q, aluno_id, disciplina_id, disciplina_nome, limit, offset)


def _ids(resposta) -> list:
    return [str(item["id"]) for item in resposta["items"]]


def test_listagem_notas_admin_postgres(escola_postgres):
    dsn, _ = escola_postgres
    ids = _popular(dsn)

    # Paginação: 34 notas em páginas de 30 + 4, sem repetir.
    primeira, segunda = _listar(), _listar(offset=30)
    assert primeira["total"] == segunda["total"] == 34
    assert len(primeira["items"]) == 30 and len(segunda["items"]) == 4
    todas = _ids(primeira) + _ids(segunda)
    assert len(set(todas)) == 34
    # Ordem: mais recentemente atualizada primeiro; sem data de atualização por último.
    assert todas[0] == ids["extra"] and todas[-1] == ids["sem-data"]

    teologia = _listar(disciplina_nome="teolog")
    assert teologia["total"] == 32
    assert _ids(teologia)[0] == ids["nota-31"]

    assert _ids(_listar(disciplina_id=ids["historia"])) == [ids["extra"], ids["sem-data"]]
    assert set(_ids(_listar(aluno_id=ids["aluno-00"]))) == {ids["nota-00"], ids["extra"]}

    # Busca por CPF com máscara.
    assert set(_ids(_listar(q="123.456.780-00"))) == {ids["nota-00"], ids["extra"]}
    # Busca por matrícula digitando só os números (sem "NX" e sem hífens).
    por_matricula = _listar(q="20260000007")
    assert _ids(por_matricula) == [ids["nota-07"]]
    assert por_matricula["items"][0]["aluno_matricula"] == "NX-2026-0000007"
    # Por nome (termo sem dígitos: dígitos também são procurados no CPF).
    assert _ids(_listar(q="joana")) == [ids["nota-12"]]
