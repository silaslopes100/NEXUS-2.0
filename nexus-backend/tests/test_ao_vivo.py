"""Testes do módulo `ao_vivo` (sessões, permissões, token do relay, slides e visão do aluno)."""
from __future__ import annotations

import jwt
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.core.config import settings
from app.core.modulos import selecao_padrao
from app.core.security import create_access_token, hash_password
from app.main import app
from app.modules.ao_vivo.repository import InMemoryAoVivoRepository, set_ao_vivo_repository
from app.modules.auth.repository import InMemoryAuthRepository, set_auth_repository
from app.modules.instalacao.schemas import InstalacaoConfig
from app.modules.instalacao.service import salvar_config

_PERFIS = {
    "p-admin": {"id": "p-admin", "nome": "admin", "descricao": "Administrador"},
    "p-professor": {"id": "p-professor", "nome": "professor", "descricao": "Professor"},
    "p-aluno": {"id": "p-aluno", "nome": "aluno", "descricao": "Aluno"},
}

V_ANA = "11111111-1111-1111-1111-111111111111"
V_BRUNO = "22222222-2222-2222-2222-222222222222"
TURMA_A = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
TURMA_B = "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"
LIVE = "https://www.youtube.com/live/dQw4w9WgXcQ"


def _usuario(user_id: str, perfil_id: str) -> dict:
    return {
        "id": user_id, "nome": user_id, "sobrenome": "", "email": f"{user_id}@nexus.com.br",
        "senha_hash": hash_password("senha123"), "senha_algoritmo": "argon2id", "status": "ativo",
        "perfil_id": perfil_id, "polo_id": None, "escola_id": None,
    }


@pytest.fixture
def repo(monkeypatch):
    auth = InMemoryAuthRepository()
    auth.perfis = dict(_PERFIS)
    for uid, perfil in [("admin-1", "p-admin"), ("ana", "p-professor"), ("bruno", "p-professor"),
                        ("aluno-a", "p-aluno"), ("aluno-b", "p-aluno")]:
        auth.usuarios[uid] = _usuario(uid, perfil)
    set_auth_repository(auth)

    r = InMemoryAoVivoRepository()
    r.vinculos_[V_ANA] = {
        "vinculo_id": V_ANA, "professor_id": "prof-ana", "professor_usuario_id": "ana", "professor_nome": "Ana",
        "turma_id": TURMA_A, "turma_nome": "Turma A", "disciplina_id": "disc-1", "disciplina_nome": "Eclesiologia",
        "curso_nome": "Teologia", "ativo": True,
    }
    r.vinculos_[V_BRUNO] = {
        "vinculo_id": V_BRUNO, "professor_id": "prof-bruno", "professor_usuario_id": "bruno",
        "professor_nome": "Bruno", "turma_id": TURMA_B, "turma_nome": "Turma B", "disciplina_id": "disc-2",
        "disciplina_nome": "Hermenêutica", "curso_nome": "Teologia", "ativo": True,
    }
    r.alunos_turma = {TURMA_A: ["aluno-a"], TURMA_B: ["aluno-b"]}
    set_ao_vivo_repository(r)
    monkeypatch.setattr(settings, "RELAY_SECRET", "segredo-do-relay-de-teste-com-32-bytes!")
    monkeypatch.setattr(settings, "RELAY_PUBLIC_URL", "wss://relay.teste/ingest")
    yield r
    set_ao_vivo_repository(None)


@pytest_asyncio.fixture
async def client(repo):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


def _h(user_id: str) -> dict:
    return {"Authorization": f"Bearer {create_access_token({'sub': user_id, 'tipo': 'access'})}"}


async def _criar(client, user="ana", vinculo=V_ANA, titulo="Aula 1"):
    return await client.post("/ao-vivo", json={"vinculo_id": vinculo, "titulo": titulo}, headers=_h(user))


@pytest.mark.asyncio
async def test_professor_ve_so_as_proprias_turmas_e_admin_ve_todas(client):
    ana = (await client.get("/ao-vivo/minhas-turmas", headers=_h("ana"))).json()
    assert [v["vinculo_id"] for v in ana] == [V_ANA]
    admin = (await client.get("/ao-vivo/minhas-turmas", headers=_h("admin-1"))).json()
    assert {v["vinculo_id"] for v in admin} == {V_ANA, V_BRUNO}


@pytest.mark.asyncio
async def test_aluno_nao_acessa_o_estudio(client):
    assert (await client.get("/ao-vivo/minhas-turmas", headers=_h("aluno-a"))).status_code == 403
    assert (await _criar(client, user="aluno-a")).status_code == 403


