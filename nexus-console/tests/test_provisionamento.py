"""Provisionamento automático de um cliente e atualizações em lote (Neon/Vercel simuladas, banco real).

Requer NEXUS_TEST_POSTGRES_DSN; pula sem ele.
"""
from __future__ import annotations

import hashlib
import shutil
from contextlib import closing
from urllib.parse import parse_qs, urlparse

import psycopg2
import pytest
import pytest_asyncio

from console import jobs, nexus_db
from console import repositorio as repo
from console.config import config
from console.seguranca import cifrar, codigo_totp, hash_senha, novo_segredo_totp
from conftest import DSN_ADMIN, INSTALACAO_ID
from fakes import FakeNeon, FakeVercel

SENHA = "senha-forte-do-operador"
CONFIG = {
    "edicao": "ead",
    "marca": {"nome": "Escola Aurora", "nome_curto": "Aurora", "subtitulo": "EAD", "instituicao": "Instituto Aurora",
              "prefixo_codigos": "AU"},
    "tema": {"cor_primaria": "#0F766E", "cor_destaque": "#F97316", "padrao": "escuro", "permitir_alternar": True},
    "logos": {},
    "modulos_ativos": ["ead", "chat"],
    "perfis_ativos": [],
}


@pytest.fixture
def provedores(banco_console, nexus, monkeypatch):
    neon, vercel = FakeNeon(DSN_ADMIN), FakeVercel(polls_ate_pronto=2)
    monkeypatch.setattr(jobs, "provedores", lambda: (neon, vercel))

    async def frontend(url):
        return "<html><title>Escola Aurora - EAD</title></html>"

    monkeypatch.setattr(jobs, "checar_frontend", frontend)
    monkeypatch.setattr(config, "neon_token", "neon")
    monkeypatch.setattr(config, "vercel_token", "vercel")
    monkeypatch.setattr(config, "git_repositorio", "dono/nexus")
    monkeypatch.setattr(config, "versao", "abc123")
    yield neon, vercel
    neon.limpar()


@pytest_asyncio.fixture
async def sessao(console_http, banco_console):
    segredo = novo_segredo_totp()
    repo.criar_operador("Ana", "ana@console.dev", hash_senha(SENHA), cifrar(segredo))
    r = await console_http.post("/api/sessao/login", json={"email": "ana@console.dev", "senha": SENHA,
                                                           "codigo": codigo_totp(segredo)})
    assert r.status_code == 200, r.text
    return console_http


async def _cliente_configurado(http, slug=INSTALACAO_ID):
    cliente_id = (await http.post("/api/clientes", json={"nome": "Instituto Aurora", "slug": slug})).json()["id"]
    # Sem instalação ainda: a configuração é validada com o catálogo embutido no Console.
    r = await http.post(f"/api/clientes/{cliente_id}/configuracoes", json=CONFIG)
    assert r.status_code == 201, r.text
    return cliente_id


async def _rodar(http, job_id, ate=("concluido", "falhou", "aguardando_acao", "cancelado"), limite=40):
    for _ in range(limite):
        job = (await http.post(f"/api/jobs/{job_id}/avancar")).json()
        if job["status"] in ate:
            return job
    raise AssertionError(f"tarefa não terminou: {job}")


def _consulta(dsn, sql, params=None):
    with closing(psycopg2.connect(dsn)) as conn, conn.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


