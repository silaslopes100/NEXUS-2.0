"""Cliente mínimo da API do Vercel Blob, com o token passado por chamada.

O SDK ``vercel.blob`` lê o token do ambiente (um store por processo); a cópia de arquivos da carga inicial
lê de um store (a base atual do NEXUS) e grava em outro (a instalação do cliente), então fala HTTP direto,
no mesmo protocolo do SDK (``x-api-version: 12``).
"""
from __future__ import annotations

from typing import Literal, Optional
from urllib.parse import quote, urlparse

import httpx

from console import provedores

API = "https://vercel.com/api/blob"
DOMINIO = ".blob.vercel-storage.com"
Acesso = Literal["public", "private"]
TIMEOUT_S = 120


class ErroBlob(Exception):
    def __init__(self, mensagem: str, status: Optional[int] = None):
        super().__init__(mensagem)
        self.status = status


def store_id(token: str) -> str:
    """``vercel_blob_rw_<store>_<segredo>`` -> ``<store>`` (minúsculo, como no domínio)."""
    partes = (token or "").split("_")
    if len(partes) < 5 or partes[:3] != ["vercel", "blob", "rw"] or not partes[3]:
        raise ErroBlob("Token do Blob em formato inesperado (esperado vercel_blob_rw_<store>_...).")
    return partes[3].lower()


def host(token: str, acesso: Acesso) -> str:
    return f"{store_id(token)}.{acesso}{DOMINIO}"


def url_de(token: str, pathname: str, acesso: Acesso) -> str:
    return f"https://{host(token, acesso)}/{quote(pathname, safe='/')}"


def eh_url_blob_publica(url: Optional[str]) -> bool:
    alvo = urlparse(url or "")
    return alvo.scheme == "https" and (alvo.hostname or "").endswith(f".public{DOMINIO}")


def pathname_da_url(url: str) -> str:
    return urlparse(url).path.lstrip("/")


def _cliente() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=TIMEOUT_S, transport=provedores.transporte_para_testes, follow_redirects=True)


async def baixar(url: str, token: Optional[str] = None) -> bytes:
    """Conteúdo de um blob (privado: com o token do store dono; público: sem token)."""
    cabecalhos = {"authorization": f"Bearer {token}"} if token else {}
    try:
        async with _cliente() as c:
            r = await c.get(url, headers=cabecalhos)
    except httpx.HTTPError as exc:
        raise ErroBlob(f"sem resposta ao baixar ({exc.__class__.__name__})") from exc
    if r.status_code == 404:
        raise ErroBlob("arquivo não encontrado na origem", 404)
    if r.status_code >= 400:
        raise ErroBlob(f"HTTP {r.status_code} ao baixar", r.status_code)
    return r.content


async def existe(token: str, pathname: str, acesso: Acesso) -> bool:
    try:
        async with _cliente() as c:
            r = await c.get(API, params={"url": url_de(token, pathname, acesso)},
                            headers={"authorization": f"Bearer {token}", "x-api-version": "12"})
    except httpx.HTTPError as exc:
        raise ErroBlob(f"sem resposta ao consultar ({exc.__class__.__name__})") from exc
    if r.status_code == 404:
        return False
    if r.status_code >= 400:
        raise ErroBlob(f"HTTP {r.status_code} ao consultar o destino", r.status_code)
    return True


async def enviar(token: str, pathname: str, conteudo: bytes, acesso: Acesso, content_type: Optional[str]) -> str:
    """Grava no store do token, no mesmo caminho (sobrescreve). Devolve a URL do blob."""
    cabecalhos = {"authorization": f"Bearer {token}", "x-api-version": "12", "x-vercel-blob-access": acesso,
                  "x-add-random-suffix": "0", "x-allow-overwrite": "1"}
    if content_type:
        cabecalhos["x-content-type"] = content_type
    try:
        async with _cliente() as c:
            r = await c.put(API + "/", params={"pathname": pathname}, headers=cabecalhos, content=conteudo)
    except httpx.HTTPError as exc:
        raise ErroBlob(f"sem resposta ao enviar ({exc.__class__.__name__})") from exc
    if r.status_code >= 400:
        raise ErroBlob(f"HTTP {r.status_code} ao enviar: {r.text[:200]}", r.status_code)
    return (r.json() or {}).get("url") or url_de(token, pathname, acesso)
