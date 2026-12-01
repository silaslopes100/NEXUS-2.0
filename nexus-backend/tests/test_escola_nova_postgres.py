"""Escola nova do zero num PostgreSQL real: db/base.sql + seed + admin convidado + migrações rastreadas,
e a API inteira respondendo sobre esse banco.

Requer NEXUS_TEST_POSTGRES_DSN apontando para um servidor de TESTE onde o usuário pode criar bancos
(ex.: postgresql://postgres@localhost:55432/postgres). Cada teste cria e apaga um banco próprio.
"""
from __future__ import annotations

from contextlib import closing

import psycopg2
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from psycopg2.extras import RealDictCursor

from postgres_util import migrar

# Fixtures `banco_postgres_vazio` e `escola_postgres`: tests/conftest.py (pulam sem o DSN de teste).


@pytest.fixture
def escola(escola_postgres):
    return escola_postgres


def _consulta(dsn: str, sql: str, params=None):
    with closing(psycopg2.connect(dsn, cursor_factory=RealDictCursor)) as conn, conn.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


# ------------------------------------------------------------------ banco e migrações


def test_banco_novo_tem_esquema_dados_minimos_e_controle(escola):
    dsn, criado = escola
    s = migrar.situacao(dsn)
    assert s.pendentes == [] and s.alteradas == []
    ultima = migrar.ultima_da_base()
    base = _consulta(dsn, "SELECT nome FROM schema_migrations WHERE origem = 'base' ORDER BY nome")
    assert [r["nome"] for r in base] == [a.name for a in migrar.arquivos() if a.name <= ultima]

    perfis = {r["nome"] for r in _consulta(dsn, "SELECT nome FROM perfis")}
    assert perfis == {"admin", "polo", "escola", "professor", "aluno", "financeiro", "logistica"}
    assert _consulta(dsn, "SELECT count(*) AS n FROM gam_conquistas")[0]["n"] == 11
    assert _consulta(dsn, "SELECT count(*) AS n FROM calendarios_academicos")[0]["n"] == 1
    assert _consulta(dsn, "SELECT count(*) AS n FROM gateways_config")[0]["n"] == 6
    # Nada das cópias do legado nem dos mapas da migração numa escola nova.
    assert _consulta(dsn, "SELECT count(*) AS n FROM pg_tables WHERE schemaname = 'public' "
                          "AND (tablename LIKE '%\\_legado' OR tablename LIKE 'migracao\\_%')")[0]["n"] == 0

    admin = _consulta(dsn, "SELECT u.email, p.nome AS perfil FROM usuarios u JOIN perfis p ON p.id = u.perfil_id")
    assert admin == [{"email": "admin@aurora.edu.br", "perfil": "admin"}]
    # Migrações mais novas que a base são aplicadas logo depois dela (a base é regenerada no release seguinte).
    assert criado.convite_token
    assert criado.migracoes_posteriores == [a.name for a in migrar.arquivos() if a.name > ultima]
    assert _consulta(dsn, "SELECT to_regclass('instalacao_licenca') IS NOT NULL AS existe")[0]["existe"]


def test_novo_recusa_banco_com_dados(escola):
    dsn, _ = escola
    with pytest.raises(migrar.ErroMigracao, match="não está vazio"):
        migrar.criar_banco_novo(dsn, "Outro", "outro@x.com", log=lambda _m: None)


