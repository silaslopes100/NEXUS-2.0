"""Testes do módulo `ao_vivo`: sessões, permissões, canal do YouTube da escola (Google falso), token do relay,
slides e visão do aluno.

Toda aula nasce agendada no canal da escola; o fixture ``repo`` já deixa um canal conectado.
"""
from __future__ import annotations

import base64
import hashlib
import json
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse

import httpx
import jwt
import pytest
import pytest_asyncio
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from httpx import ASGITransport, AsyncClient

from app.core.config import settings
from app.core.crypto import encrypt_secret
from app.core.modulos import selecao_padrao
from app.core.security import create_access_token, hash_password
from app.main import app
from app.modules.ao_vivo import service as ao_vivo_service
from app.modules.ao_vivo import youtube as yt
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
RTMP = "rtmp://a.rtmp.youtube.com/live2"
CHAVE_ESCOLA = "abcd-efgh-ijkl"
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32


class GoogleFalso:
    """Responde como o OAuth do Google e a YouTube Data API; registra as chamadas."""

    def __init__(self) -> None:
        self.chamadas: list[tuple[str, str, dict, bytes]] = []
        self.falhas: dict[str, tuple[int, dict]] = {}  # "MÉTODO caminho" -> resposta de erro
        self.contador = 0
        self.chat_novas: list[dict] = []  # mensagens que a próxima leitura do chat devolve

    def __call__(self, req: httpx.Request) -> httpx.Response:
        chave = f"{req.method} {req.url.path}"
        self.chamadas.append((req.method, req.url.path, dict(req.url.params), req.content))
        if chave in self.falhas:
            codigo, corpo = self.falhas[chave]
            return httpx.Response(codigo, json=corpo)
        if req.url.path == "/token":
            form = parse_qs(req.content.decode())
            if form["grant_type"] == ["authorization_code"]:
                return httpx.Response(200, json={"access_token": "acc-1", "refresh_token": "refresh-novo",
                                                 "expires_in": 3600})
            return httpx.Response(200, json={"access_token": "acc-2", "expires_in": 3600})
        if req.url.path == "/revoke":
            return httpx.Response(200)
        if chave == "GET /youtube/v3/channels":
            return httpx.Response(200, json={"items": [{"id": "UC123", "snippet": {
                "title": "Escola Teste", "thumbnails": {"default": {"url": "https://yt3.ggpht.com/x"}}}}]})
        if chave == "POST /youtube/v3/liveBroadcasts":
            self.contador += 1
            return httpx.Response(200, json={"id": f"BROADCAST{self.contador:02d}"})  # 11 caracteres, como no YouTube
        if chave == "POST /youtube/v3/liveStreams":
            return httpx.Response(200, json={"id": f"STREAM{self.contador}"})
        if chave == "GET /youtube/v3/liveStreams":
            return httpx.Response(200, json={"items": [{"cdn": {"ingestionInfo": {
                "ingestionAddress": RTMP, "streamName": CHAVE_ESCOLA}}}]})
        if chave == "GET /youtube/v3/liveBroadcasts":
            return httpx.Response(200, json={"items": [{"snippet": {"liveChatId": "CHAT1"}}]})
        if chave == "GET /youtube/v3/liveChat/messages":
            novas, self.chat_novas = self.chat_novas, []
            return httpx.Response(200, json={"items": novas, "nextPageToken": f"TOKEN{len(self.chamadas)}",
                                             "pollingIntervalMillis": 5000})
        if req.method == "DELETE":
            return httpx.Response(204)
        if req.method in ("POST", "PUT"):
            return httpx.Response(200, json={})
        return httpx.Response(404, json={"error": {"message": "rota falsa"}})

    def feitas(self, metodo: str, caminho: str) -> list:
        return [c for c in self.chamadas if c[0] == metodo and c[1] == caminho]


