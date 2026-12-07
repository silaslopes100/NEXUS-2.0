"""Instalação white-label: catálogo de módulos/edições, config assinada pelo Console,
bloqueio de rotas de módulos desligados, perfis desligados e marca nos textos gerados."""
from __future__ import annotations

import base64
import io
import json
import time

import pytest
import pytest_asyncio
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from httpx import ASGITransport, AsyncClient
from PIL import Image

from app.core.config import settings
from app.core.modulos import EDICOES, SelecaoInvalida, modulos_da_rota, selecao_padrao, validar_selecao
from app.core.security import hash_password
from app.main import app
from app.modules.auth.repository import InMemoryAuthRepository, set_auth_repository
from app.modules.instalacao import assets as assets_mod
from app.modules.instalacao.assinatura import assinar
from app.modules.instalacao.schemas import InstalacaoConfig
from app.modules.instalacao.service import salvar_config

INSTALACAO = "escola-teste"
CHAVE = Ed25519PrivateKey.generate()
CHAVE_PUBLICA = base64.b64encode(CHAVE.public_key().public_bytes_raw()).decode()


@pytest.fixture(autouse=True)
def instalacao(monkeypatch, tmp_path):
    # O repositório em memória vem do conftest (_instalacao_em_memoria).
    monkeypatch.setattr(settings, "INSTALACAO_ID", INSTALACAO)
    monkeypatch.setattr(settings, "CONSOLE_PUBLIC_KEY", CHAVE_PUBLICA)
    monkeypatch.setattr(assets_mod, "DIRETORIO", tmp_path)


@pytest_asyncio.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


def _cfg(**extra) -> dict:
    modulos, perfis = selecao_padrao(extra.get("edicao", "completo"))
    base = {"versao": 1, "edicao": "completo", "modulos_ativos": modulos, "perfis_ativos": perfis}
    return {**base, **extra}


async def _put_assinado(client, caminho, corpo: bytes, chave=CHAVE, instalacao=INSTALACAO, ts=None, **kw):
    headers = assinar(chave, instalacao, "PUT", caminho, corpo, timestamp=ts)
    headers["Content-Type"] = kw.pop("content_type", "application/json")
    return await client.put(caminho, content=corpo, headers=headers, **kw)


# ---------------------------------------------------------------- catálogo


def test_edicao_ead_nao_permite_presencial_nem_perfil_polo():
    modulos, perfis = selecao_padrao("ead")
    with pytest.raises(SelecaoInvalida) as exc:
        validar_selecao("ead", [*modulos, "presencial"], [*perfis, "polo"])
    texto = str(exc.value)
    assert "presencial" in texto and "polo" in texto


def test_dependencias_e_perfis_exigem_modulo():
    with pytest.raises(SelecaoInvalida) as exc:
        validar_selecao("completo", ["ead_vendas"], ["financeiro"])
    texto = str(exc.value)
    assert "depende de: ead, financeiro" in texto
    assert "O perfil financeiro exige o módulo financeiro" in texto


def test_edicao_ead_exige_sala_de_aula_virtual():
    with pytest.raises(SelecaoInvalida, match="obrigatórios"):
        validar_selecao("ead", ["chat"], [])


@pytest.mark.parametrize("edicao", list(EDICOES))
def test_padroes_das_edicoes_sao_validos(edicao):
    modulos, perfis = selecao_padrao(edicao)
    assert validar_selecao(edicao, modulos, perfis) == (modulos, perfis)


@pytest.mark.parametrize(
    "caminho, esperado",
    [
        ("/chat/conversas", {"chat"}),
        ("/ead/vitrine/turmas", {"ead", "ead_vendas"}),
        ("/ead/admin/matriculas", {"ead"}),
        ("/ava/gamificacao/ranking", {"ead", "gamificacao"}),
        ("/polos", {"presencial"}),
        ("/alunos/abc/licencas", {"presencial"}),
        ("/financeiro/pedidos/x/etiqueta", {"financeiro", "logistica"}),
        ("/alunos/gestao", set()),
        ("/auth/login", set()),
        ("/chatbot", set()),
    ],
)
def test_rotas_mapeadas_para_modulos(caminho, esperado):
    assert modulos_da_rota(caminho) == esperado


# ---------------------------------------------------------------- config pública


@pytest.mark.asyncio
async def test_sem_config_gravada_vale_o_padrao_original(client):
    res = await client.get("/instalacao/config")
    assert res.status_code == 200
    dados = res.json()
    assert dados["marca"]["nome"] == "NEXUS 2.0"
    assert dados["marca"]["instituicao"] == "ETADEMP"
    assert dados["tema"]["cor_primaria"] == "#2563EB"
    assert dados["edicao"] == "completo"
    assert "presencial" in dados["modulos_ativos"] and "polo" in dados["perfis_ativos"]
    assert dados["logos"] == {"logo": None, "logo_negativo": None}


