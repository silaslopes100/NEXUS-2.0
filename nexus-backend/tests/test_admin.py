"""Testes automatizados completos do módulo administrativo do NEXUS 2.0."""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.core.security import create_access_token, hash_password
from app.main import app
from app.modules.admin.repository import (
    InMemoryAdminRepository,
    PostgresAdminRepository,
    set_admin_repository,
)
from app.modules.admin.service import AdminService
from app.modules.auth.repository import InMemoryAuthRepository, set_auth_repository


@pytest.fixture
def repos_setup():
    auth_repo = InMemoryAuthRepository()
    admin_repo = InMemoryAdminRepository()

    # Cria usuário Admin
    admin_hash = hash_password("admin123")
    admin_repo.usuarios["admin-1"] = {
        "id": "admin-1",
        "nome": "Super",
        "sobrenome": "Admin",
        "email": "admin@nexus.com.br",
        "cpf": "11144477735",
        "senha_hash": admin_hash,
        "senha_algoritmo": "argon2id",
        "status": "ativo",
        "perfil_id": "p-admin",
        "polo_id": None,
        "escola_id": None,
        "telefone": "11999999999",
        "celular": "11988888888",
        "foto_url": None,
        "ultimo_login_em": None,
        "criado_em": datetime.now(timezone.utc),
        "atualizado_em": datetime.now(timezone.utc),
    }
    # Espelha no auth repo para permitir validação do JWT
    auth_repo.usuarios["admin-1"] = admin_repo.usuarios["admin-1"].copy()

    # Cria usuário Professor (não admin)
    prof_hash = hash_password("prof123")
    admin_repo.usuarios["prof-1"] = {
        "id": "prof-1",
        "nome": "Professor",
        "sobrenome": "Silva",
        "email": "prof@nexus.com.br",
        "cpf": "22233344405",
        "senha_hash": prof_hash,
        "senha_algoritmo": "argon2id",
        "status": "ativo",
        "perfil_id": "p-prof",
        "polo_id": None,
        "escola_id": None,
        "telefone": None,
        "celular": None,
        "foto_url": None,
        "ultimo_login_em": None,
        "criado_em": datetime.now(timezone.utc),
        "atualizado_em": datetime.now(timezone.utc),
    }
    auth_repo.usuarios["prof-1"] = admin_repo.usuarios["prof-1"].copy()

    # Popula dados de ETL e Configurações iniciais
    admin_repo.configuracoes["sistema.nome"] = {
        "id": "cfg-1",
        "chave": "sistema.nome",
        "valor": "NEXUS 2.0",
        "criado_em": datetime.now(timezone.utc),
        "atualizado_em": datetime.now(timezone.utc),
    }

    admin_repo.etl_sync_runs.append({
        "id": 1,
        "modo": "full",
        "iniciado_em": datetime.now(timezone.utc) - timedelta(hours=2),
        "finalizado_em": datetime.now(timezone.utc) - timedelta(hours=1),
        "total_lido": 25000,
        "total_inserido": 24980,
        "total_atualizado": 20,
        "total_erro": 0,
        "status": "sucesso",
        "duracao_segundos": 3600.0,
        "total_erros_detalhados": 0,
    })

    admin_repo.etl_sync_runs.append({
        "id": 2,
        "modo": "incremental",
        "iniciado_em": datetime.now(timezone.utc) - timedelta(minutes=30),
        "finalizado_em": datetime.now(timezone.utc) - timedelta(minutes=25),
        "total_lido": 150,
        "total_inserido": 148,
        "total_atualizado": 1,
        "total_erro": 1,
        "status": "sucesso_com_avisos",
        "duracao_segundos": 300.0,
        "total_erros_detalhados": 1,
    })

    admin_repo.etl_erros.append({
        "id": 101,
        "execucao_id": 2,
        "tabela_origem": "users",
        "id_origem": "999",
        "erro": "E-mail duplicado ignorado",
        "linha_raw": {"id": 999, "email": "dup@nexus.com.br"},
        "criado_em": datetime.now(timezone.utc),
    })

    set_auth_repository(auth_repo)
    set_admin_repository(admin_repo)
    return auth_repo, admin_repo


@pytest_asyncio.fixture
async def client(repos_setup):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


def _get_admin_token() -> str:
    return create_access_token({
        "sub": "admin-1",
        "email": "admin@nexus.com.br",
        "perfil": "admin",
        "permissoes": [],
    })


def _get_prof_token() -> str:
    return create_access_token({
        "sub": "prof-1",
        "email": "prof@nexus.com.br",
        "perfil": "professor",
        "permissoes": [],
    })


# ==========================================
# 1. Controle de Acesso ao Módulo Admin
# ==========================================

@pytest.mark.asyncio
async def test_admin_access_unauthorized_sem_token(client: AsyncClient):
    res = await client.get("/admin/usuarios")
    assert res.status_code == 401
    assert "não informado" in res.json()["detail"]


@pytest.mark.asyncio
async def test_admin_access_forbidden_para_nao_admin(client: AsyncClient):
    prof_token = _get_prof_token()
    res = await client.get("/admin/usuarios", headers={"Authorization": f"Bearer {prof_token}"})
    assert res.status_code == 403
    assert "apenas administradores" in res.json()["detail"]


@pytest.mark.asyncio
async def test_dashboard_metrics_retornam_dados_do_repositorio(client: AsyncClient, repos_setup):
    _, admin_repo = repos_setup
    admin_repo.dashboard_metrics.update({
        "alunos_ativos": 125,
        "matriculas_total": 240,
        "polos_ativos": 8,
        "escolas_ativas": 15,
        "professores_ativos": 12,
        "certificados_emitidos": 4,
        "licencas_em_estoque": 30,
    })

    res = await client.get(
        "/admin/dashboard/metrics",
        headers={"Authorization": f"Bearer {_get_admin_token()}"},
    )

    assert res.status_code == 200
    assert res.json() == {
        "alunos_ativos": 125,
        "matriculas_total": 240,
        "polos_ativos": 8,
        "escolas_ativas": 15,
        "professores_ativos": 12,
        "certificados_emitidos": 4,
        "licencas_em_estoque": 30,
    }