def _usuario(user_id: str, perfil_id: str) -> dict:
    return {
        "id": user_id, "nome": user_id, "sobrenome": "", "email": f"{user_id}@nexus.com.br",
        "senha_hash": hash_password("senha123"), "senha_algoritmo": "argon2id", "status": "ativo",
        "perfil_id": perfil_id, "polo_id": None, "escola_id": None,
    }


@pytest.fixture
def google(monkeypatch, tmp_path):
    from app.core import blob_upload

    falso = GoogleFalso()
    ao_vivo_service.set_youtube_transport(httpx.MockTransport(falso))
    yt._cache_access.clear()
    monkeypatch.setattr(settings, "YOUTUBE_CLIENT_ID", "cliente.apps.googleusercontent.com")
    monkeypatch.setattr(settings, "YOUTUBE_CLIENT_SECRET", "segredo-google")
    monkeypatch.setattr(settings, "YOUTUBE_TOKEN_KEY", Fernet.generate_key().decode())
    monkeypatch.setattr(settings, "YOUTUBE_REDIRECT_URI", "http://api.teste/ao-vivo/youtube/callback")
    monkeypatch.setattr(settings, "CHAT_BLOB_READ_WRITE_TOKEN", "")
    monkeypatch.setattr(blob_upload, "UPLOADS_DIR", tmp_path)
    yield falso
    ao_vivo_service.set_youtube_transport(None)
    yt._cache_access.clear()


@pytest.fixture
def repo(monkeypatch, google):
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
    # Canal da escola já conectado pelo admin.
    r.salvar_canal({"canal_id": "UC123", "canal_titulo": "Escola Teste", "canal_imagem": None,
                    "refresh_token_cifrado": encrypt_secret("refresh-secreto", key=settings.YOUTUBE_TOKEN_KEY),
                    "conectado_por": "admin-1"})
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


async def _criar(client, user="ana", vinculo=V_ANA, titulo="Aula 1", **extra):
    return await client.post("/ao-vivo", json={"vinculo_id": vinculo, "titulo": titulo, **extra}, headers=_h(user))


def _abrir_destino(dst: str, segredo: str) -> dict:
    """Como o relay: decifra o claim ``dst`` do token."""
    bruto = base64.urlsafe_b64decode(dst + "=" * (-len(dst) % 4))
    chave = hashlib.sha256(f"nexus-relay-destino:{segredo}".encode()).digest()
    return json.loads(AESGCM(chave).decrypt(bruto[:12], bruto[12:], None))


async def _capa(client) -> dict:
    preparo = (await client.post("/ao-vivo/capas/upload", json={"nome": "capa.png", "mime": "image/png",
                                                                "tamanho": len(PNG)}, headers=_h("ana"))).json()
    enviado = await client.post(f"/ao-vivo/capas/local?pathname={preparo['pathname']}", headers=_h("ana"),
                                files={"arquivo": ("capa.png", PNG, "image/png")})
    assert enviado.status_code == 200, enviado.text
    return {"url": enviado.json()["url"], "pathname": preparo["pathname"], "nome": "capa.png",
            "mime": "image/png", "tamanho": len(PNG)}


def _futuro(horas: int = 24) -> str:
    return (datetime.now(timezone.utc) + timedelta(hours=horas)).isoformat()