@pytest.mark.asyncio
async def test_professor_de_outra_turma_nao_cria_nem_mexe_na_aula(client):
    assert (await _criar(client, user="bruno", vinculo=V_ANA)).status_code == 403
    aula = (await _criar(client)).json()
    assert (await client.get(f"/ao-vivo/{aula['id']}", headers=_h("bruno"))).status_code == 403
    assert (await client.post(f"/ao-vivo/{aula['id']}/iniciar", headers=_h("bruno"))).status_code == 403
    assert (await client.post(f"/ao-vivo/{aula['id']}/token-relay", headers=_h("bruno"))).status_code == 403
    # Admin pode operar a aula de qualquer professor.
    assert (await client.get(f"/ao-vivo/{aula['id']}", headers=_h("admin-1"))).status_code == 200


@pytest.mark.asyncio
async def test_ciclo_de_status(client):
    res = await _criar(client)
    assert res.status_code == 201, res.text
    aula = res.json()
    assert aula["status"] == "preparando" and aula["turma_id"] == TURMA_A

    no_ar = (await client.post(f"/ao-vivo/{aula['id']}/iniciar", headers=_h("ana"))).json()
    assert no_ar["status"] == "ao_vivo" and no_ar["iniciada_em"]
    assert (await client.post(f"/ao-vivo/{aula['id']}/iniciar", headers=_h("ana"))).status_code == 409

    # Uma segunda aula da mesma turma não pode entrar no ar junto.
    outra = (await _criar(client, titulo="Aula 2")).json()
    assert (await client.post(f"/ao-vivo/{outra['id']}/iniciar", headers=_h("ana"))).status_code == 409

    fim = (await client.post(f"/ao-vivo/{aula['id']}/encerrar", headers=_h("ana"))).json()
    assert fim["status"] == "encerrada" and fim["encerrada_em"]
    assert (await client.post(f"/ao-vivo/{aula['id']}/encerrar", headers=_h("ana"))).status_code == 409
    assert (await client.post(f"/ao-vivo/{aula['id']}/token-relay", headers=_h("ana"))).status_code == 409
    assert (await client.patch(f"/ao-vivo/{aula['id']}", json={"titulo": "x"}, headers=_h("ana"))).status_code == 409

    lista = (await client.get("/ao-vivo", headers=_h("ana"))).json()["items"]
    assert [a["id"] for a in lista] == [outra["id"], aula["id"]]  # encerradas por último


@pytest.mark.asyncio
async def test_excluir_aula(client):
    aula = (await _criar(client)).json()
    url = f"/ao-vivo/{aula['id']}"
    # Outro professor não exclui; aula no ar também não.
    assert (await client.delete(url, headers=_h("bruno"))).status_code == 403
    await client.post(f"{url}/iniciar", headers=_h("ana"))
    assert (await client.delete(url, headers=_h("ana"))).status_code == 409

    await client.post(f"{url}/encerrar", headers=_h("ana"))
    assert (await client.delete(url, headers=_h("ana"))).status_code == 204
    assert (await client.get(url, headers=_h("ana"))).status_code == 404
    assert (await client.delete(url, headers=_h("ana"))).status_code == 404

    # Admin exclui aula de qualquer professor, mesmo ainda em preparo.
    outra = (await _criar(client, titulo="Aula 2")).json()
    assert (await client.delete(f"/ao-vivo/{outra['id']}", headers=_h("admin-1"))).status_code == 204


@pytest.mark.asyncio
async def test_link_da_live_precisa_ser_do_youtube(client):
    aula = (await _criar(client)).json()
    ruim = await client.patch(f"/ao-vivo/{aula['id']}", json={"youtube_url": "https://vimeo.com/123456"},
                              headers=_h("ana"))
    assert ruim.status_code == 422
    assert (await client.patch(f"/ao-vivo/{aula['id']}", json={"youtube_url": "http://x"},
                               headers=_h("ana"))).status_code == 422
    ok = (await client.patch(f"/ao-vivo/{aula['id']}", json={"youtube_url": LIVE}, headers=_h("ana"))).json()
    assert ok["embed"]["provedor"] == "youtube" and ok["embed"]["embed_id"] == "dQw4w9WgXcQ"
    limpo = (await client.patch(f"/ao-vivo/{aula['id']}", json={"youtube_url": ""}, headers=_h("ana"))).json()
    assert limpo["youtube_url"] is None and limpo["embed"] is None


