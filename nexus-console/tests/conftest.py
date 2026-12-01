"""Fixtures do Console.

- Chaves e segredos descartáveis em todos os testes.
- ``banco_console``: banco PostgreSQL próprio por teste (requer NEXUS_TEST_POSTGRES_DSN, servidor de TESTE).
- ``nexus``: a API do NEXUS rodando no mesmo processo, como a instalação de um cliente (config em
  memória e PG_DSN vazio: nada toca o banco do .env do nexus-backend).
"""
from __future__ import annotations

import base64
import os
import sys
import uuid
from contextlib import closing
from pathlib import Path

import httpx
import psycopg2
import pytest
import pytest_asyncio
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

CONSOLE = Path(__file__).resolve().parents[1]
BACKEND = CONSOLE.parent / "nexus-backend"
for caminho in (CONSOLE, BACKEND):
    if str(caminho) not in sys.path:
        sys.path.insert(0, str(caminho))

from console.config import config  # noqa: E402

DSN_ADMIN = os.environ.get("NEXUS_TEST_POSTGRES_DSN", "")
INSTALACAO_ID = "escola-aurora"
CHAVE = Ed25519PrivateKey.generate()


@pytest.fixture(autouse=True)
def segredos(monkeypatch):
    bruta = CHAVE.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw,
                                serialization.NoEncryption())
    monkeypatch.setattr(config, "chave_privada", base64.b64encode(bruta).decode())
    monkeypatch.setattr(config, "segredos_chave", Fernet.generate_key().decode())
    monkeypatch.setattr(config, "jwt_segredo", "segredo-de-teste-" + "y" * 32)


@pytest.fixture
def banco_console(monkeypatch):
    if not DSN_ADMIN:
        pytest.skip("NEXUS_TEST_POSTGRES_DSN não configurado para banco de teste isolado")
    from console import db

    nome = f"console_teste_{uuid.uuid4().hex[:10]}"
    with closing(psycopg2.connect(DSN_ADMIN)) as adm:
        adm.autocommit = True
        with adm.cursor() as cur:
            cur.execute(f"CREATE DATABASE {nome}")
    base, _, _ = DSN_ADMIN.rpartition("/")
    monkeypatch.setattr(config, "database_url", f"{base}/{nome}")
    db.fechar()
    db.preparar_banco()
    yield config.database_url
    db.fechar()
    with closing(psycopg2.connect(DSN_ADMIN)) as adm:
        adm.autocommit = True
        with adm.cursor() as cur:
            cur.execute(f"DROP DATABASE IF EXISTS {nome} WITH (FORCE)")


@pytest.fixture
def nexus(monkeypatch, tmp_path):
    """A API do NEXUS como instalação do cliente, ligada ao Console pelo transporte de testes."""
    from app.core.config import settings
    from app.main import app as nexus_app
    from app.modules.instalacao import assets as assets_nexus
    from app.modules.instalacao.repository import InMemoryInstalacaoRepository, set_instalacao_repository
    from app.modules.instalacao.service import invalidar_cache

    from console import instalacao_api

    monkeypatch.setattr(settings, "PG_DSN", "")
    monkeypatch.setattr(settings, "INSTALACAO_ID", INSTALACAO_ID)
    monkeypatch.setattr(settings, "CONSOLE_PUBLIC_KEY",
                        base64.b64encode(CHAVE.public_key().public_bytes_raw()).decode())
    monkeypatch.setattr(assets_nexus, "DIRETORIO", tmp_path)
    from app.modules.instalacao.licenca import InMemoryLicencaRepository, set_licenca_repository

    repo = InMemoryInstalacaoRepository()
    set_instalacao_repository(repo)
    repo.licencas = InMemoryLicencaRepository()
    set_licenca_repository(repo.licencas)
    monkeypatch.setattr(settings, "LICENCA_OBRIGATORIA", False)
    invalidar_cache()
    monkeypatch.setattr(instalacao_api, "transporte_para_testes", httpx.ASGITransport(app=nexus_app))
    yield repo
    set_instalacao_repository(None)
    set_licenca_repository(None)
    invalidar_cache()


@pytest_asyncio.fixture
async def console_http():
    from console.app import app

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://console",
                                 headers={"X-Console-Requisicao": "1"}) as cliente:
        yield cliente