# ---------------------------------------------------------------------------
# Sessões e permissões
# ---------------------------------------------------------------------------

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
async def test_ciclo_de_status(client, notificacoes_mem):
    notificacoes_mem.grupos[f"turma:{TURMA_A}"] = ["u-aluno-a"]
    res = await _criar(client)
    assert res.status_code == 201, res.text
    aula = res.json()
    assert aula["status"] == "preparando" and aula["turma_id"] == TURMA_A

    no_ar = (await client.post(f"/ao-vivo/{aula['id']}/iniciar", headers=_h("ana"))).json()
    assert no_ar["status"] == "ao_vivo" and no_ar["iniciada_em"]
    assert notificacoes_mem.itens[-1]["destino_usuario_id"] == "u-aluno-a"
    assert notificacoes_mem.itens[-1]["titulo"].startswith("Aula ao vivo começando")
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
async def test_excluir_aula(client, google):
    aula = (await _criar(client)).json()
    url = f"/ao-vivo/{aula['id']}"
    # Outro professor não exclui; aula no ar também não.
    assert (await client.delete(url, headers=_h("bruno"))).status_code == 403
    await client.post(f"{url}/iniciar", headers=_h("ana"))
    assert (await client.delete(url, headers=_h("ana"))).status_code == 409

    # Aula que foi ao ar: a gravação fica no canal.
    await client.post(f"{url}/encerrar", headers=_h("ana"))
    assert (await client.delete(url, headers=_h("ana"))).status_code == 204
    assert not google.feitas("DELETE", "/youtube/v3/liveBroadcasts")
    assert (await client.get(url, headers=_h("ana"))).status_code == 404
    assert (await client.delete(url, headers=_h("ana"))).status_code == 404

    # Admin exclui aula de qualquer professor; a que nunca foi ao ar sai também do YouTube.
    outra = (await _criar(client, titulo="Aula 2")).json()
    assert (await client.delete(f"/ao-vivo/{outra['id']}", headers=_h("admin-1"))).status_code == 204
    assert google.feitas("DELETE", "/youtube/v3/liveBroadcasts")[0][2]["id"] == outra["youtube_broadcast_id"]


# ---------------------------------------------------------------------------
# Canal da escola obrigatório
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_sem_canal_da_escola_nao_ha_aula(client, repo, monkeypatch):
    repo.canal = None
    res = await _criar(client)
    assert res.status_code == 409 and "canal" in res.json()["detail"]
    assert repo.aulas == {}

    monkeypatch.setattr(settings, "YOUTUBE_CLIENT_ID", "")
    assert (await _criar(client)).status_code == 503
    canal = (await client.get("/ao-vivo/youtube/canal", headers=_h("ana"))).json()
    assert canal["configurado"] is False and canal["conectado"] is False


@pytest.mark.asyncio
async def test_link_da_live_nao_e_editavel(client):
    aula = (await _criar(client)).json()
    res = await client.patch(f"/ao-vivo/{aula['id']}", json={"youtube_url": "https://www.youtube.com/live/dQw4w9WgXcQ"},
                             headers=_h("ana"))
    assert res.status_code == 200
    assert res.json()["youtube_url"] == "https://www.youtube.com/watch?v=BROADCAST01"


@pytest.mark.asyncio
async def test_token_do_relay_leva_o_destino_do_canal_da_escola(client, repo, monkeypatch):
    aula = (await _criar(client)).json()
    res = (await client.post(f"/ao-vivo/{aula['id']}/token-relay", headers=_h("ana"))).json()
    assert res["relay_url"] == "wss://relay.teste/ingest" and res["expira_em_s"] == 120
    assert CHAVE_ESCOLA not in json.dumps(res)  # a chave não aparece em claro para o navegador
    claims = jwt.decode(res["token"], settings.RELAY_SECRET, algorithms=["HS256"], audience="nexus-relay")
    assert claims["sid"] == aula["id"] and claims["sub"] == "ana" and claims["turma_id"] == TURMA_A
    assert 0 < claims["exp"] - claims["iat"] <= 120
    assert _abrir_destino(claims["dst"], settings.RELAY_SECRET) == {"rtmpUrl": RTMP, "streamKey": CHAVE_ESCOLA}
    with pytest.raises(jwt.InvalidTokenError):
        jwt.decode(res["token"], "outro-segredo", algorithms=["HS256"], audience="nexus-relay")

    # Aula antiga, sem live no canal: não transmite até ser agendada.
    antiga_id = repo.criar_aula({"vinculo_id": V_ANA, "turma_id": TURMA_A, "disciplina_id": "disc-1",
                                 "professor_id": "prof-ana", "titulo": "Antiga"})
    recusa = await client.post(f"/ao-vivo/{antiga_id}/token-relay", headers=_h("ana"))
    assert recusa.status_code == 409 and "canal do YouTube da escola" in recusa.json()["detail"]
    assert (await client.post(f"/ao-vivo/{antiga_id}/youtube", headers=_h("ana"))).status_code == 200
    assert (await client.post(f"/ao-vivo/{antiga_id}/token-relay", headers=_h("ana"))).status_code == 200

    monkeypatch.setattr(settings, "RELAY_SECRET", "")
    assert (await client.post(f"/ao-vivo/{aula['id']}/token-relay", headers=_h("ana"))).status_code == 503