# ---------- Dashboard Executiva ----------

def test_resolver_periodo_prioriza_datas_depois_mes_semestre_ano_e_padrao_30_dias():
    from datetime import date
    from app.modules.admin.service import periodo_anterior, resolver_periodo
    from app.modules.financeiro.schemas import FiltrosPeriodo

    hoje = date(2026, 11, 25)
    assert resolver_periodo(FiltrosPeriodo(), hoje) == (date(2026, 10, 27), hoje)
    assert resolver_periodo(FiltrosPeriodo(data_inicio=date(2026, 1, 5), data_fim=date(2026, 1, 9)), hoje) == (
        date(2026, 1, 5), date(2026, 1, 9))
    assert resolver_periodo(FiltrosPeriodo(ano=2024, mes=2), hoje) == (date(2024, 2, 1), date(2024, 2, 29))
    assert resolver_periodo(FiltrosPeriodo(mes=12), hoje) == (date(2026, 12, 1), date(2026, 12, 31))
    assert resolver_periodo(FiltrosPeriodo(ano=2025, semestre=2), hoje) == (date(2025, 7, 1), date(2025, 12, 31))
    assert resolver_periodo(FiltrosPeriodo(ano=2025), hoje) == (date(2025, 1, 1), date(2025, 12, 31))
    # Período anterior: mesma duração, encostado no início do atual.
    assert periodo_anterior(date(2026, 11, 1), date(2026, 11, 10)) == (date(2026, 10, 22), date(2026, 10, 31))


@pytest.mark.asyncio
async def test_dashboard_executivo_compara_com_periodo_anterior(client: AsyncClient, repos_setup):
    _, admin_repo = repos_setup
    admin_repo.alunos.update({
        "al-1": {"id": "al-1", "polo_id": "polo-a", "criado_em": "2026-11-03T08:00:00"},
        "al-2": {"id": "al-2", "polo_id": "polo-b", "criado_em": "2026-10-30T08:00:00"},
        # Carga migrada do legado não conta como aluno novo.
        "al-3": {"id": "al-3", "polo_id": "polo-a", "criado_em": "2026-11-04T08:00:00", "legacy_id": 77},
    })
    # Período: 01-10/11/2026; anterior: 22-31/10/2026.
    admin_repo.matriculas_ead.extend([
        {"aluno_id": "al-1", "data_matricula": "2026-11-02T10:00:00"},
        {"aluno_id": "al-2", "data_matricula": "2026-11-05T10:00:00"},
        {"aluno_id": "al-1", "data_matricula": "2026-11-09T10:00:00"},
        {"aluno_id": "al-1", "data_matricula": "2026-10-25T10:00:00"},
        {"aluno_id": "al-2", "data_matricula": "2026-10-28T10:00:00"},
        {"aluno_id": "al-1", "data_matricula": "2026-09-01T10:00:00"},  # fora dos dois períodos
    ])
    admin_repo.desistencias.append({"aluno_id": "al-2", "data_marcacao": "2026-11-03"})
    admin_repo.presencas.extend([
        {"aluno_id": "al-1", "data_aula": "2026-11-04", "presente": True},
        {"aluno_id": "al-1", "data_aula": "2026-11-04", "presente": True},
        {"aluno_id": "al-2", "data_aula": "2026-11-04", "presente": True},
        {"aluno_id": "al-2", "data_aula": "2026-11-04", "presente": False},
    ])
    admin_repo.certificados.append({"aluno_id": "al-1", "emitido_em": "2026-11-08T12:00:00"})
    admin_repo.licencas_movimentacoes.extend([
        {"tipo": "venda_aluno", "quantidade": 20, "criado_em": "2026-11-06", "polo_id": "polo-a"},
        {"tipo": "distribuicao_polo_escola", "quantidade": 99, "criado_em": "2026-11-06", "polo_id": "polo-a"},
        {"tipo": "venda_aluno", "quantidade": 10, "criado_em": "2026-10-23", "polo_id": "polo-a"},
    ])
    admin_repo.dashboard_foto.update({
        "alunos_ativos": 2, "estoque_disponivel": 100, "transferencias_pendentes": 3,
        "pedidos_aguardando_envio": 4, "cobrancas_vencidas_qtd": 2, "cobrancas_vencidas_valor": 90.5,
        "estagios_em_analise": 1, "solicitacoes_unidade_pendentes": 5,
    })

    res = await client.get(
        "/admin/dashboard/executivo",
        params={"data_inicio": "2026-11-01", "data_fim": "2026-11-10"},
        headers={"Authorization": f"Bearer {_get_admin_token()}"},
    )

    assert res.status_code == 200, res.text
    body = res.json()
    assert body["periodo"] == {"inicio": "2026-11-01", "fim": "2026-11-10"}
    assert body["periodo_anterior"] == {"inicio": "2026-10-22", "fim": "2026-10-31"}
    c = body["crescimento"]
    assert (c["novas_matriculas"], c["novas_matriculas_anterior"], c["variacao_matriculas_pct"]) == (3, 2, 50.0)
    assert (c["novos_alunos"], c["novos_alunos_anterior"], c["variacao_novos_alunos_pct"]) == (1, 1, 0.0)
    assert c["desistencias"] == 1 and c["alunos_ativos"] == 2
    assert len(c["serie_12m"]) == 12
    assert c["serie_12m"][-1] == {"mes": "2026-11", "novos_alunos": 1, "matriculas": 3, "desistencias": 1}
    assert c["serie_12m"][-2]["mes"] == "2026-10" and c["serie_12m"][-2]["matriculas"] == 2
    a = body["academico"]
    assert a["presenca_media_pct"] == 75.0 and a["presenca_media_anterior_pct"] is None
    assert a["registros_presenca"] == 4 and a["certificados_periodo"] == 1
    # 20 licenças em 10 dias = 2/dia -> 100 em estoque duram 50 dias.
    assert body["licencas"] == {
        "estoque_disponivel": 100, "consumo_periodo": 20, "consumo_anterior": 10,
        "variacao_consumo_pct": 100.0, "cobertura_dias": 50,
    }
    assert body["pendencias"]["cobrancas_vencidas_valor"] == 90.5
    assert body["pendencias"]["transferencias_pendentes"] == 3

    # Filtro de Polo aplicado pela lotação do aluno.
    res_polo = await client.get(
        "/admin/dashboard/executivo",
        params={"data_inicio": "2026-11-01", "data_fim": "2026-11-10", "polo_id": "polo-b"},
        headers={"Authorization": f"Bearer {_get_admin_token()}"},
    )
    assert res_polo.json()["crescimento"]["novas_matriculas"] == 1
    assert res_polo.json()["licencas"]["cobertura_dias"] is None  # sem consumo no polo-b