@pytest.mark.asyncio
async def test_provisiona_um_cliente_do_zero(sessao, provedores, nexus):
    http = sessao
    neon, vercel = provedores
    cliente_id = await _cliente_configurado(http)

    r = await http.post(f"/api/clientes/{cliente_id}/provisionar",
                        json={"admin_nome": "Maria Souza", "admin_email": "Maria@Aurora.edu.br", "dominio_front": "app.aurora.edu.br"})
    assert r.status_code == 201, r.text
    job_id = r.json()["id"]
    assert (await http.post(f"/api/clientes/{cliente_id}/provisionar",
                            json={"admin_nome": "Outra Pessoa", "admin_email": "x@y.com"})).status_code == 409

    # Para no passo manual do armazenamento de arquivos, com as instruções.
    job = await _rodar(http, job_id)
    assert job["status"] == "aguardando_acao" and job["passo"] == "blob"
    assert "nexus-escola-aurora-api" in job["acao_manual"]

    job = (await http.post(f"/api/jobs/{job_id}/confirmar")).json()
    job = await _rodar(http, job_id)
    assert job["status"] == "concluido", job.get("erro")

    # Banco do cliente criado com o esquema completo e o admin convidado.
    dsn = neon._dsn(next(iter(neon.bancos.values())))
    migrar = nexus_db.migrar()
    assert migrar.situacao(dsn).pendentes == []
    assert _consulta(dsn, "SELECT email FROM usuarios") == [("maria@aurora.edu.br",)]

    # Projetos Vercel com as variáveis certas e sem deploy por push.
    api = next(p for p in vercel.projetos.values() if p["nome"] == "nexus-escola-aurora-api")
    front = next(p for p in vercel.projetos.values() if p["nome"] == "nexus-escola-aurora")
    assert (api["raiz"], front["raiz"]) == ("nexus-backend", "nexus-frontend")
    assert not api["push"] and not front["push"]
    assert api["env"]["INSTALACAO_ID"]["value"] == INSTALACAO_ID
    assert api["env"]["PG_DSN"]["type"] == "sensitive"
    assert api["env"]["CORS_ORIGINS"]["value"] == "https://nexus-escola-aurora.vercel.app,https://app.aurora.edu.br"
    assert api["env"]["CONSOLE_PUBLIC_KEY"]["value"]
    assert api["env"]["LICENCA_OBRIGATORIA"]["value"] == "1"
    assert front["env"]["VITE_API_BASE_URL"]["value"] == "https://nexus-escola-aurora-api.vercel.app"
    assert front["env"]["MARCA_OBRIGATORIA"]["value"] == "1"
    assert "app.aurora.edu.br" in front["dominios"]
    assert {d["sha"] for d in vercel.deploys.values()} == {"abc123"}

    # Configuração publicada na instalação e instalação registrada no Console.
    assert nexus.atual["config"]["marca"]["nome"] == "Escola Aurora"
    # Licença inicial (30 dias de teste por padrão) emitida e entregue à instalação.
    from datetime import timedelta

    from console import licencas

    assert nexus.licencas.atual["numero"] == 1
    assert nexus.licencas.atual["valida_ate"] == licencas.hoje() + timedelta(days=30)
    cliente = (await http.get(f"/api/clientes/{cliente_id}")).json()
    assert cliente["api_url"] == "https://nexus-escola-aurora-api.vercel.app" and cliente["versao_publicada"] == 1
    inst = repo.instalacao(cliente_id)
    assert inst["versao_publicada"] == "abc123" and inst["dsn_cripto"]

    # Convite do admin: só sob demanda, com token que o NEXUS aceita.
    convite = (await http.get(f"/api/jobs/{job_id}/convite")).json()
    assert convite["convite_url"].startswith("https://nexus-escola-aurora.vercel.app/auth/redefinir-senha?token=")
    token = parse_qs(urlparse(convite["convite_url"]).query)["token"][0]
    assert _consulta(dsn, "SELECT count(*) FROM password_reset WHERE token_hash = %s",
                     (hashlib.sha256(token.encode()).hexdigest(),)) == [(1,)]

    eventos = (await http.get(f"/api/jobs/{job_id}")).json()["eventos"]
    assert any("Projeto Neon" in e["mensagem"] for e in eventos)
    acoes = [a["acao"] for a in (await http.get(f"/api/auditoria?cliente_id={cliente_id}")).json()]
    assert {"provisionamento_iniciado", "acao_manual_confirmada", "convite_admin_exibido"} <= set(acoes)