@pytest.mark.asyncio
async def test_aluno_ve_so_as_aulas_no_ar_da_propria_turma(client):
    aula = (await _criar(client)).json()
    assert (await client.get("/ao-vivo/aluno/ativas", headers=_h("aluno-a"))).json()["items"] == []

    await client.post(f"/ao-vivo/{aula['id']}/iniciar", headers=_h("ana"))
    itens = (await client.get("/ao-vivo/aluno/ativas", headers=_h("aluno-a"))).json()["items"]
    assert [i["id"] for i in itens] == [aula["id"]] and itens[0]["embed"]["embed_id"] == "BROADCAST01"
    assert (await client.get("/ao-vivo/aluno/ativas", headers=_h("aluno-b"))).json()["items"] == []
    # Professor não usa a rota do aluno, e o aluno não abre a aula pelo estúdio.
    assert (await client.get("/ao-vivo/aluno/ativas", headers=_h("ana"))).status_code == 403
    assert (await client.get(f"/ao-vivo/{aula['id']}", headers=_h("aluno-a"))).status_code == 403


@pytest.mark.asyncio
async def test_slides_por_turma(client):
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


# ---------------------------------------------------------------------------
# Conexão do canal (admin) e agendamento
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_admin_conecta_o_canal_da_escola(client, repo, google):
    repo.canal = None
    # Só o admin conecta, e só volta para origens permitidas.
    assert (await client.post("/ao-vivo/youtube/conectar", json={"volta": "http://localhost:3000"},
                              headers=_h("ana"))).status_code == 403
    assert (await client.post("/ao-vivo/youtube/conectar", json={"volta": "https://malicioso.com"},
                              headers=_h("admin-1"))).status_code == 422
    url = (await client.post("/ao-vivo/youtube/conectar", json={"volta": "http://localhost:3000"},
                             headers=_h("admin-1"))).json()["url"]
    q = parse_qs(urlparse(url).query)
    assert url.startswith(yt.AUTH_URL)
    assert q["scope"] == [yt.ESCOPO] and q["access_type"] == ["offline"]
    assert q["redirect_uri"] == ["http://api.teste/ao-vivo/youtube/callback"]

    assert (await client.get("/ao-vivo/youtube/callback?code=x&state=forjado")).status_code == 400
    cancelado = await client.get(f"/ao-vivo/youtube/callback?error=access_denied&state={q['state'][0]}")
    assert cancelado.headers["location"].startswith("http://localhost:3000/admin/ao-vivo/youtube?youtube=erro")

    volta = await client.get(f"/ao-vivo/youtube/callback?code=abc&state={q['state'][0]}")
    assert volta.status_code == 302
    assert volta.headers["location"] == "http://localhost:3000/admin/ao-vivo/youtube?youtube=conectado"
    assert repo.canal["canal_id"] == "UC123"
    assert "refresh-novo" not in repo.canal["refresh_token_cifrado"]  # guardado cifrado
    canal = (await client.get("/ao-vivo/youtube/canal", headers=_h("ana"))).json()
    assert canal["conectado"] and canal["canal_titulo"] == "Escola Teste"

    assert (await client.delete("/ao-vivo/youtube/canal", headers=_h("ana"))).status_code == 403
    assert (await client.delete("/ao-vivo/youtube/canal", headers=_h("admin-1"))).status_code == 204
    assert google.feitas("POST", "/revoke")
    assert repo.canal is None


