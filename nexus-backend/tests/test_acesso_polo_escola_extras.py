"""Acesso cruzado entre polos e escolas: escolas extras e troca de perfil ativo (X-Perfil-Ativo).

Cenário base: dois polos (A e B), cada um com duas escolas. O coordenador do polo A pode
administrar também uma escola do polo B (escola extra). Estes testes fixam o que ele acessa e
o que continua barrado, e servem de rede de proteção para a futura tabela `usuario_perfis`.
"""
from __future__ import annotations

import uuid

import pytest
import pytest_asyncio
from fastapi.security import HTTPAuthorizationCredentials
from httpx import ASGITransport, AsyncClient

from app.core.security import create_access_token
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.roles import escolher_perfil_ativo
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


# --- Papéis em usuario_perfis: X-Perfil-Ativo escolhe um papel que o usuário possui -----------------

def _papeis(auth, user_id, *linhas):
    """linhas: (perfil_id, polo_id, escola_id, principal)."""
    for perfil_id, polo_id, escola_id, principal in linhas:
        auth.usuario_perfis.append({
            "usuario_id": user_id, "perfil_id": perfil_id, "perfil_nome": _PERFIS[perfil_id]["nome"],
            "perfil_descricao": _PERFIS[perfil_id]["descricao"], "polo_id": polo_id, "escola_id": escola_id,
            "principal": principal,
        })


async def _usuario_ativo(auth, user_id, header):
    token = HTTPAuthorizationCredentials(scheme="Bearer", credentials=create_access_token({"sub": user_id}))
    return await get_current_user(auth_header=token, service=AuthService(repo=auth), x_perfil_ativo=header)


@pytest.mark.asyncio
async def test_papel_de_escola_em_outro_polo_vale_so_para_aquela_escola(client, cenario):
    auth, i = cenario
    _usuario(auth, "coord", "p-polo", polo_id=i["polo_a"])
    _papeis(auth, "coord", ("p-polo", i["polo_a"], None, True), ("p-escola", i["polo_b"], i["b1"], False))
    h = _h("coord", f"escola:{i['b1']}")

    assert await _status(client, f"/escolas/{i['b1']}", h) == 200
    assert await _status(client, f"/escolas/{i['b2']}", h) == 403
    assert await _status(client, f"/escolas/{i['a1']}", h) == 403  # como escola, perde o polo A
    assert await _status(client, "/polos", h) == 403
    assert await _status(client, f"/escolas/{i['a1']}", _h("coord")) == 200  # sem header: continua polo


@pytest.mark.asyncio
async def test_admin_que_assume_papel_de_polo_deixa_de_ver_tudo(client, cenario):
    auth, i = cenario
    _usuario(auth, "chefe", "p-admin")
    _papeis(auth, "chefe", ("p-admin", None, None, True), ("p-polo", i["polo_a"], None, False))

    todos = (await client.get("/polos", headers=_h("chefe"))).json()
    assert todos["total"] == 2
    como_polo = (await client.get("/polos", headers=_h("chefe", f"polo:{i['polo_a']}"))).json()
    assert [p["id"] for p in como_polo["items"]] == [i["polo_a"]]
    assert await _status(client, f"/escolas/{i['b1']}", _h("chefe", f"polo:{i['polo_a']}")) == 403


@pytest.mark.asyncio
@pytest.mark.parametrize("pedido", ["escola", "escola:{b2}", "escola:{a1}", "admin", "professor", "polo:{polo_b}"])
async def test_pedido_ambiguo_ou_de_papel_que_o_usuario_nao_tem_segue_como_principal(client, cenario, pedido):
    auth, i = cenario
    _usuario(auth, "coord", "p-polo", polo_id=i["polo_a"])
    _papeis(auth, "coord", ("p-polo", i["polo_a"], None, True),
            ("p-escola", i["polo_b"], i["b1"], False), ("p-escola", i["polo_b"], str(uuid.uuid4()), False))
    h = _h("coord", pedido.format(**i))

    assert await _status(client, f"/escolas/{i['b2']}", h) == 403
    assert await _status(client, f"/escolas/{i['a1']}", h) == 200  # segue como polo A


