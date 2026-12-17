"""Acesso cruzado entre polos e escolas: escolas extras e troca de perfil ativo (X-Perfil-Ativo).

Cenário base: dois polos (A e B), cada um com duas escolas. O coordenador do polo A pode
administrar também uma escola do polo B (escola extra). Estes testes fixam o que ele acessa e
o que continua barrado, e servem de rede de proteção para a futura tabela `usuario_perfis`.
"""
from __future__ import annotations

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.core.security import create_access_token
from app.main import app
from app.modules.auth.repository import InMemoryAuthRepository, set_auth_repository
from app.modules.auth.service import AuthService
from app.modules.polos_escolas.repository import InMemoryPolosEscolasRepository, set_polos_escolas_repository

_PERFIS = {
    "p-admin": {"id": "p-admin", "nome": "admin", "descricao": "Administrador"},
    "p-polo": {"id": "p-polo", "nome": "polo", "descricao": "Gestor de Polo"},
    "p-escola": {"id": "p-escola", "nome": "escola", "descricao": "Gestor de Escola"},
    "p-professor": {"id": "p-professor", "nome": "professor", "descricao": "Professor"},
    "p-aluno": {"id": "p-aluno", "nome": "aluno", "descricao": "Aluno"},
}


@pytest.fixture
def cenario():
    auth_repo = InMemoryAuthRepository()
    auth_repo.perfis = dict(_PERFIS)
    polos_repo = InMemoryPolosEscolasRepository()
    polos_repo.perfis = {v["nome"]: k for k, v in _PERFIS.items()}
    polos_repo.usuarios = auth_repo.usuarios

    polo_a = polos_repo.create_polo({"nome": "Polo A"})
    polo_b = polos_repo.create_polo({"nome": "Polo B"})
    ids = {
        "polo_a": polo_a,
        "polo_b": polo_b,
        "a1": polos_repo.create_escola({"polo_id": polo_a, "nome": "Escola A1"}),
        "a2": polos_repo.create_escola({"polo_id": polo_a, "nome": "Escola A2"}),
        "b1": polos_repo.create_escola({"polo_id": polo_b, "nome": "Escola B1"}),
        "b2": polos_repo.create_escola({"polo_id": polo_b, "nome": "Escola B2"}),
    }
    set_auth_repository(auth_repo)
    set_polos_escolas_repository(polos_repo)
    return auth_repo, ids


@pytest_asyncio.fixture
async def client(cenario):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac


def _usuario(auth_repo, user_id, perfil_id, polo_id=None, escola_id=None, extras=(), professor=False):
    auth_repo.usuarios[user_id] = {
        "id": user_id, "nome": user_id, "sobrenome": "", "email": f"{user_id}@nexus.com.br", "cpf": "",
        "status": "ativo", "perfil_id": perfil_id, "polo_id": polo_id, "escola_id": escola_id,
        "escolas_extras": [{"id": e, "nome": e} for e in extras],
        "possui_cadastro_professor": professor,
    }


def _h(user_id: str, perfil_ativo: str | None = None) -> dict:
    headers = {"Authorization": f"Bearer {create_access_token({'sub': user_id, 'tipo': 'access'})}"}
    if perfil_ativo:
        headers["X-Perfil-Ativo"] = perfil_ativo
    return headers


async def _status(client, caminho, headers) -> int:
    return (await client.get(caminho, headers=headers)).status_code


# --- Coordenador de polo com escola extra (outro polo) -------------------------------------------

@pytest.mark.asyncio
async def test_polo_acessa_escola_extra_e_nao_as_demais_do_outro_polo(client, cenario):
    auth, i = cenario
    _usuario(auth, "coord", "p-polo", polo_id=i["polo_a"], extras=[i["b1"]])
    h = _h("coord")

    assert await _status(client, f"/escolas/{i['a1']}", h) == 200
    assert await _status(client, f"/escolas/{i['a2']}", h) == 200
    assert await _status(client, f"/escolas/{i['b1']}", h) == 200  # a extra
    assert await _status(client, f"/escolas/{i['b2']}", h) == 403  # mesmo polo da extra, não concedida
    assert await _status(client, f"/polos/{i['polo_b']}/escolas", h) == 403  # a extra não dá o polo B