# ---------------------------------------------------------------- assinatura do Console


@pytest.mark.asyncio
async def test_console_publica_config_assinada(client):
    corpo = json.dumps(_cfg(marca={"nome": "Escola Aurora", "nome_curto": "Aurora", "instituicao": "Instituto Aurora",
                                   "prefixo_codigos": "AU"},
                            tema={"cor_primaria": "#0f766e"})).encode()
    res = await _put_assinado(client, "/instalacao/config", corpo)
    assert res.status_code == 200, res.text
    publica = (await client.get("/instalacao/config")).json()
    assert publica["marca"]["nome"] == "Escola Aurora"
    assert publica["tema"]["cor_primaria"] == "#0F766E"
    assert publica["versao"] == 1


@pytest.mark.asyncio
async def test_recusa_versao_repetida(client):
    corpo = json.dumps(_cfg()).encode()
    assert (await _put_assinado(client, "/instalacao/config", corpo)).status_code == 200
    res = await _put_assinado(client, "/instalacao/config", corpo)
    assert res.status_code == 409


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "variacao",
    ["sem_assinatura", "outra_chave", "outra_instalacao", "expirada", "corpo_alterado"],
)
async def test_recusa_requisicao_nao_autenticada(client, variacao):
    corpo = json.dumps(_cfg()).encode()
    if variacao == "sem_assinatura":
        res = await client.put("/instalacao/config", content=corpo, headers={"Content-Type": "application/json"})
    elif variacao == "outra_chave":
        res = await _put_assinado(client, "/instalacao/config", corpo, chave=Ed25519PrivateKey.generate())
    elif variacao == "outra_instalacao":
        res = await _put_assinado(client, "/instalacao/config", corpo, instalacao="outra-escola")
    elif variacao == "expirada":
        res = await _put_assinado(client, "/instalacao/config", corpo, ts=int(time.time()) - 3600)
    else:
        headers = assinar(CHAVE, INSTALACAO, "PUT", "/instalacao/config", corpo)
        headers["Content-Type"] = "application/json"
        adulterado = json.dumps(_cfg(versao=99)).encode()
        res = await client.put("/instalacao/config", content=adulterado, headers=headers)
    assert res.status_code == 401
    assert (await client.get("/instalacao/config")).json()["versao"] == 0


@pytest.mark.asyncio
async def test_sem_chave_do_console_nao_aceita_alteracao(client, monkeypatch):
    monkeypatch.setattr(settings, "CONSOLE_PUBLIC_KEY", "")
    res = await _put_assinado(client, "/instalacao/config", json.dumps(_cfg()).encode())
    assert res.status_code == 503


@pytest.mark.asyncio
async def test_config_invalida_da_edicao_e_recusada(client):
    corpo = json.dumps(_cfg(edicao="ead", modulos_ativos=["ead", "presencial"], perfis_ativos=[])).encode()
    res = await _put_assinado(client, "/instalacao/config", corpo)
    assert res.status_code == 422


# ---------------------------------------------------------------- módulos desligados


@pytest.mark.asyncio
async def test_rota_de_modulo_desligado_responde_404(client):
    modulos, perfis = selecao_padrao("ead")
    salvar_config(InstalacaoConfig(versao=1, edicao="ead", modulos_ativos=[m for m in modulos if m != "chat"],
                                   perfis_ativos=perfis))
    res = await client.get("/chat/conversas")
    assert res.status_code == 404
    assert res.json()["detail"] == "Recurso não disponível nesta instalação."
    assert (await client.get("/polos")).status_code == 404
    # Núcleo continua respondendo (aqui, 401 por falta de login, não 404).
    assert (await client.get("/alunos/gestao")).status_code == 401


# ---------------------------------------------------------------- perfis desligados


@pytest.fixture
def auth_repo():
    repo = InMemoryAuthRepository()
    for uid, perfil, email in (("u-polo", "p-polo", "polo@x.com"), ("u-admin", "p-admin", "admin@x.com")):
        repo.usuarios[uid] = {
            "id": uid, "nome": uid, "sobrenome": "", "email": email, "cpf": None,
            "senha_hash": hash_password("senha123"), "senha_algoritmo": "argon2id", "status": "ativo",
            "perfil_id": perfil, "polo_id": "polo-1" if perfil == "p-polo" else None, "escola_id": None,
            "ultimo_login_em": None,
        }
    set_auth_repository(repo)
    return repo