@pytest.mark.asyncio
async def test_falhas_sao_retomadas_sem_recriar_recursos(sessao, provedores):
    http = sessao
    neon, vercel = provedores
    cliente_id = await _cliente_configurado(http)
    vercel.falhas["criar_projeto"] = 1
    vercel.deploy_com_erro.append("nexus-escola-aurora-api")

    job_id = (await http.post(f"/api/clientes/{cliente_id}/provisionar",
                              json={"admin_nome": "Maria Souza", "admin_email": "maria@aurora.edu.br"})).json()["id"]
    job = await _rodar(http, job_id)
    assert job["status"] == "falhou" and job["passo"] == "projeto_api" and "500 simulado" in job["erro"]

    job = (await http.post(f"/api/jobs/{job_id}/tentar-de-novo")).json()
    job = await _rodar(http, job_id)
    assert job["passo"] == "blob"
    await http.post(f"/api/jobs/{job_id}/confirmar")
    job = await _rodar(http, job_id)
    assert job["status"] == "falhou" and job["passo"] == "aguardar_api" and "ERROR" in job["erro"]

    await http.post(f"/api/jobs/{job_id}/tentar-de-novo")
    job = await _rodar(http, job_id)
    assert job["status"] == "concluido", job.get("erro")
    assert neon.criacoes == 1  # o banco não foi criado de novo
    assert len([d for d in vercel.deploys.values() if d["nome"] == "nexus-escola-aurora-api"]) == 2


@pytest.mark.asyncio
async def test_desfazer_provisionamento_nao_concluido(sessao, provedores):
    http = sessao
    neon, vercel = provedores
    cliente_id = await _cliente_configurado(http)
    job_id = (await http.post(f"/api/clientes/{cliente_id}/provisionar",
                              json={"admin_nome": "Maria Souza", "admin_email": "maria@aurora.edu.br"})).json()["id"]
    assert (await _rodar(http, job_id))["passo"] == "blob"

    assert (await http.post(f"/api/jobs/{job_id}/desfazer", json={"confirmacao": "errado"})).status_code == 422
    r = await http.post(f"/api/jobs/{job_id}/desfazer", json={"confirmacao": INSTALACAO_ID})
    assert r.status_code == 200, r.text
    assert vercel.projetos == {} and neon.bancos == {}
    assert repo.instalacao(cliente_id) is None
    # Pode provisionar de novo.
    r = await http.post(f"/api/clientes/{cliente_id}/provisionar",
                        json={"admin_nome": "Maria Souza", "admin_email": "maria@aurora.edu.br"})
    assert r.status_code == 201


@pytest.mark.asyncio
async def test_excluir_cliente(sessao, provedores):
    http = sessao
    neon, vercel = provedores
    cliente_id = await _cliente_configurado(http)
    job_id = (await http.post(f"/api/clientes/{cliente_id}/provisionar",
                              json={"admin_nome": "Maria Souza", "admin_email": "maria@aurora.edu.br"})).json()["id"]
    assert (await _rodar(http, job_id))["passo"] == "blob"

    excluir = f"/api/clientes/{cliente_id}/excluir"
    assert (await http.post(excluir, json={"confirmacao": "errado"})).status_code == 422
    # Provisionamento pela metade: precisa desfazer antes (senão Neon/Vercel ficariam órfãos).
    r = await http.post(excluir, json={"confirmacao": INSTALACAO_ID})
    assert r.status_code == 409 and "Desfaça" in r.json()["detail"]

    # Concluído: exclui do Console, mas a instalação do cliente continua intacta nos provedores.
    await http.post(f"/api/jobs/{job_id}/confirmar")
    assert (await _rodar(http, job_id))["status"] == "concluido"
    r = await http.post(excluir, json={"confirmacao": INSTALACAO_ID})
    assert r.status_code == 200, r.text
    mantidos = r.json()["recursos_mantidos"]
    assert "Projeto Vercel nexus-escola-aurora-api" in mantidos and any(m.startswith("Projeto Neon") for m in mantidos)
    assert len(vercel.projetos) == 2 and len(neon.bancos) == 1

    assert (await http.get(f"/api/clientes/{cliente_id}")).status_code == 404
    assert repo.instalacao(cliente_id) is None and repo.jobs_do_cliente(cliente_id) == []
    registro = next(a for a in (await http.get("/api/auditoria")).json() if a["acao"] == "cliente_excluido")
    assert registro["detalhes"]["slug"] == INSTALACAO_ID and registro["detalhes"]["recursos_mantidos"] == mantidos
    # O identificador fica livre para um cadastro novo.
    assert (await http.post("/api/clientes", json={"nome": "Instituto Aurora", "slug": INSTALACAO_ID})).status_code == 201