@pytest.mark.asyncio
async def test_dashboard_executivo_restrito_a_admin_e_valida_intervalo(client: AsyncClient):
    res = await client.get("/admin/dashboard/executivo", headers={"Authorization": f"Bearer {_get_prof_token()}"})
    assert res.status_code == 403
    res = await client.get(
        "/admin/dashboard/executivo",
        params={"data_inicio": "2026-11-10", "data_fim": "2026-11-01"},
        headers={"Authorization": f"Bearer {_get_admin_token()}"},
    )
    assert res.status_code == 422


@pytest.mark.asyncio
async def test_ranking_polos_ordena_pelo_criterio_e_exporta_pdf(client: AsyncClient, repos_setup):
    _, admin_repo = repos_setup
    admin_repo.ranking_polos_rows.extend([
        {"polo_id": "p1", "polo_nome": "Polo Alfa", "alunos_ativos": 10, "escolas_ativas": 1,
         "novas_licencas": 5, "receita_paga": 500, "presencas_total": 10, "presencas_positivas": 9, "compras_polo": 5},
        {"polo_id": "p2", "polo_nome": "Polo Beta", "alunos_ativos": 30, "escolas_ativas": 2,
         "novas_licencas": 12, "receita_paga": 300, "presencas_total": 0, "presencas_positivas": 0, "compras_polo": 12},
    ])
    headers = {"Authorization": f"Bearer {_get_admin_token()}"}

    res = await client.get("/admin/dashboard/ranking-polos", params={"ordenar_por": "novas_licencas"}, headers=headers)
    assert res.status_code == 200
    itens = res.json()["items"]
    assert [(i["posicao"], i["polo_nome"]) for i in itens] == [(1, "Polo Beta"), (2, "Polo Alfa")]
    assert itens[1]["presenca_pct"] == 90.0 and itens[0]["presenca_pct"] is None

    # Padrão: índice de desempenho (pesos 40/30/30). Alfa: 90% de presença + 5/12 das compras; Beta: só compras.
    res = await client.get("/admin/dashboard/ranking-polos", headers=headers)
    corpo = res.json()
    assert corpo["ordenar_por"] == "indice"
    assert [i["polo_nome"] for i in corpo["items"]] == ["Polo Alfa", "Polo Beta"]
    assert corpo["items"][1]["compras_pct"] == 100.0 and corpo["items"][1]["indice"] == 30.0

    res = await client.get("/admin/dashboard/ranking-polos", params={"ordenar_por": "receita_paga"}, headers=headers)
    assert [i["polo_nome"] for i in res.json()["items"]] == ["Polo Alfa", "Polo Beta"]

    res = await client.get("/admin/dashboard/ranking-polos", params={"ordenar_por": "invalido"}, headers=headers)
    assert res.status_code == 422

    res = await client.get("/admin/dashboard/ranking-polos/exportar", params={"formato": "pdf"}, headers=headers)
    assert res.status_code == 200
    assert res.headers["content-type"] == "application/pdf"
    assert res.content.startswith(b"%PDF")


@pytest.mark.asyncio
async def test_listagens_de_matriculas_e_certificados_filtram_e_paginam(client: AsyncClient, repos_setup):
    _, admin_repo = repos_setup
    admin_repo.matriculas_ead.extend([
        {"id": f"m{i}", "aluno_id": f"al{i}", "aluno_nome": f"Aluno {i}",
         "data_matricula": f"2026-03-{i + 10}T09:00:00"}
        for i in range(5)
    ])
    admin_repo.matriculas_ead.append(
        {"id": "m-old", "aluno_id": "al-x", "aluno_nome": "Antigo", "data_matricula": "2025-03-01T09:00:00"}
    )
    admin_repo.certificados.extend([
        {"id": "c1", "aluno_id": "al1", "aluno_nome": "Aluno 1", "emitido_em": "2026-05-02T10:00:00"},
        {"id": "c2", "aluno_id": "al2", "aluno_nome": "Aluno 2", "emitido_em": None},  # não emitido
    ])
    headers = {"Authorization": f"Bearer {_get_admin_token()}"}

    res = await client.get("/admin/dashboard/matriculas", params={"ano": 2026, "limit": 2}, headers=headers)
    assert res.status_code == 200
    body = res.json()
    assert body["total"] == 5 and [i["id"] for i in body["items"]] == ["m4", "m3"]  # mais recentes primeiro

    res = await client.get("/admin/dashboard/matriculas", params={"q": "antigo"}, headers=headers)
    assert [i["id"] for i in res.json()["items"]] == ["m-old"]

    res = await client.get("/admin/dashboard/certificados", headers=headers)
    assert res.json()["total"] == 1 and res.json()["items"][0]["aluno_nome"] == "Aluno 1"


