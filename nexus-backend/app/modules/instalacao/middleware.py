"""Bloqueia as rotas da API de módulos desligados nesta instalação (404).

Registrado **antes** do CORSMiddleware em ``main.py``: o CORS fica por fora e também responde
às respostas 404 daqui, e o preflight OPTIONS continua sendo tratado pelo CORS.
"""
from __future__ import annotations

import json

from starlette.concurrency import run_in_threadpool
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.modulos import modulos_da_rota
from app.modules.instalacao.service import config_em_cache, obter_config

_CORPO_404 = json.dumps({"detail": "Recurso não disponível nesta instalação."}).encode()


class ModulosMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        modulos = modulos_da_rota(scope.get("path", ""))
        if modulos:
            # Só vai ao banco quando o cache expirou (1x por minuto por instância), fora do event loop.
            cfg = config_em_cache() or await run_in_threadpool(obter_config)
            if any(not cfg.modulo_ativo(m) for m in modulos):
                await send(
                    {
                        "type": "http.response.start",
                        "status": 404,
                        "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(_CORPO_404)).encode())],
                    }
                )
                await send({"type": "http.response.body", "body": _CORPO_404})
                return
        await self.app(scope, receive, send)
