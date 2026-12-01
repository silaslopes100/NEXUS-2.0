"""Bloqueia as rotas da API de módulos desligados (404) e, com a licença suspensa, o resto (402).

Registrado **antes** do CORSMiddleware em ``main.py``: o CORS fica por fora e também responde
às respostas 404 daqui, e o preflight OPTIONS continua sendo tratado pelo CORS.
"""
from __future__ import annotations

import json
import re

from starlette.concurrency import run_in_threadpool
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.config import settings
from app.core.modulos import modulos_da_rota
from app.modules.instalacao.licenca import licenca_em_cache, situacao_atual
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


# ------------------------------------------------------------------ licença de uso

# Continuam funcionando com a licença suspensa: a própria instalação (config, marca, Console mandando a
# licença nova), a saúde e as rotas automáticas. Pagamentos dos alunos que chegam durante o bloqueio
# (webhooks e conciliação) não se perdem.
_LIVRES_COM_LICENCA_SUSPENSA = re.compile(
    r"^/(?:instalacao|health|financeiro/webhooks|financeiro/cron|chat/cron)(?:/|$)|^/$"
)
_CORPO_402 = json.dumps(
    {
        "detail": "O acesso à plataforma está suspenso. Procure a administração da instituição.",
        "codigo": "licenca_suspensa",
    },
    ensure_ascii=False,
).encode()


class LicencaMiddleware:
    """Com a licença suspensa (só quando LICENCA_OBRIGATORIA=1), a API responde 402 a tudo o mais."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not settings.LICENCA_OBRIGATORIA or scope.get("method") == "OPTIONS":
            await self.app(scope, receive, send)
            return
        if not _LIVRES_COM_LICENCA_SUSPENSA.match(scope.get("path", "")):
            carregada, _ = licenca_em_cache()
            situacao = situacao_atual() if carregada else await run_in_threadpool(situacao_atual)
            if situacao.bloqueada:
                await send(
                    {
                        "type": "http.response.start",
                        "status": 402,
                        "headers": [
                            (b"content-type", b"application/json; charset=utf-8"),
                            (b"content-length", str(len(_CORPO_402)).encode()),
                        ],
                    }
                )
                await send({"type": "http.response.body", "body": _CORPO_402})
                return
        await self.app(scope, receive, send)
