"""Persistência da configuração da instalação (linha única + histórico)."""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional, Protocol

from app.core.config import settings
from app.core.database import get_db_cursor


class InstalacaoRepositoryInterface(Protocol):
    def obter(self) -> Optional[Dict[str, Any]]: ...

    def salvar(self, versao: int, config: Dict[str, Any], origem: str) -> bool:
        """Grava se ``versao`` for maior que a atual; devolve False se outra versão igual/maior já existe."""
        ...

    def historico(self, limite: int) -> List[Dict[str, Any]]: ...


class PostgresInstalacaoRepository:
    def obter(self) -> Optional[Dict[str, Any]]:
        with get_db_cursor() as cur:
            cur.execute("SELECT versao, config, atualizado_em FROM instalacao_config WHERE id = 1")
            row = cur.fetchone()
        return dict(row) if row else None

    def salvar(self, versao: int, config: Dict[str, Any], origem: str) -> bool:
        dados = json.dumps(config, ensure_ascii=False)
        with get_db_cursor() as cur:
            # Upsert condicional: duas publicações concorrentes não regridem a versão.
            cur.execute(
                """
                INSERT INTO instalacao_config (id, versao, config, atualizado_em)
                VALUES (1, %s, %s::jsonb, now())
                ON CONFLICT (id) DO UPDATE
                   SET versao = EXCLUDED.versao, config = EXCLUDED.config, atualizado_em = now()
                 WHERE instalacao_config.versao < EXCLUDED.versao
                RETURNING versao
                """,
                (versao, dados),
            )
            if cur.fetchone() is None:
                return False
            cur.execute(
                "INSERT INTO instalacao_config_historico (versao, config, origem) VALUES (%s, %s::jsonb, %s)",
                (versao, dados, origem),
            )
        return True

    def historico(self, limite: int) -> List[Dict[str, Any]]:
        with get_db_cursor() as cur:
            cur.execute(
                "SELECT versao, origem, aplicada_em FROM instalacao_config_historico "
                "ORDER BY aplicada_em DESC LIMIT %s",
                (limite,),
            )
            return [dict(r) for r in cur.fetchall()]


class InMemoryInstalacaoRepository:
    def __init__(self) -> None:
        self.atual: Optional[Dict[str, Any]] = None
        self.registros: List[Dict[str, Any]] = []

    def obter(self) -> Optional[Dict[str, Any]]:
        return dict(self.atual) if self.atual else None

    def salvar(self, versao: int, config: Dict[str, Any], origem: str) -> bool:
        if self.atual and self.atual["versao"] >= versao:
            return False
        self.atual = {"versao": versao, "config": json.loads(json.dumps(config))}
        self.registros.append({"versao": versao, "origem": origem})
        return True

    def historico(self, limite: int) -> List[Dict[str, Any]]:
        return list(reversed(self.registros))[:limite]


_repo: Optional[InstalacaoRepositoryInterface] = None


def get_instalacao_repository() -> InstalacaoRepositoryInterface:
    global _repo
    if _repo is None:
        # Sem banco configurado (testes, scripts), a instalação roda com a config padrão em memória.
        _repo = PostgresInstalacaoRepository() if settings.PG_DSN else InMemoryInstalacaoRepository()
    return _repo


def set_instalacao_repository(repo: Optional[InstalacaoRepositoryInterface]) -> None:
    global _repo
    _repo = repo