@pytest.mark.asyncio
async def test_atualizacao_aplica_migracoes_e_publica_a_versao(sessao, provedores, tmp_path, monkeypatch):
    http = sessao
    neon, vercel = provedores
    cliente_id = await _cliente_configurado(http)
    job_id = (await http.post(f"/api/clientes/{cliente_id}/provisionar",
                              json={"admin_nome": "Maria Souza", "admin_email": "maria@aurora.edu.br"})).json()["id"]
    await _rodar(http, job_id)
    await http.post(f"/api/jobs/{job_id}/confirmar")
    assert (await _rodar(http, job_id))["status"] == "concluido"

    # Nova versão do NEXUS com uma migração nova.
    migrar = nexus_db.migrar()
    pasta = tmp_path / "migrations"
    shutil.copytree(migrar.MIGRACOES, pasta)
    (pasta / "999_nova_tabela.sql").write_text("CREATE TABLE nova_funcionalidade (id int);", encoding="utf-8")
    monkeypatch.setattr(migrar, "MIGRACOES", pasta)
    monkeypatch.setattr(config, "versao", "def456")

    painel = (await http.get("/api/atualizacoes")).json()
    assert painel["versao"] == "def456" and painel["clientes"][0]["versao_publicada"] == "abc123"

    lote = (await http.post("/api/atualizacoes", json={"clientes": [cliente_id]})).json()
    for _ in range(30):
        lote = (await http.post(f"/api/lotes/{lote['lote_id']}/avancar")).json()
        if lote["jobs"][0]["status"] in ("concluido", "falhou"):
            break
    assert lote["jobs"][0]["status"] == "concluido", lote["jobs"][0].get("erro")

    dsn = neon._dsn(next(iter(neon.bancos.values())))
    assert _consulta(dsn, "SELECT to_regclass('public.nova_funcionalidade') IS NOT NULL") == [(True,)]
    assert repo.instalacao(cliente_id)["versao_publicada"] == "def456"
    assert sum(1 for d in vercel.deploys.values() if d["sha"] == "def456") == 2  # API e frontend


@pytest.mark.asyncio
async def test_lote_para_no_primeiro_erro(sessao, provedores):
    http = sessao
    neon, vercel = provedores
    migrar = nexus_db.migrar()
    clientes = []
    for slug in ("escola-um", "escola-dois"):
        cliente_id = (await http.post("/api/clientes", json={"nome": slug, "slug": slug})).json()["id"]
        banco = await neon.criar_projeto(slug, "x", 18)
        migrar.criar_banco_novo(banco.dsn_direto, "Admin", f"admin@{slug}.dev", "", lambda _m: None)
        api_id = await vercel.criar_projeto(f"nexus-{slug}-api", "nexus-backend", None, "dono/nexus", [])
        front_id = await vercel.criar_projeto(f"nexus-{slug}", "nexus-frontend", None, "dono/nexus", [])
        repo.atualizar_instalacao(cliente_id, {
            "instalacao_id": slug, "api_url": f"https://nexus-{slug}-api.vercel.app", "dsn_cripto": cifrar(banco.dsn_direto),
            "vercel_api_projeto_id": api_id, "vercel_front_projeto_id": front_id,
            "vercel_api_nome": f"nexus-{slug}-api", "vercel_front_nome": f"nexus-{slug}"})
        clientes.append(cliente_id)
    vercel.deploy_com_erro.append("nexus-escola-um-api")

    lote = (await http.post("/api/atualizacoes", json={"clientes": clientes})).json()
    for _ in range(20):
        lote = (await http.post(f"/api/lotes/{lote['lote_id']}/avancar")).json()
    assert [j["status"] for j in lote["jobs"]] == ["falhou", "pendente"]

    lote = (await http.post(f"/api/lotes/{lote['lote_id']}/cancelar")).json()
    assert [j["status"] for j in lote["jobs"]] == ["cancelado", "cancelado"]


@pytest.mark.asyncio
async def test_cron_exige_segredo(console_http, banco_console, monkeypatch):
    assert (await console_http.get("/api/cron/jobs")).status_code == 401
    monkeypatch.setattr(config, "cron_segredo", "s3gredo")
    r = await console_http.get("/api/cron/jobs", headers={"Authorization": "Bearer s3gredo"})
    assert r.status_code == 200 and r.json() == {"avancados": 0}
