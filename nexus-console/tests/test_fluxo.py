"""Fluxo completo do Console contra uma instalação real do NEXUS (no mesmo processo).

Requer NEXUS_TEST_POSTGRES_DSN (banco do Console); pula sem ele.
"""
from __future__ import annotations

import io

import pytest
from PIL import Image

from console import publicacao
from console import repositorio as repo
from console.seguranca import cifrar, codigo_totp, hash_senha, novo_segredo_totp
from conftest import INSTALACAO_ID

SENHA = "senha-forte-do-operador"


@pytest.fixture
def operador(banco_console):
    segredo = novo_segredo_totp()
    operador_id = repo.criar_operador("Ana Operadora", "ana@console.dev", hash_senha(SENHA), cifrar(segredo))
    return {"id": operador_id, "segredo": segredo, "email": "ana@console.dev"}


async def _entrar(http, operador, codigo=None):
    return await http.post("/api/sessao/login", json={
        "email": operador["email"], "senha": SENHA, "codigo": codigo or codigo_totp(operador["segredo"])})


def _png(cor, tamanho):
    saida = io.BytesIO()
    Image.new("RGBA", tamanho, cor).save(saida, format="PNG")
    return saida.getvalue()


def _config(logos=None, **extra):
    base = {
        "edicao": "ead",
        "marca": {"nome": "Escola Aurora", "nome_curto": "Aurora", "subtitulo": "Educação a distância",
                  "instituicao": "Instituto Aurora", "prefixo_codigos": "AU"},
        "tema": {"cor_primaria": "#0f766e", "cor_destaque": "#F97316", "padrao": "claro", "permitir_alternar": False},
        "logos": logos or {},
        "modulos_ativos": ["ead", "ead_vendas", "financeiro", "chat"],
        "perfis_ativos": ["financeiro"],
    }
    base.update(extra)
    return base


@pytest.mark.asyncio
async def test_fluxo_completo_de_um_cliente(console_http, operador, nexus, monkeypatch):
    http = console_http
    # Sem sessão, nada feito.
    assert (await http.get("/api/clientes")).status_code == 401

    r = await _entrar(http, operador)
    assert r.status_code == 200, r.text
    assert (await http.get("/api/sessao")).json()["email"] == "ana@console.dev"

    r = await http.post("/api/clientes", json={"nome": "Instituto Aurora", "slug": "escola-aurora"})
    assert r.status_code == 201, r.text
    cliente_id = r.json()["id"]
    assert (await http.post("/api/clientes", json={"nome": "Outro", "slug": "escola-aurora"})).status_code == 409

    # Teste de conexão: catálogo público + status assinado.
    r = await http.post("/api/instalacoes/testar", json={"instalacao_id": INSTALACAO_ID, "api_url": "http://localhost:8000"})
    assert r.json()["ok"] is True, r.json()
    assert r.json()["status"]["instalacao_id"] == INSTALACAO_ID
    r = await http.post("/api/instalacoes/testar", json={"instalacao_id": "outra-escola", "api_url": "http://localhost:8000"})
    assert r.json()["ok"] is False and r.json()["etapa"] == "assinatura"
    assert "recusou a assinatura" in r.json()["erro"]

    hook = "https://api.vercel.com/v1/integrations/deploy/prj_123/abc"
    r = await http.put(f"/api/clientes/{cliente_id}/instalacao", json={
        "instalacao_id": INSTALACAO_ID, "api_url": "http://localhost:8000", "front_url": "http://localhost:3000",
        "deploy_hook": hook})
    assert r.status_code == 200, r.text
    assert r.json()["tem_deploy_hook"] is True
    assert "deploy" not in str(repo.instalacao(cliente_id)["deploy_hook_cripto"])  # guardado cifrado

    # Arquivos de marca.
    r = await http.post(f"/api/clientes/{cliente_id}/assets", data={"tipo": "logo"},
                        files={"arquivo": ("logo.png", _png((15, 118, 110, 255), (600, 160)), "image/png")})
    assert r.status_code == 201, r.text
    logo_id = r.json()["id"]
    r = await http.post(f"/api/clientes/{cliente_id}/assets", data={"tipo": "icone"},
                        files={"arquivo": ("icone.png", _png((249, 115, 22, 255), (512, 512)), "image/png")})
    icone_id = r.json()["id"]
    r = await http.post(f"/api/clientes/{cliente_id}/assets", data={"tipo": "logo"},
                        files={"arquivo": ("x.svg", b"<svg/>", "image/svg+xml")})
    assert r.status_code == 415
    assert (await http.get(f"/api/clientes/{cliente_id}/assets/{logo_id}")).headers["content-type"] == "image/png"

    # Regras de módulos vêm do catálogo da instalação.
    r = await http.post(f"/api/clientes/{cliente_id}/configuracoes",
                        json=_config(modulos_ativos=["ead", "presencial"], perfis_ativos=["polo"]))
    assert r.status_code == 422
    assert "presencial" in r.json()["detail"] and "polo" in r.json()["detail"]

    r = await http.post(f"/api/clientes/{cliente_id}/configuracoes", json=_config({"logo": logo_id, "icone": icone_id}))
    assert r.status_code == 201, r.text
    assert r.json()["versao"] == 1 and r.json()["status"] == "rascunho"

    # Publicação: envia logos, publica a config assinada e dispara o build do frontend.
    hooks = []

    async def hook_falso(url):
        hooks.append(url)

    monkeypatch.setattr(publicacao, "disparar_deploy_hook", hook_falso)
    r = await http.post(f"/api/clientes/{cliente_id}/configuracoes/1/publicar")
    assert r.status_code == 200, r.text
    assert r.json()["versao_instalacao"] == 1 and r.json()["redeploy_disparado"] is True
    assert hooks == [hook]

    publica = r.json()["config"]
    assert publica["marca"]["nome"] == "Escola Aurora" and publica["edicao"] == "ead"
    assert publica["tema"]["cor_primaria"] == "#0F766E"
    assert publica["logos"]["logo"].startswith("/instalacao/assets/logo-")
    assert {"favicon", "icon-192", "maskable-512"} <= set(publica["icones"])
    assert nexus.atual["config"]["marca"]["prefixo_codigos"] == "AU"

    # Só mudar módulos não exige novo build do frontend.
    r = await http.post(f"/api/clientes/{cliente_id}/configuracoes",
                        json=_config({"logo": logo_id, "icone": icone_id}, modulos_ativos=["ead", "financeiro"]))
    r = await http.post(f"/api/clientes/{cliente_id}/configuracoes/2/publicar")
    assert r.status_code == 200, r.text
    assert r.json()["versao_instalacao"] == 2 and r.json()["precisa_redeploy"] is False
    assert len(hooks) == 1

    cliente = (await http.get(f"/api/clientes/{cliente_id}")).json()
    assert cliente["versao_publicada"] == 2 and cliente["nome_plataforma"] == "Escola Aurora"
    versoes = (await http.get(f"/api/clientes/{cliente_id}/configuracoes")).json()
    assert [(v["versao"], v["status"]) for v in versoes] == [(2, "publicada"), (1, "publicada")]

    r = await http.post(f"/api/clientes/{cliente_id}/status")
    assert r.json()["status"]["versao_config"] == 2

    acoes = [a["acao"] for a in (await http.get(f"/api/auditoria?cliente_id={cliente_id}")).json()]
    for acao in ("cliente_criado", "instalacao_salva", "arquivo_enviado", "config_salva", "config_publicada"):
        assert acao in acoes


