"""Ficha do usuário: perfis acumulados (PUT/GET /admin/usuarios/{id}/papeis) e a regra dos exclusivos."""
from __future__ import annotations

import uuid

import pytest

from app.core.security import create_access_token
from app.modules.polos_escolas.repository import InMemoryPolosEscolasRepository, set_polos_escolas_repository

from test_admin import _get_admin_token, client, repos_setup  # noqa: F401


@pytest.fixture
def unidades(repos_setup):
    _, admin_repo = repos_setup
    polos = InMemoryPolosEscolasRepository()
    set_polos_escolas_repository(polos)
    polo_a = polos.create_polo({"nome": "Polo A"})
    polo_b = polos.create_polo({"nome": "Polo B"})
    escola_b = polos.create_escola({"polo_id": polo_b, "nome": "Escola B"})
    # nomes_unidade (ficha) lê os dicionários do repositório do admin
    admin_repo.polos = {polo_a: {"nome": "Polo A"}, polo_b: {"nome": "Polo B"}}
    admin_repo.escolas = {escola_b: {"nome": "Escola B"}}
    return polo_a, polo_b, escola_b


def _usuario(repo, uid, perfil_id, polo_id=None, escola_id=None):
    repo.usuarios[uid] = {"id": uid, "nome": uid, "sobrenome": "", "email": f"{uid}@x.com", "status": "ativo",
                          "perfil_id": perfil_id, "polo_id": polo_id, "escola_id": escola_id}


def _h(user="admin-1") -> dict:
    token = _get_admin_token() if user == "admin-1" else create_access_token({"sub": user})
    return {"Authorization": f"Bearer {token}"}


def _put(client, uid, papeis, headers=None):
    return client.put(f"/admin/usuarios/{uid}/papeis", json={"papeis": papeis}, headers=headers or _h())


def _papeis(resposta):
    return [(p["perfil_nome"], p["polo_id"], p["escola_id"], p["principal"], p["origem"]) for p in resposta.json()["papeis"]]


def _logs(repo):
    return [l for l in repo.logs_auditoria if l["acao"] == "usuario_papeis_atualizados"]


@pytest.mark.asyncio
async def test_polo_acumula_admin_e_escola_de_outro_polo(client, repos_setup, unidades):
    _, repo = repos_setup
    polo_a, polo_b, escola_b = unidades
    _usuario(repo, "u1", "p-polo", polo_id=polo_a)

    resposta = await _put(client, "u1", [{"perfil_nome": "escola", "escola_id": escola_b}, {"perfil_nome": "admin"}])

    assert resposta.status_code == 200, resposta.text
    assert _papeis(resposta) == [
        ("polo", polo_a, None, True, "legado"),
        ("admin", None, None, False, "manual"),
        ("escola", polo_b, escola_b, False, "manual"),  # o polo vem da escola
    ]
    assert _papeis(await client.get("/admin/usuarios/u1/papeis", headers=_h())) == _papeis(resposta)


@pytest.mark.asyncio
@pytest.mark.parametrize("perfil", ["aluno", "financeiro", "logistica", "Financeiro"])
async def test_perfil_exclusivo_nao_pode_ser_acrescentado(client, repos_setup, unidades, perfil):
    _, repo = repos_setup
    _usuario(repo, "u1", "p-polo", polo_id=unidades[0])
    resposta = await _put(client, "u1", [{"perfil_nome": perfil}])
    assert resposta.status_code == 422 and "exclusivo" in resposta.json()["detail"]
    assert _logs(repo) == []