@pytest.mark.asyncio
async def test_agendar_com_capa_e_descricao(client, google):
    res = await _criar(client, titulo="Aula <1>", descricao="Leitura: Atos 2", agendada_para=_futuro(),
                       capa=await _capa(client))
    assert res.status_code == 201, res.text
    aula = res.json()
    assert aula["youtube_broadcast_id"] == "BROADCAST01" and aula["youtube_aviso"] is None
    assert aula["youtube_url"] == "https://www.youtube.com/watch?v=BROADCAST01"
    assert aula["embed"]["embed_id"] == "BROADCAST01"
    assert aula["visibilidade"] == "unlisted" and aula["descricao"] == "Leitura: Atos 2"
    assert aula["capa_url"].startswith("/ao-vivo/capas/local/")

    corpo = json.loads(google.feitas("POST", "/youtube/v3/liveBroadcasts")[0][3])
    assert corpo["snippet"]["title"] == "Aula ‹1›"  # o YouTube recusa < e >
    assert corpo["snippet"]["description"] == "Leitura: Atos 2"
    assert corpo["status"]["privacyStatus"] == "unlisted"
    assert corpo["contentDetails"]["enableAutoStart"] is True
    assert google.feitas("POST", "/youtube/v3/liveBroadcasts/bind")[0][2]["streamId"] == "STREAM1"
    capa = google.feitas("POST", "/upload/youtube/v3/thumbnails/set")[0]
    assert capa[2]["videoId"] == "BROADCAST01" and capa[3] == PNG

    # Edição no NEXUS vai para o YouTube.
    editada = await client.patch(f"/ao-vivo/{aula['id']}", json={"titulo": "Aula 1 (remarcada)",
                                                                  "agendada_para": _futuro(48)}, headers=_h("ana"))
    assert editada.status_code == 200, editada.text
    put = json.loads(google.feitas("PUT", "/youtube/v3/liveBroadcasts")[0][3])
    assert put["id"] == "BROADCAST01" and put["snippet"]["title"] == "Aula 1 (remarcada)"

    # O aluno da turma vê a próxima aula; o de outra turma não.
    agendadas = (await client.get("/ao-vivo/aluno/agendadas", headers=_h("aluno-a"))).json()["items"]
    assert [a["id"] for a in agendadas] == [aula["id"]]
    assert (await client.get("/ao-vivo/aluno/agendadas", headers=_h("aluno-b"))).json()["items"] == []


@pytest.mark.asyncio
async def test_avisos_e_falhas_do_youtube(client, repo, google):
    # Capa recusada (canal não verificado): a transmissão é criada e fica o aviso.
    google.falhas["POST /upload/youtube/v3/thumbnails/set"] = (403, {"error": {"message": "forbidden",
                                                                              "errors": [{"reason": "forbidden"}]}})
    aula = (await _criar(client, titulo="Com capa", capa=await _capa(client))).json()
    assert aula["youtube_broadcast_id"] and "verificado" in aula["youtube_aviso"]

    # Canal sem live habilitada: nada é criado.
    google.falhas["POST /youtube/v3/liveBroadcasts"] = (403, {"error": {
        "message": "x", "errors": [{"reason": "liveStreamingNotEnabled"}]}})
    antes = set(repo.aulas)
    res = await _criar(client, titulo="Sem live")
    assert res.status_code == 409 and "habilitadas" in res.json()["detail"]
    assert set(repo.aulas) == antes

    # Horário no passado é recusado antes de ir ao YouTube.
    passado = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    assert (await _criar(client, agendada_para=passado)).status_code == 422

    # Acesso revogado no Google: 409 e o canal fica marcado para reconectar.
    del google.falhas["POST /youtube/v3/liveBroadcasts"]
    yt._cache_access.clear()
    google.falhas["POST /token"] = (400, {"error": "invalid_grant", "error_description": "Token has been revoked."})
    res = await _criar(client, titulo="Revogado")
    assert res.status_code == 409 and "reconectar" in res.json()["detail"]
    assert (await client.get("/ao-vivo/youtube/canal", headers=_h("ana"))).json()["erro"]