@pytest.mark.asyncio
async def test_publicacao_recusada_pela_instalacao_fica_registrada(console_http, operador, nexus, monkeypatch):
    http = console_http
    await _entrar(http, operador)
    cliente_id = (await http.post("/api/clientes", json={"nome": "Escola Beta", "slug": "escola-beta"})).json()["id"]
    await http.put(f"/api/clientes/{cliente_id}/instalacao",
                   json={"instalacao_id": INSTALACAO_ID, "api_url": "http://localhost:8000"})
    await http.post(f"/api/clientes/{cliente_id}/configuracoes", json=_config())

    # A instalação passa a esperar outra chave (ex.: CONSOLE_PUBLIC_KEY trocada no cliente).
    from app.core.config import settings

    monkeypatch.setattr(settings, "CONSOLE_PUBLIC_KEY", "MCowBQYDK2VwAyEA" + "A" * 28)
    r = await http.post(f"/api/clientes/{cliente_id}/configuracoes/1/publicar")
    assert r.status_code == 502
    versao = (await http.get(f"/api/clientes/{cliente_id}/configuracoes")).json()[0]
    assert versao["status"] == "falhou" and versao["erro"]
    assert nexus.atual is None


@pytest.mark.asyncio
async def test_login_exige_totp_bloqueia_tentativas_e_sessoes_podem_ser_encerradas(console_http, operador):
    http = console_http
    r = await http.post("/api/sessao/login", json={"email": operador["email"], "senha": SENHA, "codigo": "000000"})
    assert r.status_code == 401
    r = await http.post("/api/sessao/login", json={"email": operador["email"], "senha": "senha-errada-123", "codigo": codigo_totp(operador["segredo"])})
    assert r.status_code == 401

    # Escrita sem o cabeçalho do próprio frontend é recusada (proteção contra CSRF).
    r = await http.post("/api/sessao/login", headers={"X-Console-Requisicao": ""},
                        json={"email": operador["email"], "senha": SENHA, "codigo": codigo_totp(operador["segredo"])})
    assert r.status_code == 403

    assert (await _entrar(http, operador)).status_code == 200
    # O mesmo código não serve duas vezes.
    http.cookies.clear()
    assert (await _entrar(http, operador)).status_code == 401

    # Sair de todas as sessões invalida o cookie atual.
    import time

    r = await _entrar(http, operador, codigo_totp(operador["segredo"], time.time() + 30))
    assert r.status_code == 200
    cookie = dict(http.cookies)
    assert (await http.post("/api/sessao/sair-de-todas")).status_code == 200
    http.cookies.update(cookie)
    assert (await http.get("/api/sessao")).status_code == 401

    # Depois de 5 falhas seguidas, bloqueia por um tempo.
    for _ in range(5):
        await http.post("/api/sessao/login", json={"email": operador["email"], "senha": "x", "codigo": "000000"})
    r = await http.post("/api/sessao/login", json={"email": operador["email"], "senha": SENHA, "codigo": "123456"})
    assert r.status_code == 429
