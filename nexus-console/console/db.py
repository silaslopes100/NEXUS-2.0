"""Conexão com o banco do Console.

O esquema (``esquema.sql``) se prepara sozinho: na primeira consulta de cada instância, o Console
compara o hash do ``esquema.sql`` com o último aplicado (tabela ``console_esquema``) e, se mudou,
aplica o arquivo (idempotente). Assim, publicar um Console com tabelas novas não exige rodar
``python -m console.cli preparar-banco`` à mão (o comando continua existindo).
"""
from __future__ import annotations

import hashlib
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator, Optional

from psycopg2.extras import RealDictCursor
from psycopg2.pool import ThreadedConnectionPool

from console.config import config

ESQUEMA = Path(__file__).with_name("esquema.sql")
# Chave do advisory lock: duas instâncias subindo juntas não aplicam o esquema ao mesmo tempo.
_TRAVA_ESQUEMA = 7_314_202_601

_pool: Optional[ThreadedConnectionPool] = None
_dsn_do_pool: Optional[str] = None
_esquema_pronto = False
_trava = threading.Lock()


def _obter_pool() -> ThreadedConnectionPool:
    global _pool, _dsn_do_pool
    if not config.database_url:
        raise RuntimeError("CONSOLE_DATABASE_URL não configurado.")
    if _pool is None or _dsn_do_pool != config.database_url:
        fechar()
        _pool = ThreadedConnectionPool(minconn=1, maxconn=5, dsn=config.database_url)
        _dsn_do_pool = config.database_url
    return _pool


@contextmanager
def _transacao() -> Iterator[Any]:
    """Cursor de dicionário numa transação: commit no fim, rollback se der erro."""
    pool = _obter_pool()
    conn = pool.getconn()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        pool.putconn(conn)


@contextmanager
def cursor() -> Iterator[Any]:
    """Cursor de dicionário numa transação, com o esquema do Console garantido em dia."""
    garantir_esquema()
    with _transacao() as cur:
        yield cur


def fechar() -> None:
    global _pool, _dsn_do_pool, _esquema_pronto
    if _pool is not None:
        _pool.closeall()
    _pool, _dsn_do_pool, _esquema_pronto = None, None, False


def hash_esquema() -> str:
    return hashlib.sha256(ESQUEMA.read_bytes()).hexdigest()


def _aplicar(cur: Any, hash_atual: str) -> None:
    cur.execute(ESQUEMA.read_text(encoding="utf-8"))
    cur.execute(
        "CREATE TABLE IF NOT EXISTS console_esquema ("
        " id SMALLINT PRIMARY KEY DEFAULT 1 CHECK (id = 1),"
        " hash CHAR(64) NOT NULL,"
        " aplicado_em TIMESTAMPTZ NOT NULL DEFAULT now())"
    )
    cur.execute(
        "INSERT INTO console_esquema (id, hash) VALUES (1, %s) "
        "ON CONFLICT (id) DO UPDATE SET hash = EXCLUDED.hash, aplicado_em = now()",
        (hash_atual,),
    )


def preparar_banco() -> None:
    """Cria/atualiza as tabelas do Console (idempotente). Também usado pelo comando preparar-banco."""
    global _esquema_pronto
    hash_atual = hash_esquema()
    with _transacao() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(%s)", (_TRAVA_ESQUEMA,))
        _aplicar(cur, hash_atual)
    _esquema_pronto = True


def garantir_esquema() -> None:
    """Aplica o esquema.sql se ele mudou desde a última vez (uma checagem por instância)."""
    global _esquema_pronto
    if _esquema_pronto and _dsn_do_pool == config.database_url:
        return
    with _trava:
        if _esquema_pronto and _dsn_do_pool == config.database_url:
            return
        hash_atual = hash_esquema()
        with _transacao() as cur:
            cur.execute("SELECT to_regclass('console_esquema') IS NOT NULL AS existe")
            if cur.fetchone()["existe"]:
                cur.execute("SELECT hash FROM console_esquema WHERE id = 1")
                linha = cur.fetchone()
                if linha and linha["hash"] == hash_atual:
                    _esquema_pronto = True
                    return
            # Mudou (ou banco novo): trava e confere de novo, pois outra instância pode ter aplicado agora.
            cur.execute("SELECT pg_advisory_xact_lock(%s)", (_TRAVA_ESQUEMA,))
            cur.execute("SELECT to_regclass('console_esquema') IS NOT NULL AS existe")
            if cur.fetchone()["existe"]:
                cur.execute("SELECT hash FROM console_esquema WHERE id = 1")
                linha = cur.fetchone()
                if linha and linha["hash"] == hash_atual:
                    _esquema_pronto = True
                    return
            _aplicar(cur, hash_atual)
        _esquema_pronto = True
