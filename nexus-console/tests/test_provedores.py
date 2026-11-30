"""Formato das chamadas às APIs da Neon e da Vercel (sem rede: httpx.MockTransport)."""
import json

import httpx
import pytest

from console import provedores
from console.provedores import ErroProvedor, NeonApi, VercelApi, _dsn_com_pooler, variaveis


class _Registro(list):
    respostas: dict


@pytest.fixture
def chamadas(monkeypatch):
    registro = _Registro()
    respostas = {}

    def responder(request: httpx.Request) -> httpx.Response:
        corpo = json.loads(request.content) if request.content else None
        registro.append({"metodo": request.method, "url": request.url, "corpo": corpo,
                         "auth": request.headers.get("authorization")})
        chave = (request.method, request.url.path)
        status, dados = respostas.get(chave, (200, {}))
        return httpx.Response(status, json=dados)

    monkeypatch.setattr(provedores, "transporte_para_testes", httpx.MockTransport(responder))
    registro.respostas = respostas
    return registro


@pytest.mark.asyncio
async def test_neon_cria_projeto_e_devolve_dsn_com_pooler(chamadas):
    chamadas.respostas[("POST", "/api/v2/projects")] = (201, {
        "project": {"id": "frosty-lake-123"},
        "connection_uris": [{
            "connection_uri": "postgresql://neondb_owner:segredo@ep-cool-123.sa-east-1.aws.neon.tech/neondb?sslmode=require",
            "connection_parameters": {"pooler_host": "ep-cool-123-pooler.sa-east-1.aws.neon.tech"},
        }],
    })
    banco = await NeonApi("tok", org_id="org-1").criar_projeto("nexus-aurora", "aws-sa-east-1", 18)
    pedido = chamadas[0]
    assert pedido["auth"] == "Bearer tok"
    assert pedido["corpo"] == {"project": {"name": "nexus-aurora", "region_id": "aws-sa-east-1", "pg_version": 18, "org_id": "org-1"}}
    assert banco.projeto_id == "frosty-lake-123"
    assert "@ep-cool-123-pooler.sa-east-1.aws.neon.tech/neondb" in banco.dsn
    assert "@ep-cool-123.sa-east-1" in banco.dsn_direto


def test_dsn_com_pooler_sem_campo_na_resposta():
    dsn = "postgresql://u:p@ep-abc-9.us-east-2.aws.neon.tech/db?sslmode=require"
    assert _dsn_com_pooler(dsn, None) == "postgresql://u:p@ep-abc-9-pooler.us-east-2.aws.neon.tech/db?sslmode=require"


@pytest.mark.asyncio
async def test_vercel_projeto_env_dominio_e_deploy(chamadas):
    chamadas.respostas[("POST", "/v11/projects")] = (200, {"id": "prj_1"})
    chamadas.respostas[("POST", "/v13/deployments")] = (200, {"id": "dpl_1", "readyState": "QUEUED", "url": "x.vercel.app"})
    chamadas.respostas[("GET", "/v13/deployments/dpl_1")] = (200, {"id": "dpl_1", "readyState": "READY"})
    chamadas.respostas[("GET", "/v9/projects/prj_1/domains")] = (200, {"domains": [{"name": "nexus-aurora.vercel.app"}]})
    v = VercelApi("tok", team_id="team_1")

    env = variaveis({"PG_DSN": "postgres://x", "INSTALACAO_ID": "aurora"}, sensiveis=("PG_DSN",))
    assert await v.criar_projeto("nexus-aurora-api", "nexus-backend", "fastapi", "dono/repo", env) == "prj_1"
    await v.desativar_deploy_por_push("prj_1")
    await v.definir_env("prj_1", env)
    assert await v.dominios("prj_1") == ["nexus-aurora.vercel.app"]
    deploy = await v.criar_deploy("prj_1", "nexus-aurora-api", "dono/repo", "main", "abc123")
    assert (deploy.id, deploy.estado) == ("dpl_1", "QUEUED")
    assert (await v.deploy("dpl_1")).estado == "READY"

    criar, patch, env_req, _, deploy_req, _ = chamadas
    assert all(c["url"].params["teamId"] == "team_1" for c in chamadas)
    assert criar["corpo"]["rootDirectory"] == "nexus-backend" and criar["corpo"]["framework"] == "fastapi"
    assert criar["corpo"]["gitRepository"] == {"type": "github", "repo": "dono/repo"}
    assert patch["metodo"] == "PATCH" and patch["corpo"] == {"gitProviderOptions": {"createDeployments": "disabled"}}
    assert env_req["url"].params["upsert"] == "true"
    assert {e["key"]: e["type"] for e in env_req["corpo"]} == {"PG_DSN": "sensitive", "INSTALACAO_ID": "encrypted"}
    assert env_req["corpo"][0]["target"] == ["production", "preview"]
    assert deploy_req["corpo"] == {"name": "nexus-aurora-api", "project": "prj_1", "target": "production",
                                   "gitSource": {"type": "github", "org": "dono", "repo": "repo", "ref": "main", "sha": "abc123"}}


@pytest.mark.asyncio
async def test_erros_dos_provedores_ficam_legiveis(chamadas):
    chamadas.respostas[("POST", "/v11/projects")] = (403, {"error": {"message": "Not authorized for team"}})
    chamadas.respostas[("GET", "/v9/projects/nao-existe")] = (404, {"error": {"message": "not found"}})
    v = VercelApi("tok")
    with pytest.raises(ErroProvedor) as exc:
        await v.criar_projeto("x", "nexus-backend", None, "a/b", [])
    assert "HTTP 403" in str(exc.value) and "Not authorized for team" in str(exc.value)
    assert await v.projeto_por_nome("nao-existe") is None
    with pytest.raises(ErroProvedor, match="token não configurado"):
        await NeonApi("").conferir_credenciais()
