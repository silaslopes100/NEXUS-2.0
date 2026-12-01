"""O Console prepara o próprio banco sozinho depois de um deploy (sem rodar preparar-banco à mão)."""
from __future__ import annotations

import uuid
from contextlib import closing

import psycopg2
import pytest

from console import db
from console import repositorio as repo
from console.config import config
from conftest import DSN_ADMIN


@pytest.fixture
def banco_vazio(monkeypatch):
    if not DSN_ADMIN:
        pytest.skip("NEXUS_TEST_POSTGRES_DSN não configurado para banco de teste isolado")
    nome = f"console_vazio_{uuid.uuid4().hex[:10]}"
    with closing(psycopg2.connect(DSN_ADMIN)) as adm:
        adm.autocommit = True
        with adm.cursor() as cur:
            cur.execute(f"CREATE DATABASE {nome}")
    dsn = f"{DSN_ADMIN.rpartition('/')[0]}/{nome}"
    monkeypatch.setattr(config, "database_url", dsn)
    db.fechar()
    yield dsn
    db.fechar()
    with closing(psycopg2.connect(DSN_ADMIN)) as adm:
        adm.autocommit = True
        with adm.cursor() as cur:
            cur.execute(f"DROP DATABASE IF EXISTS {nome} WITH (FORCE)")


def _sql(dsn, comando):
    with closing(psycopg2.connect(dsn)) as conn, conn.cursor() as cur:
        cur.execute(comando)
        conn.commit()
        return cur.fetchall() if cur.description else None


def test_primeira_consulta_cria_as_tabelas(banco_vazio):
    # Banco sem nada (como o Console em produção logo depois do deploy): a listagem funciona.
    assert repo.listar_clientes() == []
    assert _sql(banco_vazio, "SELECT hash FROM console_esquema") == [(db.hash_esquema(),)]


def test_esquema_alterado_e_reaplicado_uma_vez_por_instancia(banco_vazio):
    repo.listar_clientes()
    # Simula um deploy com esquema.sql novo: tabela ainda não existe e o hash gravado é o antigo.
    _sql(banco_vazio, "DROP TABLE webhook_eventos; UPDATE console_esquema SET hash = repeat('0', 64)")
    repo.listar_clientes()  # esta instância já conferiu: não consulta de novo
    assert _sql(banco_vazio, "SELECT to_regclass('webhook_eventos') IS NULL") == [(True,)]

    db.fechar()  # nova instância (cold start)
    assert repo.registrar_evento_webhook("evt_1", "PAYMENT_RECEIVED", "pay_1") is True
    assert _sql(banco_vazio, "SELECT hash FROM console_esquema") == [(db.hash_esquema(),)]
