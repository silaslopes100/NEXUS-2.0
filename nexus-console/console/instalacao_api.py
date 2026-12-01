"""Chamadas do Console à API de uma instalação do NEXUS (públicas e assinadas)."""
from __future__ import annotations

import json
from typing import Any, Dict, Optional
from urllib.parse import urlparse

import httpx

from console.assinatura import assinar

# Testes trocam por um transporte que fala direto com o app do NEXUS (httpx.ASGITransport).
transporte_para_testes: Optional[httpx.AsyncBaseTransport] = None
TIMEOUT_S = 30.0


class ErroInstalacao(Exception):
    def __init__(self, mensagem: str, status: Optional[int] = None):
        super().__init__(mensagem)
        self.status = status


def _mensagem_de_erro(resposta: httpx.Response) -> str:
    try:
        detalhe = resposta.json().get("detail")
    except (ValueError, AttributeError):
        detalhe = resposta.text[:300]
    if isinstance(detalhe, list):  # erros de validação do FastAPI
        detalhe = "; ".join(str(e.get("msg", e)).removeprefix("Value error, ") for e in detalhe)
    if resposta.status_code == 401:
        return ("A instalação recusou a assinatura do Console. Confira CONSOLE_PUBLIC_KEY e INSTALACAO_ID "
                f"na API do cliente. ({detalhe})")
    return f"{detalhe}"


class ClienteInstalacao:
    def __init__(self, api_url: str, instalacao_id: str):
        self.api_url = api_url.rstrip("/")
        self.instalacao_id = instalacao_id
        self._prefixo = urlparse(self.api_url).path.rstrip("/")

    def _cliente(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(base_url=self.api_url, timeout=TIMEOUT_S, transport=transporte_para_testes)

    async def _requisicao(self, metodo: str, caminho: str, corpo: bytes = b"", assinada: bool = False,
                          content_type: str = "application/json", params: Optional[Dict[str, str]] = None) -> Any:
        headers: Dict[str, str] = {}
        if assinada:
            headers.update(assinar(self.instalacao_id, metodo, self._prefixo + caminho, corpo))
        if corpo:
            headers["Content-Type"] = content_type
        try:
            async with self._cliente() as cliente:
                resposta = await cliente.request(metodo, caminho, content=corpo or None, headers=headers, params=params)
        except httpx.HTTPError as exc:
            raise ErroInstalacao(f"Instalação inacessível em {self.api_url}: {exc.__class__.__name__}") from exc
        if resposta.status_code >= 400:
            raise ErroInstalacao(_mensagem_de_erro(resposta), resposta.status_code)
        return resposta.json()

    # -------------------------------------------------------------- públicas

    async def catalogo(self) -> Dict[str, Any]:
        return await self._requisicao("GET", "/instalacao/catalogo")

    async def config_publica(self) -> Dict[str, Any]:
        return await self._requisicao("GET", "/instalacao/config")

    # -------------------------------------------------------------- assinadas

    async def status(self) -> Dict[str, Any]:
        return await self._requisicao("GET", "/instalacao/status", assinada=True)

    async def enviar_asset(self, tipo: str, conteudo: bytes, fundo: str = "#0B0F19") -> Dict[str, Any]:
        params = {"fundo": fundo} if tipo == "icone" else None
        caminho = f"/instalacao/assets/{tipo}"
        # Os parâmetros de consulta não entram na assinatura (o protocolo assina só o caminho).
        return await self._requisicao("PUT", caminho, conteudo, assinada=True,
                                      content_type="application/octet-stream", params=params)

    async def publicar_config(self, dados: Dict[str, Any]) -> Dict[str, Any]:
        corpo = json.dumps(dados, ensure_ascii=False).encode()
        return await self._requisicao("PUT", "/instalacao/config", corpo, assinada=True)

    async def enviar_licenca(self, token: str) -> Dict[str, Any]:
        corpo = json.dumps({"token": token}).encode()
        return await self._requisicao("PUT", "/instalacao/licenca", corpo, assinada=True)
