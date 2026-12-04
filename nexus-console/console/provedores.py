"""Neon (banco) e Vercel (projetos e deploys) via API REST.

Cada método faz UMA chamada documentada, para ficar fácil conferir e ajustar se a API do provedor
mudar. Referências: https://api-docs.neon.tech/reference e https://vercel.com/docs/rest-api.
Antes do primeiro cliente real, rode ``python -m console.cli verificar-provedores`` e faça um
provisionamento de ensaio numa conta de testes.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional

import httpx

# Testes trocam por httpx.MockTransport.
transporte_para_testes: Optional[httpx.AsyncBaseTransport] = None

NEON_API = "https://console.neon.tech/api/v2"
VERCEL_API = "https://api.vercel.com"


class ErroProvedor(Exception):
    def __init__(self, provedor: str, mensagem: str, status: Optional[int] = None):
        super().__init__(f"{provedor}: {mensagem}")
        self.provedor = provedor
        self.status = status


async def _chamar(provedor: str, base: str, token: str, metodo: str, caminho: str,
                  params: Optional[Dict[str, Any]] = None, corpo: Any = None) -> Any:
    if not token:
        raise ErroProvedor(provedor, "token não configurado")
    try:
        async with httpx.AsyncClient(base_url=base, timeout=60, transport=transporte_para_testes,
                                     headers={"Authorization": f"Bearer {token}"}) as cliente:
            resposta = await cliente.request(metodo, caminho, params={k: v for k, v in (params or {}).items() if v},
                                             json=corpo)
    except httpx.HTTPError as exc:
        raise ErroProvedor(provedor, f"sem resposta ({exc.__class__.__name__})") from exc
    if resposta.status_code >= 400:
        try:
            dados = resposta.json()
            detalhe = (dados.get("error") or {}).get("message") if isinstance(dados.get("error"), dict) else None
            detalhe = detalhe or dados.get("message") or resposta.text[:300]
        except ValueError:
            detalhe = resposta.text[:300]
        raise ErroProvedor(provedor, f"HTTP {resposta.status_code} em {metodo} {caminho}: {detalhe}", resposta.status_code)
    return resposta.json() if resposta.content else {}


# ------------------------------------------------------------------ Neon


@dataclass
class BancoCriado:
    projeto_id: str
    dsn: str  # com pooling (para a API do cliente)
    dsn_direto: str  # sem pooling (para migrações)


def _dsn_com_pooler(dsn: str, pooler_host: Optional[str]) -> str:
    """Troca o host do endpoint pelo do pooler (ep-xxx -> ep-xxx-pooler)."""
    m = re.match(r"^(postgres(?:ql)?://[^@]+@)([^/:?]+)(.*)$", dsn)
    if not m:
        return dsn
    host = pooler_host or re.sub(r"^(ep-[^.]+)", r"\1-pooler", m.group(2))
    return f"{m.group(1)}{host}{m.group(3)}"


class NeonApi:
    def __init__(self, token: str, org_id: Optional[str] = None):
        self.token, self.org_id = token, org_id

    async def _chamar(self, metodo: str, caminho: str, **kw: Any) -> Any:
        return await _chamar("Neon", NEON_API, self.token, metodo, caminho, **kw)

    async def conferir_credenciais(self) -> Dict[str, Any]:
        return await self._chamar("GET", "/users/me")

    async def criar_projeto(self, nome: str, regiao: str, pg_version: int) -> BancoCriado:
        projeto: Dict[str, Any] = {"name": nome, "region_id": regiao, "pg_version": pg_version}
        if self.org_id:
            projeto["org_id"] = self.org_id
        dados = await self._chamar("POST", "/projects", corpo={"project": projeto})
        uris = dados.get("connection_uris") or []
        if not uris:
            raise ErroProvedor("Neon", "projeto criado sem connection_uris na resposta")
        direto = uris[0]["connection_uri"]
        pooler = (uris[0].get("connection_parameters") or {}).get("pooler_host")
        return BancoCriado(dados["project"]["id"], _dsn_com_pooler(direto, pooler), direto)

    async def excluir_projeto(self, projeto_id: str) -> None:
        await self._chamar("DELETE", f"/projects/{projeto_id}")


# ------------------------------------------------------------------ Vercel


@dataclass
class Deploy:
    id: str
    estado: str  # QUEUED | INITIALIZING | BUILDING | READY | ERROR | CANCELED
    url: Optional[str]


def variaveis(valores: Dict[str, str], sensiveis: Iterable[str] = ()) -> List[Dict[str, Any]]:
    """Formato de environmentVariables/env da Vercel (Production e Preview)."""
    sens = set(sensiveis)
    return [
        {"key": k, "value": v, "target": ["production", "preview"], "type": "sensitive" if k in sens else "encrypted"}
        for k, v in valores.items()
    ]


class VercelApi:
    def __init__(self, token: str, team_id: Optional[str] = None):
        self.token, self.team_id = token, team_id

    async def _chamar(self, metodo: str, caminho: str, params: Optional[Dict[str, Any]] = None, **kw: Any) -> Any:
        return await _chamar("Vercel", VERCEL_API, self.token, metodo, caminho,
                             params={"teamId": self.team_id, **(params or {})}, **kw)

    async def conferir_credenciais(self) -> Dict[str, Any]:
        return await self._chamar("GET", "/v2/user")

    async def criar_projeto(self, nome: str, raiz: str, framework: Optional[str], repositorio: str,
                            env: List[Dict[str, Any]]) -> str:
        corpo = {
            "name": nome,
            "rootDirectory": raiz,
            "framework": framework,
            "gitRepository": {"type": "github", "repo": repositorio},
            "environmentVariables": env,
        }
        return (await self._chamar("POST", "/v11/projects", corpo=corpo))["id"]

    async def projeto_por_nome(self, nome: str) -> Optional[Dict[str, Any]]:
        try:
            return await self._chamar("GET", f"/v9/projects/{nome}")
        except ErroProvedor as exc:
            if exc.status == 404:
                return None
            raise

    async def desativar_deploy_por_push(self, projeto_id: str) -> None:
        """Pushes no repositório não publicam o cliente; o Console decide quando atualizar."""
        await self._chamar("PATCH", f"/v9/projects/{projeto_id}",
                           corpo={"gitProviderOptions": {"createDeployments": "disabled"}})

    async def definir_env(self, projeto_id: str, env: List[Dict[str, Any]]) -> None:
        await self._chamar("POST", f"/v10/projects/{projeto_id}/env", params={"upsert": "true"}, corpo=env)

    async def ler_env(self, projeto_id: str, chave: str) -> Optional[str]:
        """Valor (decifrado) de uma variável de Production do projeto; None se não existe.

        Variáveis marcadas como "Sensitive" não podem ser lidas pela API: erro com a explicação.
        """
        dados = await self._chamar("GET", f"/v10/projects/{projeto_id}/env")
        envs = [e for e in dados.get("envs", []) if e.get("key") == chave]
        env = next((e for e in envs if "production" in (e.get("target") or [])), envs[0] if envs else None)
        if not env:
            return None
        if env.get("type") == "sensitive":
            raise ErroProvedor("Vercel", f"a variável {chave} está marcada como Sensitive e não pode ser lida pela API. "
                                         "Recrie-a sem essa opção no projeto da API do cliente.")
        detalhe = await self._chamar("GET", f"/v1/projects/{projeto_id}/env/{env['id']}")
        return detalhe.get("value") or None

    async def dominios(self, projeto_id: str) -> List[str]:
        dados = await self._chamar("GET", f"/v9/projects/{projeto_id}/domains")
        return [d["name"] for d in dados.get("domains", [])]

    async def adicionar_dominio(self, projeto_id: str, dominio: str) -> None:
        try:
            await self._chamar("POST", f"/v10/projects/{projeto_id}/domains", corpo={"name": dominio})
        except ErroProvedor as exc:
            if exc.status != 409:  # já adicionado
                raise

    async def criar_deploy(self, projeto_id: str, nome: str, repositorio: str, ref: str, sha: Optional[str]) -> Deploy:
        dono, repo = repositorio.split("/", 1)
        git = {"type": "github", "org": dono, "repo": repo, "ref": ref}
        if sha:
            git["sha"] = sha
        dados = await self._chamar("POST", "/v13/deployments",
                                   corpo={"name": nome, "project": projeto_id, "target": "production", "gitSource": git})
        return Deploy(dados["id"], dados.get("readyState") or dados.get("status") or "QUEUED", dados.get("url"))

    async def deploy(self, deploy_id: str) -> Deploy:
        dados = await self._chamar("GET", f"/v13/deployments/{deploy_id}")
        return Deploy(dados["id"], dados.get("readyState") or dados.get("status") or "QUEUED", dados.get("url"))

    async def excluir_projeto(self, projeto_id: str) -> None:
        await self._chamar("DELETE", f"/v9/projects/{projeto_id}")
