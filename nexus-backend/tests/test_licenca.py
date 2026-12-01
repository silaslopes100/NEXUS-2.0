"""Licença de uso emitida pelo Console: assinatura, situações (aviso, carência, suspensa) e bloqueio."""
from __future__ import annotations

import base64
import json
from datetime import date, timedelta

import pytest
import pytest_asyncio
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from httpx import ASGITransport, AsyncClient

from app.core.config import settings
from app.main import app
from app.modules.instalacao import licenca as licenca_mod
from app.modules.instalacao.assinatura import assinar
from app.modules.instalacao.licenca import (
    LicencaInvalida, calcular_situacao, emitir_token, hoje_local, ler_token,
)

INSTALACAO = "escola-licenca"
CHAVE = Ed25519PrivateKey.generate()
CHAVE_PUBLICA = base64.b64encode(CHAVE.public_key().public_bytes_raw()).decode()


@pytest.fixture(autouse=True)
def instalacao(monkeypatch):
    # Repositório da licença em memória vem do conftest (_instalacao_em_memoria).
    monkeypatch.setattr(settings, "INSTALACAO_ID", INSTALACAO)
    monkeypatch.setattr(settings, "CONSOLE_PUBLIC_KEY", CHAVE_PUBLICA)
    monkeypatch.setattr(settings, "LICENCA_OBRIGATORIA", True)


@pytest_asyncio.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


def _token(numero=1, valida_ate=None, chave=CHAVE, instalacao=INSTALACAO, **extra) -> str:
    valida_ate = valida_ate or hoje_local() + timedelta(days=60)
    dados = {"instalacao_id": instalacao, "numero": numero, "valida_ate": valida_ate.isoformat(),
             "carencia_dias": 7, "aviso_dias": 15, "plano": "mensal", "emitida_em": "2026-12-01T10:00:00Z", **extra}
    return emitir_token(chave, dados)


async def _enviar(client, token, chave=CHAVE):
    corpo = json.dumps({"token": token}).encode()
    headers = assinar(chave, INSTALACAO, "PUT", "/instalacao/licenca", corpo)
    headers["Content-Type"] = "application/json"
    return await client.put("/instalacao/licenca", content=corpo, headers=headers)


# ---------------------------------------------------------------- token e situações


def test_token_valido_e_lido():
    lic = ler_token(_token(numero=3, valida_ate=date(2027, 1, 31)))
    assert (lic.numero, lic.valida_ate, lic.carencia_dias, lic.aviso_dias) == (3, date(2027, 1, 31), 7, 15)


def test_token_alterado_de_outra_chave_ou_instalacao_e_recusado():
    payload, assinatura = _token().split(".")
    dados = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    dados["valida_ate"] = "2099-12-31"
    adulterado = base64.urlsafe_b64encode(json.dumps(dados).encode()).decode().rstrip("=") + "." + assinatura
    for token in (adulterado, _token(chave=Ed25519PrivateKey.generate()), _token(instalacao="outra-escola"), "lixo"):
        with pytest.raises(LicencaInvalida):
            ler_token(token)


@pytest.mark.parametrize(
    "dias, esperado",
    [(30, "ativa"), (16, "ativa"), (15, "aviso"), (0, "aviso"), (-1, "carencia"), (-7, "carencia"), (-8, "suspensa")],
)
def test_situacoes_conforme_a_data(dias, esperado):
    hoje = date(2026, 12, 1)
    lic = ler_token(_token(valida_ate=hoje + timedelta(days=dias)))
    assert calcular_situacao(lic, True, hoje).situacao == esperado


def test_sem_licenca_obrigatoria_nunca_bloqueia():
    lic = ler_token(_token(valida_ate=date(2020, 1, 1)))
    assert calcular_situacao(lic, False, date(2026, 12, 1)).situacao == "ativa"
    assert calcular_situacao(None, True, date(2026, 12, 1)).situacao == "suspensa"


# ---------------------------------------------------------------- API


@pytest.mark.asyncio
async def test_instalacao_original_sem_variavel_nao_e_afetada(client, monkeypatch):
    monkeypatch.setattr(settings, "LICENCA_OBRIGATORIA", False)
    assert (await client.get("/instalacao/config")).json()["licenca"] is None
    assert (await client.get("/turmas")).status_code != 402


@pytest.mark.asyncio
async def test_sem_licenca_bloqueia_e_licenca_do_console_libera(client):
    r = await client.get("/turmas")
    assert r.status_code == 402 and r.json()["codigo"] == "licenca_suspensa"
    # Continuam livres: config/marca (tela de suspensão), saúde, webhooks e crons.
    assert (await client.get("/instalacao/config")).json()["licenca"]["situacao"] == "suspensa"
    assert (await client.get("/health")).status_code == 200
    assert (await client.post("/financeiro/webhooks/asaas/producao", content=b"{}")).status_code != 402
    assert (await client.post("/auth/login", json={"email": "a@b.com", "senha": "x"})).status_code == 402

    r = await _enviar(client, _token(numero=1))
    assert r.status_code == 200, r.text
    assert r.json()["situacao"] == "ativa"
    assert (await client.get("/turmas")).status_code != 402  # liberado na hora (cache invalidado)


@pytest.mark.asyncio
async def test_carencia_avisa_e_depois_suspende(client):
    await _enviar(client, _token(numero=1, valida_ate=hoje_local() - timedelta(days=3)))
    cfg = (await client.get("/instalacao/config")).json()
    assert cfg["licenca"]["situacao"] == "carencia" and cfg["licenca"]["dias_restantes"] == -3
    assert cfg["licenca"]["suspensao_em"] == (hoje_local() + timedelta(days=5)).isoformat()
    assert (await client.get("/turmas")).status_code != 402

    await _enviar(client, _token(numero=2, valida_ate=hoje_local() - timedelta(days=8)))
    assert (await client.get("/turmas")).status_code == 402


@pytest.mark.asyncio
async def test_licenca_antiga_invalida_ou_sem_assinatura_e_recusada(client):
    assert (await _enviar(client, _token(numero=5))).status_code == 200
    assert (await _enviar(client, _token(numero=5))).status_code == 409
    assert (await _enviar(client, _token(numero=4, valida_ate=date(2099, 1, 1)))).status_code == 409
    assert (await _enviar(client, _token(numero=6, chave=Ed25519PrivateKey.generate()))).status_code == 422
    # Requisição não assinada pelo Console.
    r = await client.put("/instalacao/licenca", json={"token": _token(numero=7)})
    assert r.status_code == 401
    # A de número maior encurta a validade (é assim que o Console corrige uma licença).
    assert (await _enviar(client, _token(numero=8, valida_ate=hoje_local() - timedelta(days=30)))).status_code == 200
    assert (await client.get("/turmas")).status_code == 402


@pytest.mark.asyncio
async def test_status_para_o_console_mostra_a_licenca(client):
    await _enviar(client, _token(numero=2, valida_ate=date(2027, 3, 31)))
    caminho = "/instalacao/status"
    r = await client.get(caminho, headers=assinar(CHAVE, INSTALACAO, "GET", caminho, b""))
    assert r.status_code == 200, r.text
    assert r.json()["licenca"] == {"obrigatoria": True, "situacao": "ativa", "numero": 2, "valida_ate": "2027-03-31"}


def test_cache_nao_mascara_licenca_nova():
    licenca_mod.invalidar_cache()
    assert licenca_mod.situacao_atual().situacao == "suspensa"
    licenca_mod.salvar_licenca(_token(numero=1))
    assert licenca_mod.situacao_atual().situacao == "ativa"
