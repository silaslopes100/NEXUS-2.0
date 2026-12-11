"""Fakes para testar mappers sem banco real."""
from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _instalacao_em_memoria():
    """Config da instalação sempre em memória nos testes.

    Sem isto, o middleware de módulos e a marca leriam a tabela ``instalacao_config`` do banco
    apontado pelo ``.env`` local. Cada teste começa com a config padrão (tudo ligado).
    """
    from app.modules.instalacao.licenca import InMemoryLicencaRepository, set_licenca_repository
    from app.modules.instalacao.repository import InMemoryInstalacaoRepository, set_instalacao_repository
    from app.modules.instalacao.service import invalidar_cache

    set_instalacao_repository(InMemoryInstalacaoRepository())
    set_licenca_repository(InMemoryLicencaRepository())
    invalidar_cache()
    yield
    set_instalacao_repository(None)
    set_licenca_repository(None)
    invalidar_cache()


@pytest.fixture(autouse=True)
def notificacoes_mem():
    """Notificações sempre em memória: nenhum teste grava no sino nem lê preferências do banco do ``.env``."""
    from app.modules.notificacoes import InMemoryNotificacoesRepository, set_notificacoes_repository

    repo = InMemoryNotificacoesRepository()
    set_notificacoes_repository(repo)
    yield repo
    set_notificacoes_repository(None)


@pytest.fixture
def banco_postgres_vazio():
    """(nome, dsn) de um banco vazio no Postgres de teste; apagado no fim."""
    from postgres_util import DSN_ADMIN, MOTIVO_SKIP, apagar_banco, criar_banco_vazio

    if not DSN_ADMIN:
        pytest.skip(MOTIVO_SKIP)
    nome, dsn = criar_banco_vazio()
    yield nome, dsn
    apagar_banco(nome)


@pytest.fixture
def escola_postgres(banco_postgres_vazio, monkeypatch):
    """Escola nova (db/base.sql + seed + admin convidado) com a API apontada para ela.

    Devolve (dsn, BancoCriado). Pula o teste sem NEXUS_TEST_POSTGRES_DSN.
    """
    from postgres_util import apontar_api_para, criar_escola_teste, zerar_singletons

    _, dsn = banco_postgres_vazio
    criado = criar_escola_teste(dsn)
    apontar_api_para(dsn, monkeypatch)
    yield dsn, criado
    zerar_singletons()


class FakeCursor:
    def __init__(self, rows=None):
        self._rows = rows or []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, params=()):
        pass

    def fetchall(self):
        return self._rows

    def fetchone(self):
        return self._rows[0] if self._rows else None


class FakeConn:
    def __init__(self, perfis=None):
        self.perfis = perfis or [
            ("admin", "u-admin"),
            ("polo", "u-polo"),
            ("escola", "u-escola"),
            ("professor", "u-prof"),
            ("aluno", "u-aluno"),
        ]

    def cursor(self):
        return FakeCursor(self.perfis)


class FakeTarget:
    def __init__(self):
        self.conn = FakeConn()


class FakeRegistry:
    """Imita IdRegistry para uso em testes de mapper."""

    def __init__(self, mapping=None, user_polos=None):
        # mapping: (target_table, legacy_table, legacy_id) -> uuid
        self._mapping = {
            (t, lt, int(lid)): uuid
            for (t, lt, lid), uuid in (mapping or {}).items()
        }
        self._user_polos = {int(k): v for k, v in (user_polos or {}).items()}
        self._custom: dict[str, dict[str, str]] = {}
        self._target = FakeTarget()

    def resolve(self, target_table, legacy_table, legacy_id):
        if legacy_id in (None, "", 0):
            return None
        try:
            lid = int(legacy_id)
        except (TypeError, ValueError):
            return None
        return self._mapping.get((target_table, legacy_table, lid))

    def register(self, target_table, legacy_table, legacy_id, new_uuid):
        self._mapping[(target_table, legacy_table, int(legacy_id))] = new_uuid

    def set_value(self, namespace, key, value):
        self._custom.setdefault(namespace, {})[str(key)] = value

    def get_value(self, namespace, key):
        return self._custom.get(namespace, {}).get(str(key))

    def usuario_polo(self, user_legacy_id):
        if user_legacy_id in (None, "", 0):
            return None
        return self._user_polos.get(int(user_legacy_id))

    def role_to_perfil_nome(self, role_id):
        if role_id not in (None, "", 0):
            nome = self.get_value("role_perfil", str(role_id))
            if nome:
                return nome
        uuid = self.resolve("perfis", "role", role_id)
        if not uuid:
            return None
        for nome, uid in self._target.conn.perfis:
            if uid == uuid:
                return nome
        return None