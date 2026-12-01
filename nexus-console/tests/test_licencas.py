"""Licença de uso: ajuste manual, contrato, cobrança no Asaas (simulado), webhook, cron e bloqueio real
na instalação (NEXUS no mesmo processo). Os testes de fluxo requerem NEXUS_TEST_POSTGRES_DSN."""
from __future__ import annotations

from datetime import date, timedelta

import httpx
import pytest
import pytest_asyncio

from console import licencas
from console import repositorio as repo
from console.config import config
from console.seguranca import cifrar, codigo_totp, hash_senha, novo_segredo_totp
from conftest import INSTALACAO_ID
from fakes import FakeAsaas

SENHA = "senha-forte-do-operador"
TOKEN_WEBHOOK = "token-do-webhook-asaas"
CONTRATO = {"plano": "mensal", "valor": 199.9, "meio": "PIX", "pagador_nome": "Instituto Aurora LTDA",
            "pagador_documento": "12.345.678/0001-95", "pagador_email": "Financeiro@Aurora.edu.br"}


# ---------------------------------------------------------------- regras (sem banco)


def test_somar_meses_respeita_o_fim_do_mes():
    assert licencas.somar_meses(date(2026, 1, 31), 1) == date(2026, 2, 28)
    assert licencas.somar_meses(date(2026, 11, 15), 3) == date(2027, 2, 15)


def test_proxima_cobranca():
    contrato = {"plano": "trimestral", "carencia_dias": 7, "aviso_dias": 15}
    hoje = date(2026, 12, 1)
    # Em dia: continua o ciclo e vence no último dia da licença atual.
    assert licencas.proxima_cobranca(contrato, date(2026, 12, 10), hoje) == (
        date(2026, 12, 11), date(2027, 3, 10), date(2026, 12, 10))
    # Na carência: ainda continua o ciclo, mas o vencimento não pode estar no passado.
    assert licencas.proxima_cobranca(contrato, date(2026, 11, 28), hoje) == (
        date(2026, 11, 29), date(2027, 2, 27), date(2026, 12, 2))
    # Suspensa ou sem licença: ciclo novo a partir de hoje.
    assert licencas.proxima_cobranca(contrato, date(2026, 10, 1), hoje)[0] == hoje
    assert licencas.proxima_cobranca(contrato, None, hoje)[0] == hoje


# ---------------------------------------------------------------- fluxo


@pytest.fixture
def asaas_fake(monkeypatch):
    fake = FakeAsaas()
    monkeypatch.setattr(licencas, "asaas", lambda: fake)
    monkeypatch.setattr(config, "asaas_token", "chave-asaas")
    monkeypatch.setattr(config, "asaas_webhook_token", TOKEN_WEBHOOK)
    monkeypatch.setattr(config, "cron_segredo", "segredo-cron")
    return fake


@pytest_asyncio.fixture
async def sessao(console_http, banco_console):
    segredo = novo_segredo_totp()
    repo.criar_operador("Ana", "ana@console.dev", hash_senha(SENHA), cifrar(segredo))
    r = await console_http.post("/api/sessao/login", json={"email": "ana@console.dev", "senha": SENHA,
                                                           "codigo": codigo_totp(segredo)})
    assert r.status_code == 200, r.text
    return console_http


@pytest_asyncio.fixture
async def escola():
    """Cliente HTTP direto na API do NEXUS (como o navegador da escola)."""
    from app.main import app as nexus_app

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=nexus_app), base_url="http://escola") as cliente:
        yield cliente


async def _cliente_conectado(http) -> str:
    cliente_id = (await http.post("/api/clientes", json={"nome": "Instituto Aurora", "slug": INSTALACAO_ID})).json()["id"]
    r = await http.put(f"/api/clientes/{cliente_id}/instalacao", json={
        "instalacao_id": INSTALACAO_ID, "api_url": "http://localhost:8000", "front_url": "http://localhost:3000"})
    assert r.status_code == 200, r.text
    return cliente_id


async def _webhook(corpo, token=TOKEN_WEBHOOK):
    """Chamado pelo Asaas: sem cookie de sessão e sem o cabeçalho anti-CSRF do Console."""
    from console.app import app

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://console") as asaas_http:
        return await asaas_http.post("/api/webhooks/asaas", json=corpo, headers={"asaas-access-token": token})