@pytest.mark.asyncio
async def test_perfis_disponiveis_marca_o_papel_ativo(cenario):
    auth, i = cenario
    _usuario(auth, "coord", "p-polo", polo_id=i["polo_a"], professor=True)
    _papeis(auth, "coord", ("p-polo", i["polo_a"], None, True), ("p-escola", i["polo_b"], i["b1"], False),
            ("p-professor", None, None, False))

    padrao = await _usuario_ativo(auth, "coord", None)
    assert [(p.nome, p.principal, p.ativo) for p in padrao.perfis_disponiveis] == [
        ("polo", True, True), ("escola", False, False), ("professor", False, False)]
    assert padrao.perfil_principal is None

    escola = await _usuario_ativo(auth, "coord", f"escola:{i['b1']}")
    assert (escola.perfil.nome, escola.perfil_principal) == ("escola", "polo")
    assert (escola.polo_id, escola.escola_id) == (i["polo_b"], i["b1"])
    assert [p.nome for p in escola.perfis_disponiveis if p.ativo] == ["escola"]

    professor = await _usuario_ativo(auth, "coord", "professor")
    assert (professor.perfil.nome, professor.polo_id) == ("professor", i["polo_a"])  # papel sem escopo: mantém o vínculo


@pytest.mark.asyncio
async def test_troca_para_professor_continua_sem_a_linha_em_usuario_perfis(cenario):
    """Cadastro docente novo ainda não grava papel em usuario_perfis: o atalho antigo segue valendo."""
    auth, i = cenario
    _usuario(auth, "coord", "p-polo", polo_id=i["polo_a"], professor=True)
    _papeis(auth, "coord", ("p-polo", i["polo_a"], None, True))

    resposta = await _usuario_ativo(auth, "coord", "professor")
    assert resposta.perfil.nome == "professor" and resposta.perfil_principal == "polo"
    assert not any(p.ativo for p in resposta.perfis_disponiveis)


def _linha(nome, polo=None, escola=None, principal=False):
    return {"perfil_nome": nome, "polo_id": polo, "escola_id": escola, "principal": principal}


@pytest.mark.parametrize(
    ("header", "esperado"),
    [
        ("escola:E1", "E1"), (" ESCOLA:e1 ", "E1"), ("secretario_escola:E1", "E1"),
        ("escola:E9", None), ("escola", None), ("polo", "P1"), ("coordenador_polo", "P1"),
        ("polo:P1", "P1"), ("polo:E1", None), ("admin", None), ("", None), (None, None), (":E1", None),
    ],
)
def test_escolher_perfil_ativo(header, esperado):
    linhas = [_linha("polo", polo="P1", principal=True), _linha("escola", polo="P1", escola="E1"),
              _linha("escola", polo="P1", escola="E2")]
    escolhida = escolher_perfil_ativo(header, linhas)
    assert (escolhida and (escolhida["escola_id"] or escolhida["polo_id"])) == esperado


def test_login_ja_traz_os_perfis_disponiveis_com_o_principal_ativo(cenario):
    auth, i = cenario
    _usuario(auth, "coord", "p-polo", polo_id=i["polo_a"])
    _papeis(auth, "coord", ("p-polo", i["polo_a"], None, True), ("p-escola", i["polo_b"], i["b1"], False))
    auth.usuarios["coord"]["senha_hash"] = "x"

    sessao = AuthService(repo=auth).emitir_sessao(auth.get_user_by_id("coord"))

    assert [(p.nome, p.principal, p.ativo) for p in sessao.usuario.perfis_disponiveis] == [("polo", True, True), ("escola", False, False)]