@pytest.mark.asyncio
async def test_perfil_desligado_nao_entra_e_token_antigo_para_de_valer(client, auth_repo):
    login = await client.post("/auth/login", json={"email": "polo@x.com", "senha": "senha123"})
    assert login.status_code == 200
    token = login.json()["access_token"]

    modulos, perfis = selecao_padrao("ead")
    salvar_config(InstalacaoConfig(versao=1, edicao="ead", modulos_ativos=modulos, perfis_ativos=perfis))

    res = await client.post("/auth/login", json={"email": "polo@x.com", "senha": "senha123"})
    assert res.status_code == 403
    assert "Polo" in res.json()["detail"]
    me = await client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 403
    # Senha errada continua dando 401 (não revela que o perfil existe).
    errada = await client.post("/auth/login", json={"email": "polo@x.com", "senha": "outra"})
    assert errada.status_code == 401
    # Admin segue entrando.
    assert (await client.post("/auth/login", json={"email": "admin@x.com", "senha": "senha123"})).status_code == 200


# ---------------------------------------------------------------- marca e prefixo


def test_marca_e_prefixo_configurados_nos_textos_gerados():
    from app.core.codigos import gerar_numero_licenca, normalizar_numero_licenca, sql_nova_matricula
    from app.core.email import send_password_reset_email, sent_emails_history
    from app.modules.ava.gamificacao.regras import nome_nivel

    salvar_config(InstalacaoConfig.model_validate(_cfg(marca={
        "nome": "Escola Aurora", "nome_curto": "Aurora", "instituicao": "Instituto Aurora", "prefixo_codigos": "AU"})))

    sent_emails_history.clear()
    send_password_reset_email("a@x.com", "Ana", "tok")
    assert sent_emails_history[-1].subject == "Escola Aurora - Recuperação de Senha"
    assert "NEXUS" not in sent_emails_history[-1].body

    numero = gerar_numero_licenca()
    assert numero.startswith("AU-")
    assert normalizar_numero_licenca(numero.lower().replace("-", "")) == numero
    assert normalizar_numero_licenca(numero[3:]) == numero  # sem prefixo
    assert sql_nova_matricula().startswith("'AU-' ||")
    assert nome_nivel(99).startswith("Lenda Aurora")


def test_prefixo_invalido_e_recusado_na_config():
    with pytest.raises(ValueError):
        InstalacaoConfig.model_validate(_cfg(marca={"prefixo_codigos": "x'--"}))


# ---------------------------------------------------------------- logos e ícones


def _png(largura: int, altura: int) -> bytes:
    saida = io.BytesIO()
    Image.new("RGBA", (largura, altura), (200, 30, 30, 255)).save(saida, format="PNG")
    return saida.getvalue()


@pytest.mark.asyncio
async def test_console_envia_icone_e_gera_tamanhos(client):
    res = await _put_assinado(client, "/instalacao/assets/icone", _png(300, 200), content_type="image/png")
    assert res.status_code == 200, res.text
    icones = res.json()["icones"]
    assert {"favicon", "favicon-32", "icon-192", "icon-512", "maskable-512", "apple-touch"} <= set(icones)

    arquivo = await client.get(f"/instalacao/assets/{icones['icon-192']}")
    assert arquivo.status_code == 200
    assert "immutable" in arquivo.headers["cache-control"]
    assert Image.open(io.BytesIO(arquivo.content)).size == (192, 192)


@pytest.mark.asyncio
async def test_logo_invalido_e_recusado(client):
    res = await _put_assinado(client, "/instalacao/assets/logo", b"<svg></svg>", content_type="image/svg+xml")
    assert res.status_code == 415
    assert (await client.get("/instalacao/assets/..%2F..%2Fsegredo.png")).status_code == 404


@pytest.mark.asyncio
async def test_logo_sem_blob_configurado_explica_o_que_falta(client, monkeypatch):
    from vercel import blob

    async def sem_credenciais(*_a, **_kw):
        raise blob.BlobCredentialsError("Missing Blob credentials")

    monkeypatch.setattr(assets_mod, "_usa_blob", lambda: True)
    monkeypatch.setattr(blob, "put_blob", sem_credenciais)
    res = await _put_assinado(client, "/instalacao/assets/logo", _png(300, 100), content_type="image/png")
    assert res.status_code == 503
    assert "Vercel Blob" in res.json()["detail"] and "BLOB_READ_WRITE_TOKEN" in res.json()["detail"]


@pytest.mark.asyncio
async def test_republicar_o_mesmo_logo_regrava_o_mesmo_arquivo_no_blob(client, monkeypatch):
    # O nome do logo é o hash do conteúdo: a 2ª publicação grava no mesmo caminho e o Blob precisa aceitar.
    from unittest.mock import AsyncMock
    from vercel import blob

    put = AsyncMock()
    monkeypatch.setattr(assets_mod, "_usa_blob", lambda: True)
    monkeypatch.setattr(blob, "put_blob", put)
    for _ in range(2):
        res = await _put_assinado(client, "/instalacao/assets/logo", _png(300, 100), content_type="image/png")
        assert res.status_code == 200, res.text
    assert put.await_args_list[0].args[0] == put.await_args_list[1].args[0]
    assert all(c.kwargs["allow_overwrite"] is True for c in put.await_args_list)