async def _cron(http, segredo="segredo-cron"):
    return await http.get("/api/cron/licencas", headers={"Authorization": f"Bearer {segredo}"})


@pytest.mark.asyncio
async def test_licenca_vencida_suspende_e_o_pagamento_libera(sessao, nexus, asaas_fake, escola, monkeypatch):
    from app.core.config import settings

    http = sessao
    monkeypatch.setattr(settings, "LICENCA_OBRIGATORIA", True)
    cliente_id = await _cliente_conectado(http)
    hoje = licencas.hoje()

    # Sem licença, a escola fica suspensa (a tela de marca continua respondendo).
    assert (await escola.get("/turmas")).status_code == 402
    assert (await escola.get("/instalacao/config")).json()["licenca"]["situacao"] == "suspensa"

    # Ajuste manual: exige o identificador e é enviado assinado na hora.
    ajuste = {"valida_ate": (hoje - timedelta(days=10)).isoformat(), "motivo": "manual",
              "observacao": "Cliente migrado com atraso", "confirmacao": "errado"}
    assert (await http.post(f"/api/clientes/{cliente_id}/licenca/ajustar", json=ajuste)).status_code == 422
    r = await http.post(f"/api/clientes/{cliente_id}/licenca/ajustar", json={**ajuste, "confirmacao": INSTALACAO_ID})
    assert r.status_code == 200, r.text
    assert r.json()["numero"] == 1 and r.json()["erro_envio"] is None
    assert nexus.licencas.atual["numero"] == 1
    assert (await escola.get("/turmas")).status_code == 402  # venceu há 10 dias: passou da carência

    r = await http.put(f"/api/clientes/{cliente_id}/contrato", json=CONTRATO)
    assert r.status_code == 200, r.text
    assert r.json()["contrato"]["pagador_documento"] == "12345678000195"
    assert r.json()["situacao"] == "suspensa"

    # Cron diário: gera a cobrança (uma só, mesmo rodando de novo).
    assert (await _cron(http, "errado")).status_code == 401
    assert (await _cron(http)).json()["geradas"] == 1
    assert (await _cron(http)).json()["geradas"] == 0
    painel = (await http.get(f"/api/clientes/{cliente_id}/licenca")).json()
    cobranca = painel["cobrancas"][0]
    assert cobranca["status"] == "pendente" and cobranca["invoice_url"] and cobranca["pix_copia_cola"]
    assert cobranca["periodo_inicio"] == hoje.isoformat()  # estava suspensa: ciclo novo a partir de hoje
    assert len(asaas_fake.cobrancas) == 1 and len(asaas_fake.clientes) == 1

    # Webhook: token errado é recusado; o pagamento libera a escola na hora.
    evento = asaas_fake.pagar(cobranca["asaas_id"])
    assert (await _webhook(evento, token="outro")).status_code == 401
    r = await _webhook(evento)
    assert r.status_code == 200, r.text
    assert r.json()["resultado"].startswith("licença 2 até")
    assert (await escola.get("/turmas")).status_code != 402
    fim = date.fromisoformat(cobranca["periodo_fim"])
    assert nexus.licencas.atual["valida_ate"] == hoje + (fim - hoje)
    assert (await _webhook(evento)).json()["resultado"] == "repetido"

    # Estorno: só marca e alerta; a licença não muda sozinha.
    r = await _webhook({"id": "evt_estorno", "event": "PAYMENT_REFUNDED", "payment": {"id": cobranca["asaas_id"]}})
    assert r.json()["resultado"].startswith("estornada")
    painel = (await http.get(f"/api/clientes/{cliente_id}/licenca")).json()
    assert painel["cobrancas"][0]["status"] == "estornado" and painel["cobrancas"][0]["alerta"]
    assert painel["numero"] == 2 and painel["situacao"] in ("ativa", "aviso")

    acoes = {a["acao"] for a in (await http.get(f"/api/auditoria?cliente_id={cliente_id}")).json()}
    assert {"licenca_ajustada", "contrato_salvo", "cobranca_gerada", "webhook_asaas"} <= acoes
    lista = (await http.get("/api/clientes")).json()
    assert lista[0]["licenca_situacao"] in ("ativa", "aviso")


