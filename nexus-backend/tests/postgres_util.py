"""Bancos de escola nova para os testes de integração com PostgreSQL real.

Requer NEXUS_TEST_POSTGRES_DSN apontando para um servidor de TESTE onde o usuário pode criar bancos
(ex.: postgresql://postgres@localhost:55432/postgres). Cada teste ganha um banco próprio, criado
com scripts/migrar.py (db/base.sql + db/seed.sql + admin convidado) e apagado no fim.
"""
from __future__ import annotations

import importlib
import os
import sys
import uuid
from contextlib import closing
from pathlib import Path
from typing import Tuple

import psycopg2

DSN_ADMIN = os.environ.get("NEXUS_TEST_POSTGRES_DSN", "")
MOTIVO_SKIP = "NEXUS_TEST_POSTGRES_DSN não configurado para banco de teste isolado"

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))
migrar = importlib.import_module("scripts.migrar")


def dsn_do_banco(nome: str) -> str:
    base, _, _ = DSN_ADMIN.rpartition("/")
    return f"{base}/{nome}"


def criar_banco_vazio() -> Tuple[str, str]:
    """(nome, dsn) de um banco recém-criado e vazio."""
    nome = f"nexus_escola_{uuid.uuid4().hex[:10]}"
    with closing(psycopg2.connect(DSN_ADMIN)) as adm:
        adm.autocommit = True
        with adm.cursor() as cur:
            cur.execute(f"CREATE DATABASE {nome}")
    return nome, dsn_do_banco(nome)


def criar_escola_teste(dsn: str):
    """Escola nova no banco vazio; devolve o BancoCriado (admin convidado e token)."""
    return migrar.criar_banco_novo(dsn, "Maria", "admin@aurora.edu.br", "Souza", log=lambda _m: None)


def apagar_banco(nome: str) -> None:
    from app.core.database import close_connection_pool

    close_connection_pool()
    with closing(psycopg2.connect(DSN_ADMIN)) as adm:
        adm.autocommit = True
        with adm.cursor() as cur:
            cur.execute(f"DROP DATABASE IF EXISTS {nome} WITH (FORCE)")


def zerar_singletons() -> None:
    """Repositórios guardados em variáveis de módulo por testes anteriores voltam ao padrão (Postgres)."""
    for nome, modulo in list(sys.modules.items()):
        if not nome.startswith("app.modules.") or modulo is None:
            continue
        for attr in ("_default_repo", "_default_admin_repo", "_repo", "_repo_instance", "_repo_padrao"):
            if hasattr(modulo, attr) and not callable(getattr(modulo, attr)):
                setattr(modulo, attr, None)


def apontar_api_para(dsn: str, monkeypatch) -> None:
    """A API (pool, settings e repositórios) passa a usar o banco ``dsn`` até o fim do teste."""
    from app.core import database
    from app.core.config import settings
    from app.modules.instalacao.repository import PostgresInstalacaoRepository, set_instalacao_repository
    from app.modules.instalacao.service import invalidar_cache

    database.close_connection_pool()
    monkeypatch.setattr(settings, "PG_DSN", dsn)
    zerar_singletons()
    set_instalacao_repository(PostgresInstalacaoRepository())
    invalidar_cache()
