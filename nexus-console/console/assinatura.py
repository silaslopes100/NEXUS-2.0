"""Assinatura Ed25519 das requisições do Console para as instalações (protocolo ``nexus-console-v1``).

Espelha ``nexus-backend/app/modules/instalacao/assinatura.py`` (lado que verifica). O teste
``tests/test_assinatura_compat.py`` assina aqui e verifica com o código da instalação, para os dois
lados nunca divergirem.
"""
from __future__ import annotations

import base64
import hashlib
import time
from typing import Dict, Optional

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from console.config import config

VERSAO_PROTOCOLO = "nexus-console-v1"
HEADER_TIMESTAMP = "X-Nexus-Timestamp"
HEADER_ASSINATURA = "X-Nexus-Assinatura"


def mensagem(instalacao_id: str, metodo: str, caminho: str, timestamp: str, corpo: bytes) -> bytes:
    return "\n".join(
        [VERSAO_PROTOCOLO, instalacao_id, metodo.upper(), caminho, timestamp, hashlib.sha256(corpo).hexdigest()]
    ).encode()


def chave_privada() -> Ed25519PrivateKey:
    if not config.chave_privada:
        raise RuntimeError("CONSOLE_PRIVATE_KEY não configurado.")
    return Ed25519PrivateKey.from_private_bytes(base64.b64decode(config.chave_privada, validate=True))


def chave_publica_b64(chave: Optional[Ed25519PrivateKey] = None) -> str:
    """Valor a configurar em CONSOLE_PUBLIC_KEY na API de cada cliente."""
    return base64.b64encode((chave or chave_privada()).public_key().public_bytes_raw()).decode()


def assinar(instalacao_id: str, metodo: str, caminho: str, corpo: bytes = b"",
            chave: Optional[Ed25519PrivateKey] = None, timestamp: Optional[int] = None) -> Dict[str, str]:
    ts = str(int(time.time()) if timestamp is None else timestamp)
    sig = (chave or chave_privada()).sign(mensagem(instalacao_id, metodo, caminho, ts, corpo))
    return {HEADER_TIMESTAMP: ts, HEADER_ASSINATURA: base64.b64encode(sig).decode()}