@pytest.mark.asyncio
async def test_polo_sem_extra_nao_acessa_escola_do_outro_polo(client, cenario):
    auth, i = cenario
    _usuario(auth, "coord", "p-polo", polo_id=i["polo_a"])
    assert await _status(client, f"/escolas/{i['b1']}", _h("coord")) == 403


@pytest.mark.asyncio
async def test_extra_nao_amplia_o_acesso_de_perfil_escola(client, cenario):
    """Só o perfil polo aceita escolas extras: num secretário o campo é ignorado."""
    auth, i = cenario
    _usuario(auth, "sec", "p-escola", polo_id=i["polo_a"], escola_id=i["a1"], extras=[i["b1"]])
    h = _h("sec")

    assert await _status(client, f"/escolas/{i['a1']}", h) == 200
    assert await _status(client, f"/escolas/{i['b1']}", h) == 403
    assert await _status(client, f"/escolas/{i['a2']}", h) == 403


@pytest.mark.parametrize(("perfil", "esperado"), [("p-polo", True), ("p-escola", False), ("p-admin", False)])
def test_tambem_escola_so_vale_para_perfil_polo(cenario, perfil, esperado):
    auth, i = cenario
    _usuario(auth, "u", perfil, polo_id=i["polo_a"], extras=[i["b1"]])
    resposta = AuthService(repo=auth)._build_user_response(auth.get_user_by_id("u"), [])
    assert resposta.tambem_escola is esperado


@pytest.mark.asyncio
@pytest.mark.xfail(strict=True, reason="Lacuna conhecida: a listagem de escolas restringe ao polo do coordenador "
                                       "e omite a escola extra de outro polo.")
async def test_listagem_de_escolas_inclui_a_escola_extra(client, cenario):
    auth, i = cenario
    _usuario(auth, "coord", "p-polo", polo_id=i["polo_a"], extras=[i["b1"]])
    itens = (await client.get("/escolas", headers=_h("coord"))).json()["items"]
    assert {e["id"] for e in itens} == {i["a1"], i["a2"], i["b1"]}


# --- Perfil ativo (X-Perfil-Ativo) ----------------------------------------------------------------

@pytest.mark.asyncio
async def test_modo_professor_abre_mao_dos_poderes_de_polo(client, cenario):
    auth, i = cenario
    _usuario(auth, "coord", "p-polo", polo_id=i["polo_a"], extras=[i["b1"]], professor=True)

    assert await _status(client, f"/escolas/{i['a1']}", _h("coord")) == 200
    assert await _status(client, f"/escolas/{i['a1']}", _h("coord", "professor")) == 403
    assert await _status(client, f"/escolas/{i['b1']}", _h("coord", "professor")) == 403


@pytest.mark.asyncio
async def test_header_de_professor_sem_cadastro_docente_e_ignorado(client, cenario):
    auth, i = cenario
    _usuario(auth, "coord", "p-polo", polo_id=i["polo_a"], professor=False)
    assert await _status(client, f"/escolas/{i['a1']}", _h("coord", "professor")) == 200


@pytest.mark.asyncio
@pytest.mark.parametrize("perfil_forjado", ["admin", "escola", "financeiro", "aluno"])
async def test_header_nao_concede_perfil_que_o_usuario_nao_tem(client, cenario, perfil_forjado):
    auth, i = cenario
    _usuario(auth, "coord", "p-polo", polo_id=i["polo_a"], professor=True)
    h = _h("coord", perfil_forjado)

    assert await _status(client, f"/escolas/{i['b1']}", h) == 403
    assert await _status(client, f"/polos/{i['polo_b']}/escolas", h) == 403
    assert await _status(client, "/polos", h) == 200  # segue como polo, restrito ao próprio polo
    itens = (await client.get("/polos", headers=h)).json()["items"]
    assert [p["id"] for p in itens] == [i["polo_a"]]