@pytest.mark.asyncio
async def test_cobranca_manual_pagamento_fora_do_asaas_e_cancelamento(sessao, nexus, asaas_fake):
    http = sessao
    cliente_id = await _cliente_conectado(http)
    hoje = licencas.hoje()
    valida_ate = hoje + timedelta(days=5)
    await http.post(f"/api/clientes/{cliente_id}/licenca/ajustar", json={
        "valida_ate": valida_ate.isoformat(), "motivo": "cortesia", "observacao": "Período de teste", "confirmacao": INSTALACAO_ID})

    # Sem contrato não há o que cobrar.
    assert (await http.post(f"/api/clientes/{cliente_id}/cobrancas")).status_code == 409
    await http.put(f"/api/clientes/{cliente_id}/contrato", json={**CONTRATO, "plano": "anual"})

    r = await http.post(f"/api/clientes/{cliente_id}/cobrancas")
    assert r.status_code == 201, r.text
    cobranca = r.json()
    assert cobranca["periodo_inicio"] == (valida_ate + timedelta(days=1)).isoformat()
    assert cobranca["vencimento"] == valida_ate.isoformat()
    assert (await http.post(f"/api/clientes/{cliente_id}/cobrancas")).status_code == 409  # já há uma em aberto

    r = await http.post(f"/api/cobrancas/{cobranca['id']}/pagamento-manual",
                        json={"data": hoje.isoformat(), "observacao": "Transferência recebida"})
    assert r.status_code == 200, r.text
    assert r.json()["licenca"]["valida_ate"] == cobranca["periodo_fim"]
    assert asaas_fake.recebidas_em_dinheiro == [cobranca["asaas_id"]]
    assert nexus.licencas.atual["numero"] == 2
    assert (await http.post(f"/api/cobrancas/{cobranca['id']}/pagamento-manual",
                            json={"data": hoje.isoformat(), "observacao": "de novo"})).status_code == 409

    # Próximo período: gerar e cancelar.
    proxima = (await http.post(f"/api/clientes/{cliente_id}/cobrancas")).json()
    assert proxima["periodo_inicio"] == (date.fromisoformat(cobranca["periodo_fim"]) + timedelta(days=1)).isoformat()
    assert (await http.post(f"/api/cobrancas/{proxima['id']}/cancelar")).status_code == 200
    assert asaas_fake.canceladas == [proxima["asaas_id"]]
    acoes = {a["acao"] for a in (await http.get(f"/api/auditoria?cliente_id={cliente_id}")).json()}
    assert {"pagamento_manual", "cobranca_cancelada"} <= acoes


@pytest.mark.asyncio
async def test_licenca_nao_enviada_e_reenviada_pelo_cron(sessao, nexus, asaas_fake, monkeypatch):
    from console import instalacao_api

    http = sessao
    cliente_id = await _cliente_conectado(http)
    transporte = instalacao_api.transporte_para_testes
    monkeypatch.setattr(instalacao_api, "transporte_para_testes",
                        httpx.MockTransport(lambda req: httpx.Response(503, json={"detail": "fora do ar"})))
    r = await http.post(f"/api/clientes/{cliente_id}/licenca/ajustar", json={
        "valida_ate": (licencas.hoje() + timedelta(days=90)).isoformat(), "motivo": "manual",
        "observacao": "Contrato assinado", "confirmacao": INSTALACAO_ID})
    assert r.status_code == 200 and r.json()["erro_envio"]
    painel = (await http.get(f"/api/clientes/{cliente_id}/licenca")).json()
    assert painel["envio_pendente"] is True

    monkeypatch.setattr(instalacao_api, "transporte_para_testes", transporte)
    assert (await _cron(http)).json()["reenviadas"] == 1
    assert nexus.licencas.atual["numero"] == 1
    assert (await http.get(f"/api/clientes/{cliente_id}/licenca")).json()["envio_pendente"] is False


@pytest.mark.asyncio
async def test_sem_instalacao_nao_emite(sessao, asaas_fake):
    http = sessao
    cliente_id = (await http.post("/api/clientes", json={"nome": "Sem Instalação", "slug": "sem-inst"})).json()["id"]
    r = await http.post(f"/api/clientes/{cliente_id}/licenca/ajustar", json={
        "valida_ate": "2027-01-01", "motivo": "manual", "observacao": "Teste qualquer", "confirmacao": "sem-inst"})
    assert r.status_code == 409 and "Conecte a instalação" in r.json()["detail"]
