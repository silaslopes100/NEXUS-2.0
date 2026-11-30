"""Assinatura Ed25519 das requisições do Console para a instalação.

A instalação guarda só a chave **pública** do Console (``CONSOLE_PUBLIC_KEY``). Cada requisição
administrativa leva:

- ``X-Nexus-Timestamp``: segundos Unix; recusada fora de ±5 min (limita replay);
- ``X-Nexus-Assinatura``: base64 da assinatura de :func:`mensagem`.

A mensagem inclui o ``INSTALACAO_ID``, o método, o caminho e o SHA-256 do corpo: uma requisição
assinada para um cliente não vale para outro, nem para outra rota ou outro conteúdo.
"""
from __future__ import annotations

import base64
import binascii
import hashlib
import time
from typing import Optional

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import load_pem_public_key
from fastapi import HTTPException, Request, status

from app.core.config import settings

VERSAO_PROTOCOLO = "nexus-console-v1"
TOLERANCIA_S = 300
HEADER_TIMESTAMP = "X-Nexus-Timestamp"
HEADER_ASSINATURA = "X-Nexus-Assinatura"


def mensagem(instalacao_id: str, metodo: str, caminho: str, timestamp: str, corpo: bytes) -> bytes:
    return "\n".join(
        [VERSAO_PROTOCOLO, instalacao_id, metodo.upper(), caminho, timestamp, hashlib.sha256(corpo).hexdigest()]
    ).encode()


def carregar_chave_publica(texto: str) -> Ed25519PublicKey:
    texto = texto.strip()
    if texto.startswith("-----BEGIN"):
        chave = load_pem_public_key(texto.encode())
        if not isinstance(chave, Ed25519PublicKey):
            raise ValueError("CONSOLE_PUBLIC_KEY não é uma chave Ed25519")
        return chave
    return Ed25519PublicKey.from_public_bytes(base64.b64decode(texto, validate=True))


def assinar(
    chave_privada: Ed25519PrivateKey,
    instalacao_id: str,
    metodo: str,
    caminho: str,
    corpo: bytes,
    timestamp: Optional[int] = None,
) -> dict:
    """Headers de uma requisição assinada (usado pelo Console, pelo script de publicação e pelos testes)."""
    ts = str(int(time.time()) if timestamp is None else timestamp)
    sig = chave_privada.sign(mensagem(instalacao_id, metodo, caminho, ts, corpo))
    return {HEADER_TIMESTAMP: ts, HEADER_ASSINATURA: base64.b64encode(sig).decode()}


def _recusar(detalhe: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=detalhe)


async def exigir_console(request: Request) -> None:
    """Dependência FastAPI: só deixa passar requisições assinadas pelo Console."""
    if not settings.CONSOLE_PUBLIC_KEY or not settings.INSTALACAO_ID:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Esta instalação não está vinculada a um Console (CONSOLE_PUBLIC_KEY/INSTALACAO_ID).",
        )
    ts = request.headers.get(HEADER_TIMESTAMP, "")
    assinatura = request.headers.get(HEADER_ASSINATURA, "")
    if not ts.isdigit() or not assinatura:
        raise _recusar("Requisição sem assinatura do Console.")
    if abs(time.time() - int(ts)) > TOLERANCIA_S:
        raise _recusar("Assinatura expirada. Confira o relógio do servidor do Console.")
    try:
        chave = carregar_chave_publica(settings.CONSOLE_PUBLIC_KEY)
        chave.verify(
            base64.b64decode(assinatura, validate=True),
            mensagem(settings.INSTALACAO_ID, request.method, request.url.path, ts, await request.body()),
        )
    except (InvalidSignature, binascii.Error, ValueError):
        raise _recusar("Assinatura do Console inválida.") from None