# ==========================================
# 2. CRUD Completo de Usuários Internos / Staff
# ==========================================

@pytest.mark.asyncio
async def test_create_usuario_secretaria_com_permissoes(client: AsyncClient, repos_setup):
    _, admin_repo = repos_setup
    admin_token = _get_admin_token()

    payload = {
        "nome": "Fernanda",
        "sobrenome": "Secretaria",
        "email": "fernanda.sec@nexus.com.br",
        "cpf": "33344455508",
        "senha": "senhaSegura123",
        "perfil_nome": "admin",
        "status": "ativo",
        "permissoes": [
            "p_cadastro",
            "p_edicao",
            "p_matriculas",
            "p_academico",
            "p_chat",
        ],
    }

    res = await client.post(
        "/admin/usuarios",
        json=payload,
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert res.status_code == 201
    data = res.json()
    assert data["nome"] == "Fernanda"
    assert data["email"] == "fernanda.sec@nexus.com.br"
    assert data["perfil_nome"] == "admin"
    assert "p_cadastro" in data["permissoes"]
    assert "p_matriculas" in data["permissoes"]
    assert len(data["permissoes"]) == 5

    # Valida auditoria gravada
    audit = [l for l in admin_repo.logs_auditoria if l["acao"] == "usuario_criado"]
    assert len(audit) == 1
    assert audit[0]["usuario_id"] == "admin-1"
    assert audit[0]["entidade"] == "usuarios"
    assert audit[0]["dados_depois"]["email"] == "fernanda.sec@nexus.com.br"


@pytest.mark.asyncio
async def test_list_and_get_usuarios_com_filtros(client: AsyncClient, repos_setup):
    admin_token = _get_admin_token()

    # Listagem geral
    res = await client.get("/admin/usuarios", headers={"Authorization": f"Bearer {admin_token}"})
    assert res.status_code == 200
    data = res.json()
    assert data["total"] >= 2
    assert len(data["items"]) >= 2

    # Filtro por busca (query)
    res_search = await client.get("/admin/usuarios?q=Super", headers={"Authorization": f"Bearer {admin_token}"})
    assert res_search.status_code == 200
    assert res_search.json()["total"] == 1
    assert res_search.json()["items"][0]["nome"] == "Super"

    # Filtro por perfil
    res_prof = await client.get("/admin/usuarios?perfil=professor", headers={"Authorization": f"Bearer {admin_token}"})
    assert res_prof.status_code == 200
    assert res_prof.json()["total"] == 1
    assert res_prof.json()["items"][0]["email"] == "prof@nexus.com.br"

    # Detalhes por ID
    res_get = await client.get("/admin/usuarios/admin-1", headers={"Authorization": f"Bearer {admin_token}"})
    assert res_get.status_code == 200
    assert res_get.json()["id"] == "admin-1"


@pytest.mark.asyncio
async def test_update_usuario_e_permissoes(client: AsyncClient, repos_setup):
    _, admin_repo = repos_setup
    admin_token = _get_admin_token()

    # Atualiza dados cadastrais
    update_res = await client.put(
        "/admin/usuarios/prof-1",
        json={"nome": "Professor Atualizado", "telefone": "11977776666"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert update_res.status_code == 200
    assert update_res.json()["nome"] == "Professor Atualizado"

    # Atualiza permissões granulares especificamente
    perm_res = await client.put(
        "/admin/usuarios/prof-1/permissoes",
        json={"permissoes": ["p_academico", "p_chat", "p_ranking"]},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert perm_res.status_code == 200
    assert set(perm_res.json()["permissoes"]) == {"p_academico", "p_chat", "p_ranking"}

    # Valida registros de auditoria com dados_antes e dados_depois
    audit_perms = [l for l in admin_repo.logs_auditoria if l["acao"] == "usuario_permissoes_atualizadas"]
    assert len(audit_perms) >= 1
    assert "p_ranking" in audit_perms[-1]["dados_depois"]["permissoes"]


@pytest.mark.asyncio
async def test_reset_senha_administrativo(client: AsyncClient, repos_setup):
    _, admin_repo = repos_setup
    admin_token = _get_admin_token()

    res = await client.post(
        "/admin/usuarios/prof-1/reset-senha",
        json={"nova_senha": "novaSenhaAdmin2026"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert res.status_code == 200
    assert "redefinida com sucesso" in res.json()["message"]

    # Valida que hash foi atualizado em Argon2id
    prof = admin_repo.usuarios["prof-1"]
    assert prof["senha_hash"].startswith("$argon2id$")

    audit = [l for l in admin_repo.logs_auditoria if l["acao"] == "senha_alterada_admin"]
    assert len(audit) == 1


@pytest.mark.asyncio
async def test_delete_usuario_e_prevencao_auto_exclusao(client: AsyncClient, repos_setup):
    admin_token = _get_admin_token()

    # Tentativa de auto-exclusão do admin logado -> 400 Bad Request
    self_del = await client.delete("/admin/usuarios/admin-1", headers={"Authorization": f"Bearer {admin_token}"})
    assert self_del.status_code == 400
    assert "Não é permitido excluir o próprio usuário" in self_del.json()["detail"]

    # Exclusão de outro usuário -> 200
    del_res = await client.delete("/admin/usuarios/prof-1", headers={"Authorization": f"Bearer {admin_token}"})
    assert del_res.status_code == 200
    assert "excluído com sucesso" in del_res.json()["message"]


# ==========================================
# 3. Perfis e Permissões do Sistema
# ==========================================

@pytest.mark.asyncio
async def test_list_perfis_e_permissoes(client: AsyncClient):
    admin_token = _get_admin_token()

    perfis_res = await client.get("/admin/perfis", headers={"Authorization": f"Bearer {admin_token}"})
    assert perfis_res.status_code == 200
    nomes_perfis = [p["nome"] for p in perfis_res.json()]
    assert "admin" in nomes_perfis
    assert "polo" in nomes_perfis

    perm_res = await client.get("/admin/permissoes", headers={"Authorization": f"Bearer {admin_token}"})
    assert perm_res.status_code == 200
    chaves_perms = [p["chave"] for p in perm_res.json()]
    assert "p_cadastro" in chaves_perms
    assert "p_vendas" in chaves_perms


# ==========================================
# 4. Logs de Auditoria
# ==========================================

@pytest.mark.asyncio
async def test_list_logs_auditoria_com_filtros(client: AsyncClient, repos_setup):
    _, admin_repo = repos_setup
    admin_token = _get_admin_token()

    # Registra alguns logs manuais
    admin_repo.record_audit_log(
        usuario_id="admin-1",
        acao="teste_auditoria_filtro",
        entidade="configuracoes",
        dados_antes={"param": 1},
        dados_depois={"param": 2},
    )

    res = await client.get("/admin/logs-auditoria", headers={"Authorization": f"Bearer {admin_token}"})
    assert res.status_code == 200
    data = res.json()
    assert data["total"] >= 1
    assert len(data["items"]) >= 1

    # Filtro por entidade
    res_ent = await client.get("/admin/logs-auditoria?entidade=configuracoes", headers={"Authorization": f"Bearer {admin_token}"})
    assert res_ent.status_code == 200
    assert res_ent.json()["total"] >= 1


# ==========================================
# 5. Configurações Gerais do Sistema
# ==========================================

@pytest.mark.asyncio
async def test_configuracoes_get_and_put(client: AsyncClient, repos_setup):
    _, admin_repo = repos_setup
    admin_token = _get_admin_token()

    # Lista todas as configurações
    list_res = await client.get("/admin/configuracoes", headers={"Authorization": f"Bearer {admin_token}"})
    assert list_res.status_code == 200
    assert any(c["chave"] == "sistema.nome" for c in list_res.json())

    # Atualiza configuração específica via PUT /admin/configuracoes/{chave}
    put_res = await client.put(
        "/admin/configuracoes/sistema.manutencao",
        json={"valor": {"ativo": False, "motivo": ""}},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert put_res.status_code == 200
    assert put_res.json()["chave"] == "sistema.manutencao"
    assert put_res.json()["valor"] == {"ativo": False, "motivo": ""}

    # Obtém a configuração atualizada
    get_res = await client.get("/admin/configuracoes/sistema.manutencao", headers={"Authorization": f"Bearer {admin_token}"})
    assert get_res.status_code == 200
    assert get_res.json()["valor"]["ativo"] is False

    # Valida auditoria
    audit = [l for l in admin_repo.logs_auditoria if l["acao"] == "configuracao_atualizada"]
    assert len(audit) >= 1
    assert audit[-1]["dados_depois"]["chave"] == "sistema.manutencao"


# ==========================================
# 6. Monitoramento de Execuções do ETL
# ==========================================

@pytest.mark.asyncio
async def test_etl_execucoes_e_erros(client: AsyncClient):
    admin_token = _get_admin_token()

    # Lista execuções
    runs_res = await client.get("/admin/etl/execucoes", headers={"Authorization": f"Bearer {admin_token}"})
    assert runs_res.status_code == 200
    data = runs_res.json()
    assert data["total"] == 2
    assert data["items"][0]["modo"] in ["full", "incremental"]
    assert data["taxa_sucesso_geral"] is not None

    # Detalhes de erros da execução 2
    err_res = await client.get("/admin/etl/execucoes/2/erros", headers={"Authorization": f"Bearer {admin_token}"})
    assert err_res.status_code == 200
    erros = err_res.json()
    assert len(erros) == 1
    assert erros[0]["tabela_origem"] == "users"
    assert "E-mail duplicado" in erros[0]["erro"]


# ==========================================
# 7. Ficha Cadastral & Métricas de Usuário
# ==========================================

def _seed_aluno_com_dados(admin_repo):
    """Cria um usuário aluno com vínculo e dados acadêmicos de exemplo."""
    from datetime import date

    admin_repo.polos["polo-1"] = {"id": "polo-1", "nome": "Polo Centro", "status": "ativo"}
    admin_repo.escolas["esc-1"] = {"id": "esc-1", "polo_id": "polo-1", "nome": "Escola Modelo", "status": "ativo"}

    admin_repo.usuarios["aluno-1"] = {
        "id": "aluno-1",
        "nome": "Maria",
        "sobrenome": "Aluna",
        "email": "maria@nexus.com.br",
        "cpf": "55566677720",
        "senha_hash": "x",
        "senha_algoritmo": "argon2id",
        "status": "ativo",
        "perfil_id": "p-aluno",
        "polo_id": "polo-1",
        "escola_id": "esc-1",
        "telefone": None,
        "celular": "11911112222",
        "foto_url": None,
        "ultimo_login_em": None,
        "criado_em": datetime.now(timezone.utc),
        "atualizado_em": datetime.now(timezone.utc),
    }
    admin_repo.alunos["al-1"] = {
        "id": "al-1",
        "usuario_id": "aluno-1",
        "polo_id": "polo-1",
        "escola_id": "esc-1",
        "modalidade": "polo",
        "numero_matricula": "20240001",
        "data_nascimento": date(2000, 5, 20),
        "status": "ativo",
    }
    admin_repo.notas.extend([
        {"aluno_id": "al-1", "valor": 8.5},
        {"aluno_id": "al-1", "valor": 7.0},
    ])
    admin_repo.presencas.extend([
        {"aluno_id": "al-1", "presente": True},
        {"aluno_id": "al-1", "presente": True},
        {"aluno_id": "al-1", "presente": False},
    ])
    admin_repo.matriculas_ead.append({"aluno_id": "al-1", "curso_id": "c-1"})
    admin_repo.certificados.append({"aluno_id": "al-1", "curso_id": "c-1"})
    return admin_repo


@pytest.mark.asyncio
async def test_usuario_ficha_sem_vinculos(client: AsyncClient):
    admin_token = _get_admin_token()
    res = await client.get("/admin/usuarios/admin-1/ficha", headers={"Authorization": f"Bearer {admin_token}"})
    assert res.status_code == 200
    data = res.json()
    assert data["id"] == "admin-1"
    assert data["nome"] == "Super"
    assert data["aluno"] is None
    assert data["professor"] is None
    assert data["polo_nome"] is None
    assert data["escola_nome"] is None


@pytest.mark.asyncio
async def test_usuario_ficha_404(client: AsyncClient):
    admin_token = _get_admin_token()
    res = await client.get("/admin/usuarios/nao-existe/ficha", headers={"Authorization": f"Bearer {admin_token}"})
    assert res.status_code == 404


@pytest.mark.asyncio
async def test_usuario_ficha_com_vinculo_aluno(client: AsyncClient, repos_setup):
    _, admin_repo = repos_setup
    _seed_aluno_com_dados(admin_repo)
    admin_token = _get_admin_token()

    res = await client.get("/admin/usuarios/aluno-1/ficha", headers={"Authorization": f"Bearer {admin_token}"})
    assert res.status_code == 200
    data = res.json()
    assert data["polo_nome"] == "Polo Centro"
    assert data["escola_nome"] == "Escola Modelo"
    assert data["aluno"] is not None
    assert data["aluno"]["id"] == "al-1"
    assert data["aluno"]["numero_matricula"] == "20240001"
    assert data["aluno"]["modalidade"] == "polo"
    assert data["aluno"]["data_nascimento"] == "2000-05-20"
    assert data["professor"] is None


@pytest.mark.asyncio
async def test_usuario_resumo_metricas_aluno(client: AsyncClient, repos_setup):
    _, admin_repo = repos_setup
    _seed_aluno_com_dados(admin_repo)
    admin_token = _get_admin_token()

    res = await client.get("/admin/usuarios/aluno-1/resumo", headers={"Authorization": f"Bearer {admin_token}"})
    assert res.status_code == 200
    data = res.json()
    assert data["usuario_id"] == "aluno-1"

    aluno = data["aluno"]
    assert aluno is not None
    assert aluno["matriculas_total"] == 1
    assert aluno["total_notas"] == 2
    assert aluno["media_notas"] == 7.75
    assert aluno["total_presencas"] == 3
    assert aluno["presencas_positivas"] == 2
    assert aluno["percentual_presenca"] == 66.7
    assert aluno["certificados_total"] == 1

    assert aluno["turmas_total"] == 0
    # O resumo da unidade (números do polo inteiro) só aparece para perfis polo/escola.
    assert data["unidade"] is None

    assert data["consolidado"]["status"] == "ativo"
    assert data["consolidado"]["perfil_nome"] == "aluno"


@pytest.mark.asyncio
async def test_usuario_ficha_e_resumo_professor(client: AsyncClient, repos_setup):
    _, admin_repo = repos_setup
    admin_repo.professores["prof-db-1"] = {
        "id": "prof-db-1",
        "usuario_id": "prof-1",
        "polo_id": None,
        "escola_id": None,
        "materias": ["Matemática", "Física"],
        "data_inicio": None,
        "quantidade_aulas": 40,
        "horas_totais": 60.0,
        "valor_hora_aula": 85.5,
        "status": "ativo",
    }
    admin_repo.aulas.extend([
        {"professor_id": "prof-db-1", "polo_id": None},
        {"professor_id": "prof-db-1", "polo_id": None},
        {"professor_id": "outro", "polo_id": None},
    ])
    admin_token = _get_admin_token()

    ficha_res = await client.get("/admin/usuarios/prof-1/ficha", headers={"Authorization": f"Bearer {admin_token}"})
    assert ficha_res.status_code == 200
    ficha = ficha_res.json()
    assert ficha["professor"] is not None
    assert ficha["professor"]["materias"] == ["Matemática", "Física"]
    assert ficha["professor"]["quantidade_aulas"] == 40
    assert ficha["aluno"] is None

    resumo_res = await client.get("/admin/usuarios/prof-1/resumo", headers={"Authorization": f"Bearer {admin_token}"})
    assert resumo_res.status_code == 200
    resumo = resumo_res.json()
    assert resumo["professor"] is not None
    assert resumo["professor"]["aulas_registradas"] == 2
    assert resumo["professor"]["treinamentos_total"] == 0
    assert resumo["aluno"] is None
    assert resumo["unidade"] is None


@pytest.mark.asyncio
async def test_list_usuarios_exibe_polo_nome_e_escola_nome(client: AsyncClient, repos_setup):
    _, admin_repo = repos_setup
    _seed_aluno_com_dados(admin_repo)
    admin_token = _get_admin_token()

    res = await client.get("/admin/usuarios?q=maria", headers={"Authorization": f"Bearer {admin_token}"})
    assert res.status_code == 200
    items = res.json()["items"]
    assert len(items) == 1
    assert items[0]["polo_nome"] == "Polo Centro"
    assert items[0]["escola_nome"] == "Escola Modelo"


def test_list_usuarios_carrega_permissoes_em_lote():
    class CountingRepository(InMemoryAdminRepository):
        def __init__(self):
            super().__init__()
            self.permission_batch_calls = []
            self.single_permission_calls = 0

        def get_users_permissions(self, user_ids):
            self.permission_batch_calls.append(list(user_ids))
            return super().get_users_permissions(user_ids)

        def get_user_permissions(self, user_id):
            self.single_permission_calls += 1
            return super().get_user_permissions(user_id)

    repo = CountingRepository()
    user_a = repo.create_user({"id": "user-a", "nome": "Ana"})
    user_b = repo.create_user({"id": "user-b", "nome": "Bruno"})
    repo.set_user_permissions(user_a, ["p_chat", "p_cadastro"])
    repo.set_user_permissions(user_b, ["p_vendas"])
    service = AdminService(repo)

    response = service.list_usuarios(limit=10)

    assert response.total == 2
    assert [item.permissoes for item in response.items] == [
        ["p_cadastro", "p_chat"],
        ["p_vendas"],
    ]
    assert repo.permission_batch_calls == [["user-a", "user-b"]]
    assert repo.single_permission_calls == 0

    empty_page = service.list_usuarios(limit=10, offset=10)
    assert empty_page.items == []
    assert repo.permission_batch_calls[-1] == []
    assert repo.single_permission_calls == 0


def test_postgres_carrega_permissoes_de_usuarios_em_uma_consulta(monkeypatch):
    user_a = "00000000-0000-0000-0000-000000000001"
    user_b = "00000000-0000-0000-0000-000000000002"

    class Cursor:
        def __init__(self):
            self.executions = []

        def execute(self, sql, params):
            self.executions.append((sql, params))

        def fetchall(self):
            return [
                {"usuario_id": user_a, "chave": "p_cadastro"},
                {"usuario_id": user_a, "chave": "p_chat"},
            ]

    class CursorContext:
        def __init__(self, cursor):
            self.cursor = cursor

        def __enter__(self):
            return self.cursor

        def __exit__(self, *exc):
            return False

    cursor = Cursor()
    monkeypatch.setattr(
        "app.modules.admin.repository.get_db_cursor",
        lambda: CursorContext(cursor),
    )

    permissions = PostgresAdminRepository().get_users_permissions([user_a, user_b])

    assert permissions == {
        user_a: ["p_cadastro", "p_chat"],
        user_b: [],
    }
    assert len(cursor.executions) == 1
    sql, params = cursor.executions[0]
    assert "ANY(%s::uuid[])" in sql
    assert params == ([user_a, user_b],)


@pytest.mark.asyncio
async def test_update_usuario_limpa_vinculo_polo_escola_com_string_vazia(client: AsyncClient, repos_setup):
    _, admin_repo = repos_setup
    _seed_aluno_com_dados(admin_repo)
    admin_token = _get_admin_token()

    res = await client.put(
        "/admin/usuarios/aluno-1",
        json={"polo_id": "", "escola_id": ""},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["polo_id"] is None
    assert data["escola_id"] is None
    assert data["polo_nome"] is None
    assert admin_repo.usuarios["aluno-1"]["polo_id"] is None
    assert admin_repo.usuarios["aluno-1"]["escola_id"] is None


@pytest.mark.asyncio
async def test_perfil_professor_sincroniza_corpo_docente(client: AsyncClient, repos_setup):
    _, admin_repo = repos_setup
    headers = {"Authorization": f"Bearer {_get_admin_token()}"}

    criado = await client.post(
        "/admin/usuarios",
        json={
            "nome": "Nova",
            "sobrenome": "Docente",
            "email": "nova.docente@nexus.com.br",
            "senha": "senhaSegura123",
            "perfil_nome": "professor",
            "status": "ativo",
        },
        headers=headers,
    )
    assert criado.status_code == 201, criado.text
    user_id = criado.json()["id"]
    vinculo = admin_repo.get_professor_vinculo_by_usuario_id(user_id)
    assert vinculo is not None and vinculo["status"] == "ativo"

    virou_aluno = await client.put(
        f"/admin/usuarios/{user_id}", json={"perfil_nome": "aluno"}, headers=headers
    )
    assert virou_aluno.status_code == 200, virou_aluno.text
    assert admin_repo.get_professor_vinculo_by_usuario_id(user_id)["status"] == "inativo"

    voltou = await client.put(
        f"/admin/usuarios/{user_id}", json={"perfil_nome": "professor"}, headers=headers
    )
    assert voltou.status_code == 200, voltou.text
    assert admin_repo.get_professor_vinculo_by_usuario_id(user_id)["status"] == "ativo"
    assert sum(1 for p in admin_repo.professores.values() if p["usuario_id"] == user_id) == 1


# ==========================================
# Servidor de e-mail (SMTP) em Parâmetros & Configurações
# ==========================================

@pytest.mark.asyncio
async def test_email_config_cifra_senha_mantem_quando_vazia_e_testa_envio(client, repos_setup, monkeypatch):
    from cryptography.fernet import Fernet
    from app.core import email as email_mod
    from app.core.config import settings
    from importlib import import_module
    admin_router = import_module("app.modules.admin.router")

    monkeypatch.setattr(settings, "PAYMENT_SECRETS_KEY", Fernet.generate_key().decode())
    _, admin_repo = repos_setup
    h = {"Authorization": f"Bearer {_get_admin_token()}"}
    dados = {"host": "smtp.escola.com", "porta": 465, "usuario": "nao-responda@escola.com",
             "senha": "s3gredo", "remetente_email": "nao-responda@escola.com", "remetente_nome": "Escola"}

    assert (await client.get("/admin/email", headers={"Authorization": f"Bearer {_get_prof_token()}"})).status_code == 403
    res = await client.put("/admin/email", headers=h, json=dados)
    assert res.status_code == 200, res.text
    assert res.json()["origem"] == "banco" and res.json()["senha_configurada"] is True
    assert "senha" not in res.json()
    salvo = admin_repo.configuracoes[email_mod.CHAVE_EMAIL]["valor"]
    assert "s3gredo" not in str(salvo)  # nunca em texto puro no banco

    # Salvar sem senha mantém a anterior.
    res = await client.put("/admin/email", headers=h, json={**dados, "senha": "", "remetente_nome": "Escola 2"})
    assert res.json()["senha_configurada"] is True
    assert email_mod.config_smtp()["senha"] == "s3gredo"

    enviados = []
    monkeypatch.setattr(admin_router, "enviar_smtp", lambda cfg, para, *_: enviados.append((cfg["host"], cfg["porta"], para)))
    res = await client.post("/admin/email/teste", headers=h, json={"para": "eu@escola.com"})
    assert res.status_code == 200, res.text
    assert enviados == [("smtp.escola.com", 465, "eu@escola.com")]

    def recusa(*_a):
        raise OSError("Connection refused")
    monkeypatch.setattr(admin_router, "enviar_smtp", recusa)
    res = await client.post("/admin/email/teste", headers=h, json={"para": "eu@escola.com"})
    assert res.status_code == 502 and "Connection refused" in res.json()["detail"]


@pytest.mark.asyncio
async def test_criar_usuario_aluno_gera_matricula_uma_vez(client, repos_setup):
    _, admin_repo = repos_setup
    h = {"Authorization": f"Bearer {_get_admin_token()}"}

    res = await client.post("/admin/usuarios", headers=h, json={
        "nome": "Nova", "sobrenome": "Aluna", "email": "nova.aluna@nexus.com.br", "senha": "senha123",
        "perfil_nome": "aluno",
    })
    assert res.status_code in (200, 201), res.text
    uid = res.json()["id"]
    alunos = [a for a in admin_repo.alunos.values() if a["usuario_id"] == uid]
    assert len(alunos) == 1 and alunos[0]["modalidade"] == "ead"
    assert re.fullmatch(r"[A-Z]{2,4}-\d{4}-\d{7}", alunos[0]["numero_matricula"])

    # Reenviar o perfil aluno não gera segunda matrícula.
    await client.put(f"/admin/usuarios/{uid}", headers=h, json={"perfil_id": "p-aluno"})
    assert sum(a["usuario_id"] == uid for a in admin_repo.alunos.values()) == 1

    # Professor não ganha matrícula.
    res = await client.post("/admin/usuarios", headers=h, json={
        "nome": "Prof", "email": "prof.novo@nexus.com.br", "senha": "senha123", "perfil_nome": "professor",
    })
    assert not any(a["usuario_id"] == res.json()["id"] for a in admin_repo.alunos.values())


@pytest.mark.asyncio
async def test_landing_padrao_edicao_pelo_admin_e_leitura_publica(client: AsyncClient):
    padrao = (await client.get("/landing")).json()
    assert padrao["destaque"]["selo"] == "Inscrições abertas" and len(padrao["passos"]) == 4

    novo = {**padrao, "destaque": {**padrao["destaque"], "titulo": "Bem-vindo"}, "passos": padrao["passos"][:2],
            "sobre": {"mostrar": True, "titulo": "Quem somos", "texto": "Escola desde 1990."}}
    prof = {"Authorization": f"Bearer {_get_prof_token()}"}
    admin = {"Authorization": f"Bearer {_get_admin_token()}"}
    assert (await client.put("/admin/landing", json=novo)).status_code == 401
    assert (await client.put("/admin/landing", json=novo, headers=prof)).status_code == 403
    assert (await client.put("/admin/landing", json=novo, headers=admin)).status_code == 200

    salvo = (await client.get("/landing")).json()
    assert salvo["destaque"]["titulo"] == "Bem-vindo" and len(salvo["passos"]) == 2
    assert salvo["sobre"]["texto"] == "Escola desde 1990."

    ruim = {**novo, "passos": [{"icone": "foguete", "titulo": "x", "texto": "y"}]}
    assert (await client.put("/admin/landing", json=ruim, headers=admin)).status_code == 422


@pytest.mark.asyncio
async def test_landing_imagem_de_fundo_upload_validacao_e_troca(client: AsyncClient, monkeypatch, tmp_path):
    from app.core import blob_upload

    monkeypatch.setattr(blob_upload, "UPLOADS_DIR", tmp_path)
    monkeypatch.setattr(blob_upload, "usa_blob", lambda: False)
    admin = {"Authorization": f"Bearer {_get_admin_token()}"}
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 100

    async def enviar(nome: str) -> dict:
        prep = (await client.post("/admin/landing/imagens/upload", headers=admin,
                                  json={"nome": nome, "mime": "image/png", "tamanho": len(png)})).json()
        assert prep["modo"] == "local"
        enviado = (await client.post(prep["upload_url"], headers=admin,
                                     files={"arquivo": (nome, png, "image/png")})).json()
        return {"url": enviado["url"], "pathname": enviado["pathname"], "nome": nome, "mime": "image/png",
                "tamanho": len(png)}

    a, b = await enviar("a.png"), await enviar("b.png")
    conteudo = (await client.get("/landing")).json()
    com_duas = {**conteudo, "destaque": {**conteudo["destaque"], "imagens": [a, b]}}
    assert (await client.put("/admin/landing", json=com_duas, headers=admin)).status_code == 200
    assert [i["url"] for i in (await client.get("/landing")).json()["destaque"]["imagens"]] == [a["url"], b["url"]]
    assert (await client.get(a["url"])).status_code == 200  # pública: a página abre sem login

    de_fora = {**com_duas, "destaque": {**com_duas["destaque"], "imagens": [a, {**b, "url": "https://x.com/a.png",
                                                                                 "pathname": "landing/a.png"}]}}
    assert (await client.put("/admin/landing", json=de_fora, headers=admin)).status_code == 400

    so_b = {**conteudo, "destaque": {**conteudo["destaque"], "imagens": [b]}}
    assert (await client.put("/admin/landing", json=so_b, headers=admin)).status_code == 200
    assert (await client.get(a["url"])).status_code == 404  # a foto removida sai do armazenamento
    assert (await client.get(b["url"])).status_code == 200


def test_landing_conteudo_antigo_com_imagem_unica_vira_carrossel():
    from app.modules.admin.landing import Destaque

    img = {"url": "u", "pathname": "landing/u.png", "nome": "u.png", "mime": "image/png", "tamanho": 1}
    assert [i.url for i in Destaque.model_validate({"imagem": img}).imagens] == ["u"]
    assert Destaque.model_validate({"imagem": None}).imagens == []