@pytest.mark.asyncio
async def test_aula_aberta_tambem_nasce_no_canal_da_escola(client, repo, google):
    corpo = {"publico": "todos", "disciplina_id": "99999999-9999-9999-9999-999999999999", "titulo": "Aberta"}
    repo.disciplinas[corpo["disciplina_id"]] = {"id": corpo["disciplina_id"], "nome": "Teologia Sistemática"}
    # Só o Admin abre aula para todos.
    assert (await client.post("/ao-vivo", json=corpo, headers=_h("ana"))).status_code == 403
    res = await client.post("/ao-vivo", json={**corpo, "agendada_para": _futuro()}, headers=_h("admin-1"))
    assert res.status_code == 201, res.text
    aula = res.json()
    assert aula["publico"] == "todos" and aula["turma_id"] is None
    assert aula["youtube_broadcast_id"] == "BROADCAST01"
    # Qualquer aluno vê a aula aberta agendada.
    for aluno in ("aluno-a", "aluno-b"):
        agendadas = (await client.get("/ao-vivo/aluno/agendadas", headers=_h(aluno))).json()["items"]
        assert [a["id"] for a in agendadas] == [aula["id"]]
    token = await client.post(f"/ao-vivo/{aula['id']}/token-relay", headers=_h("admin-1"))
    assert token.status_code == 200
    claims = jwt.decode(token.json()["token"], settings.RELAY_SECRET, algorithms=["HS256"], audience="nexus-relay")
    assert _abrir_destino(claims["dst"], settings.RELAY_SECRET)["streamKey"] == CHAVE_ESCOLA


# ---------------------------------------------------------------------------
# Chat da live no YouTube
# ---------------------------------------------------------------------------

def _msg_yt(yt_id: str, texto: str, autor: str = "Maria") -> dict:
    return {"id": yt_id, "snippet": {"type": "textMessageEvent", "displayMessage": texto,
                                      "publishedAt": "2026-12-26T12:00:00Z"},
            "authorDetails": {"displayName": autor, "profileImageUrl": "https://yt3.ggpht.com/m"}}


async def _no_ar(client, notificacoes_mem) -> dict:
    notificacoes_mem.grupos[f"turma:{TURMA_A}"] = ["u-aluno-a"]
    aula = (await _criar(client)).json()
    assert (await client.post(f"/ao-vivo/{aula['id']}/iniciar", headers=_h("ana"))).status_code == 200
    return aula