def test_migracoes_posteriores_rastreadas_e_atomicas(escola, tmp_path, monkeypatch):
    dsn, _ = escola
    for arq in migrar.arquivos():
        (tmp_path / arq.name).write_text(arq.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(migrar, "MIGRACOES", tmp_path)

    (tmp_path / "998_teste_ok.sql").write_text("CREATE TABLE teste_migracao (id int);", encoding="utf-8")
    (tmp_path / "999_teste_falha.sql").write_text(
        "CREATE TABLE teste_parcial (id int);\nSELECT 1 / 0;", encoding="utf-8")
    with pytest.raises(migrar.ErroMigracao, match="999_teste_falha.sql falhou"):
        migrar.aplicar_pendentes(dsn, log=lambda _m: None)

    s = migrar.situacao(dsn)
    assert "998_teste_ok.sql" in s.aplicadas and s.pendentes == ["999_teste_falha.sql"]
    # A que falhou não deixou nada para trás.
    assert _consulta(dsn, "SELECT to_regclass('public.teste_parcial') AS t")[0]["t"] is None

    (tmp_path / "999_teste_falha.sql").write_text("BEGIN;\nCREATE TABLE x (id int);\nCOMMIT;", encoding="utf-8")
    with pytest.raises(migrar.ErroMigracao, match="BEGIN/COMMIT"):
        migrar.aplicar_pendentes(dsn, log=lambda _m: None)

    (tmp_path / "998_teste_ok.sql").write_text("-- editada depois\nCREATE TABLE teste_migracao (id int);", encoding="utf-8")
    (tmp_path / "999_teste_falha.sql").unlink()
    assert migrar.situacao(dsn).alteradas == ["998_teste_ok.sql"]


# ------------------------------------------------------------------ API sobre o banco novo


@pytest_asyncio.fixture
async def api(escola_postgres):
    _, criado = escola_postgres
    from app.main import app

    app.dependency_overrides.clear()
    # raise_app_exceptions=False: erro vira resposta 500 e a varredura lista todos de uma vez.
    transporte = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transporte, base_url="http://test") as cliente:
        yield cliente, criado


# Rotas que dependem de segredo/serviço externo e não são telas do sistema.
_FORA_DA_VARREDURA = ("/financeiro/cron", "/chat/cron", "/financeiro/webhooks", "/instalacao/status")


@pytest.mark.asyncio
async def test_admin_convidado_define_senha_e_api_inteira_responde(api):
    cliente, criado = api
    from app.main import app

    r = await cliente.post("/auth/redefinir-senha", json={"token": criado.convite_token, "nova_senha": "Aurora#2026"})
    assert r.status_code == 200, r.text
    r = await cliente.post("/auth/login", json={"email": "admin@aurora.edu.br", "senha": "Aurora#2026"})
    assert r.status_code == 200, r.text
    auth = {"Authorization": f"Bearer {r.json()['access_token']}"}
    # O convite é de uso único.
    r = await cliente.post("/auth/redefinir-senha", json={"token": criado.convite_token, "nova_senha": "Outra#2026"})
    assert r.status_code >= 400

    # Pelo OpenAPI: lista todas as rotas, inclusive as de routers incluídos.
    rotas = sorted(
        caminho for caminho, metodos in app.openapi()["paths"].items()
        if "get" in metodos and "{" not in caminho and not caminho.startswith(_FORA_DA_VARREDURA)
    )
    assert len(rotas) > 80
    erros, sucesso = [], 0
    for caminho in rotas:
        resp = await cliente.get(caminho, headers=auth)
        if resp.status_code >= 500:
            erros.append(f"{caminho} -> {resp.status_code}: {resp.text[:200]}")
        sucesso += resp.status_code < 300
    assert not erros, "Rotas com erro no banco novo:\n" + "\n".join(erros)
    # A varredura precisa de fato consultar o banco (não só esbarrar em 401/403/422).
    assert sucesso > len(rotas) * 0.6, f"só {sucesso} de {len(rotas)} rotas responderam com sucesso"


@pytest.mark.asyncio
async def test_cadastros_basicos_no_banco_novo(api):
    cliente, criado = api
    await cliente.post("/auth/redefinir-senha", json={"token": criado.convite_token, "nova_senha": "Aurora#2026"})
    r = await cliente.post("/auth/login", json={"email": "admin@aurora.edu.br", "senha": "Aurora#2026"})
    auth = {"Authorization": f"Bearer {r.json()['access_token']}"}

    r = await cliente.post("/admin/usuarios", headers=auth, json={
        "nome": "Paulo", "sobrenome": "Financeiro", "email": "paulo@aurora.edu.br", "senha": "Paulo#2026",
        "perfil_nome": "financeiro", "permissoes": ["p_financeiro"]})
    assert r.status_code in (200, 201), r.text
    r = await cliente.post("/auth/login", json={"email": "paulo@aurora.edu.br", "senha": "Paulo#2026"})
    assert r.status_code == 200, r.text

    config = (await cliente.get("/instalacao/config")).json()
    assert config["versao"] == 0 and config["marca"]["nome"] == "NEXUS 2.0"