@pytest.mark.asyncio
async def test_usuario_com_perfil_exclusivo_nao_recebe_outros_mas_aceita_lista_vazia(client, repos_setup, unidades):
    _, repo = repos_setup
    _usuario(repo, "aluno-x", "p-aluno")

    recusado = await _put(client, "aluno-x", [{"perfil_nome": "admin"}])
    assert recusado.status_code == 422 and "exclusivo" in recusado.json()["detail"]
    assert (await _put(client, "aluno-x", [])).status_code == 200


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("papel", "codigo"),
    [
        ({"perfil_nome": "professor"}, 422),                       # vem do Corpo Docente
        ({"perfil_nome": "diretor"}, 422),                         # perfil que não acumula
        ({"perfil_nome": "polo"}, 422),                            # polo sem polo_id
        ({"perfil_nome": "polo", "polo_id": "POLO", "escola_id": "ESCOLA"}, 422),  # polo com escola
        ({"perfil_nome": "escola"}, 422),                          # escola sem escola_id
        ({"perfil_nome": "admin", "polo_id": "POLO"}, 422),        # admin não tem escopo
        ({"perfil_nome": "polo", "polo_id": "nao-e-uuid"}, 422),
        ({"perfil_nome": "polo", "polo_id": str(uuid.uuid4())}, 404),   # polo que não existe
        ({"perfil_nome": "escola", "escola_id": str(uuid.uuid4())}, 404),
        ({"perfil_nome": "escola", "polo_id": "POLO_A", "escola_id": "ESCOLA"}, 400),  # escola de outro polo
    ],
)
async def test_papel_invalido_e_recusado_sem_gravar(client, repos_setup, unidades, papel, codigo):
    _, repo = repos_setup
    polo_a, polo_b, escola_b = unidades
    _usuario(repo, "u1", "p-admin")
    troca = {"POLO": polo_b, "ESCOLA": escola_b, "POLO_A": polo_a}
    papel = {k: troca.get(v, v) for k, v in papel.items()}

    resposta = await _put(client, "u1", [papel])

    assert resposta.status_code == codigo, resposta.text
    assert _logs(repo) == []
    assert [p[0] for p in _papeis(await client.get("/admin/usuarios/u1/papeis", headers=_h()))] == ["admin"]


@pytest.mark.asyncio
async def test_repetido_e_igual_ao_principal_nao_duplicam(client, repos_setup, unidades):
    _, repo = repos_setup
    polo_a, polo_b, _ = unidades
    _usuario(repo, "u1", "p-polo", polo_id=polo_a)

    resposta = await _put(client, "u1", [{"perfil_nome": "polo", "polo_id": polo_a},   # é o principal
                                         {"perfil_nome": "polo", "polo_id": polo_b}, {"perfil_nome": "coordenador_polo", "polo_id": polo_b}])

    assert [(p[0], p[1], p[4]) for p in _papeis(resposta)] == [("polo", polo_a, "legado"), ("polo", polo_b, "manual")]


@pytest.mark.asyncio
async def test_put_substitui_audita_e_nao_audita_quando_nada_muda(client, repos_setup, unidades):
    _, repo = repos_setup
    polo_a, polo_b, _ = unidades
    _usuario(repo, "u1", "p-admin")

    await _put(client, "u1", [{"perfil_nome": "polo", "polo_id": polo_a}])
    await _put(client, "u1", [{"perfil_nome": "polo", "polo_id": polo_a}])   # igual: sem novo log
    assert len(_logs(repo)) == 1

    trocado = await _put(client, "u1", [{"perfil_nome": "polo", "polo_id": polo_b}])
    assert [(p[0], p[1]) for p in _papeis(trocado) if p[4] == "manual"] == [("polo", polo_b)]
    removido = await _put(client, "u1", [])
    assert [p[0] for p in _papeis(removido)] == ["admin"]

    logs = _logs(repo)
    assert len(logs) == 3
    assert logs[-1]["dados_antes"]["papeis"] == [{"perfil": "polo", "polo_id": polo_b, "escola_id": None}]
    assert logs[-1]["dados_depois"]["papeis"] == []


@pytest.mark.asyncio
async def test_so_admin_gerencia_papeis_e_usuario_inexistente_da_404(client, repos_setup, unidades):
    assert (await _put(client, "admin-1", [], headers=_h("prof-1"))).status_code == 403
    assert (await client.get("/admin/usuarios/admin-1/papeis", headers=_h("prof-1"))).status_code == 403
    assert (await _put(client, "nao-existe", [])).status_code == 404