@pytest.mark.asyncio
async def test_chat_youtube_traz_mensagens_uma_vez_e_respeita_a_janela(client, repo, google, notificacoes_mem):
    aula = await _no_ar(client, notificacoes_mem)
    url = f"/ao-vivo/{aula['id']}/chat-youtube"
    google.chat_novas = [_msg_yt("m1", "Olá, professor!"), _msg_yt("m2", "Boa noite")]

    res = await client.get(url, headers=_h("aluno-a"))  # aluno da turma lê
    assert res.status_code == 200, res.text
    corpo = res.json()
    assert [m["texto"] for m in corpo["items"]] == ["Olá, professor!", "Boa noite"] and corpo["aviso"] is None
    assert corpo["items"][0]["autor_nome"] == "Maria"

    # Dentro da janela de 10 s ninguém fala com o Google de novo, mas o cursor devolve só o que é novo.
    google.chat_novas = [_msg_yt("m3", "Nova")]
    for quem in ("ana", "aluno-a", "admin-1"):
        assert len(google.feitas("GET", "/youtube/v3/liveChat/messages")) == 1
        assert (await client.get(f"{url}?depois={corpo['ultimo']}", headers=_h(quem))).json()["items"] == []

    # Janela vencida: busca de novo, guarda o token da página e não duplica o que já veio.
    repo.chat_estado[aula["id"]]["sync_em"] -= timedelta(seconds=11)
    google.chat_novas = [_msg_yt("m2", "Boa noite"), _msg_yt("m3", "Nova")]
    novo = (await client.get(f"{url}?depois={corpo['ultimo']}", headers=_h("ana"))).json()
    assert [m["texto"] for m in novo["items"]] == ["Nova"] and novo["ultimo"] > corpo["ultimo"]
    assert len(google.feitas("GET", "/youtube/v3/liveChat/messages")) == 2
    assert google.feitas("GET", "/youtube/v3/liveChat/messages")[1][2].get("pageToken", "").startswith("TOKEN")


@pytest.mark.asyncio
async def test_chat_youtube_so_para_quem_assiste_ou_dirige_a_aula(client, google, notificacoes_mem):
    aula = await _no_ar(client, notificacoes_mem)
    url = f"/ao-vivo/{aula['id']}/chat-youtube"
    assert (await client.get(url, headers=_h("aluno-b"))).status_code == 404   # turma B
    assert (await client.get(url, headers=_h("bruno"))).status_code == 404     # outro professor
    assert (await client.get(url, headers=_h("aluno-a"))).status_code == 200
    assert (await client.get(url, headers=_h("admin-1"))).status_code == 200


@pytest.mark.asyncio
async def test_chat_youtube_aula_fora_do_ar_nao_consulta_o_google(client, google):
    aula = (await _criar(client)).json()  # preparando
    res = await client.get(f"/ao-vivo/{aula['id']}/chat-youtube", headers=_h("ana"))
    assert res.status_code == 200 and res.json()["items"] == []
    assert google.feitas("GET", "/youtube/v3/liveChat/messages") == []


@pytest.mark.asyncio
async def test_chat_youtube_erro_do_google_vira_aviso(client, google, notificacoes_mem):
    aula = await _no_ar(client, notificacoes_mem)
    google.falhas["GET /youtube/v3/liveChat/messages"] = (403, {"error": {"message": "x", "errors": [
        {"reason": "liveChatEnded"}]}})
    res = await client.get(f"/ao-vivo/{aula['id']}/chat-youtube", headers=_h("aluno-a"))
    assert res.status_code == 200
    assert res.json()["items"] == [] and "encerrado" in res.json()["aviso"]


@pytest.mark.asyncio
async def test_professor_posta_no_chat_do_youtube_e_aluno_nao(client, google, notificacoes_mem):
    aula = await _no_ar(client, notificacoes_mem)
    url = f"/ao-vivo/{aula['id']}/chat-youtube"
    assert (await client.post(url, json={"texto": "oi"}, headers=_h("aluno-a"))).status_code == 403
    assert (await client.post(url, json={"texto": "oi"}, headers=_h("bruno"))).status_code == 403

    assert (await client.post(url, json={"texto": "Bem-vindos à aula"}, headers=_h("ana"))).status_code == 204
    enviado = json.loads(google.feitas("POST", "/youtube/v3/liveChat/messages")[0][3])
    assert enviado["snippet"]["liveChatId"] == "CHAT1"
    assert enviado["snippet"]["textMessageDetails"]["messageText"] == "[ana] Bem-vindos à aula"

    longo = await client.post(url, json={"texto": "x" * 201}, headers=_h("ana"))
    assert longo.status_code == 422
    await client.post(f"/ao-vivo/{aula['id']}/encerrar", headers=_h("ana"))
    assert (await client.post(url, json={"texto": "oi"}, headers=_h("ana"))).status_code == 409
