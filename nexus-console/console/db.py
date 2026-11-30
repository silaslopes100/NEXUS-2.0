"""Conexão com o banco do Console."""
from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator, Optional

from psycopg2.extras import RealDictCursor
from psycopg2.pool import ThreadedConnectionPool

from console.config import config

_pool: Optional[ThreadedConnectionPool] = None
_dsn_do_pool: Optional[str] = None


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
def cursor() -> Iterator[Any]:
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


def fechar() -> None:
    global _pool, _dsn_do_pool
    if _pool is not None:
        _pool.closeall()
    _pool, _dsn_do_pool = None, None


def preparar_banco() -> None:
    """Cria/atualiza as tabelas do Console (idempotente)."""
    sql = (Path(__file__).with_name("esquema.sql")).read_text(encoding="utf-8")
    with cursor() as cur:
        cur.execute(sql)