@pytest.mark.asyncio
async def test_token_do_relay(client, monkeypatch):
    aula = (await _criar(client)).json()
    res = (await client.post(f"/ao-vivo/{aula['id']}/token-relay", headers=_h("ana"))).json()
    assert res["relay_url"] == "wss://relay.teste/ingest" and res["expira_em_s"] == 120
    claims = jwt.decode(res["token"], settings.RELAY_SECRET, algorithms=["HS256"], audience="nexus-relay")
    assert claims["sid"] == aula["id"] and claims["sub"] == "ana" and claims["turma_id"] == TURMA_A
    assert 0 < claims["exp"] - claims["iat"] <= 120
    with pytest.raises(jwt.InvalidTokenError):
        jwt.decode(res["token"], "outro-segredo", algorithms=["HS256"], audience="nexus-relay")

    monkeypatch.setattr(settings, "RELAY_SECRET", "")
    assert (await client.post(f"/ao-vivo/{aula['id']}/token-relay", headers=_h("ana"))).status_code == 503


@pytest.mark.asyncio
async def test_aluno_ve_so_as_aulas_no_ar_da_propria_turma(client):
    aula = (await _criar(client)).json()
    await client.patch(f"/ao-vivo/{aula['id']}", json={"youtube_url": LIVE}, headers=_h("ana"))
    assert (await client.get("/ao-vivo/aluno/ativas", headers=_h("aluno-a"))).json()["items"] == []

    await client.post(f"/ao-vivo/{aula['id']}/iniciar", headers=_h("ana"))
    itens = (await client.get("/ao-vivo/aluno/ativas", headers=_h("aluno-a"))).json()["items"]
    assert [i["id"] for i in itens] == [aula["id"]] and itens[0]["embed"]["embed_id"] == "dQw4w9WgXcQ"
    assert (await client.get("/ao-vivo/aluno/ativas", headers=_h("aluno-b"))).json()["items"] == []
    # Professor não usa a rota do aluno, e o aluno não abre a aula pelo estúdio.
    assert (await client.get("/ao-vivo/aluno/ativas", headers=_h("ana"))).status_code == 403
    assert (await client.get(f"/ao-vivo/{aula['id']}", headers=_h("aluno-a"))).status_code == 403


@pytest.mark.asyncio
async def test_slides_por_turma(client, tmp_path, monkeypatch):
    from app.core import blob_upload

    monkeypatch.setattr(settings, "CHAT_BLOB_READ_WRITE_TOKEN", "")
    monkeypatch.setattr(blob_upload, "UPLOADS_DIR", tmp_path)

    preparo = await client.post("/ao-vivo/slides/upload", json={"nome": "aula.pdf", "mime": "application/pdf",
                                                                 "tamanho": 9}, headers=_h("ana"))
    assert preparo.status_code == 200, preparo.text
    pathname = preparo.json()["pathname"]
    enviado = await client.post(f"/ao-vivo/slides/local?pathname={pathname}", headers=_h("ana"),
                                files={"arquivo": ("aula.pdf", b"%PDF-1.4\n", "application/pdf")})
    assert enviado.status_code == 200, enviado.text
    arquivo = {"url": enviado.json()["url"], "pathname": pathname, "nome": "aula.pdf", "mime": "application/pdf",
               "tamanho": 9}

    assert (await client.post("/ao-vivo/slides", json={"turma_id": TURMA_A, "arquivo": arquivo},
                              headers=_h("bruno"))).status_code == 403
    criado = await client.post("/ao-vivo/slides", json={"turma_id": TURMA_A, "arquivo": arquivo, "paginas": 12},
                               headers=_h("ana"))
    assert criado.status_code == 201, criado.text
    slide = criado.json()
    assert slide["paginas"] == 12 and slide["nome"] == "aula.pdf"

    lista = (await client.get(f"/ao-vivo/slides?turma_id={TURMA_A}", headers=_h("ana"))).json()["items"]
    assert [s["id"] for s in lista] == [slide["id"]]
    assert (await client.get(f"/ao-vivo/slides?turma_id={TURMA_A}", headers=_h("bruno"))).status_code == 403
    assert (await client.post("/ao-vivo/slides/upload", json={"nome": "x.png", "mime": "image/png", "tamanho": 9},
                              headers=_h("ana"))).status_code == 415

    assert (await client.delete(f"/ao-vivo/slides/{slide['id']}", headers=_h("ana"))).status_code == 204
    assert (await client.get(f"/ao-vivo/slides?turma_id={TURMA_A}", headers=_h("ana"))).json()["items"] == []


@pytest.mark.asyncio
async def test_modulo_desligado_responde_404(client):
    modulos, perfis = selecao_padrao("completo")
    salvar_config(InstalacaoConfig(versao=1, edicao="completo", modulos_ativos=[m for m in modulos if m != "ao_vivo"],
                                   perfis_ativos=perfis))
    assert (await client.get("/ao-vivo/minhas-turmas", headers=_h("ana"))).status_code == 404
    assert (await client.get("/ao-vivo/aluno/ativas", headers=_h("aluno-a"))).status_code == 404
