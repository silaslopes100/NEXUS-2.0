"""Senhas, TOTP, sessões e segredos guardados no banco."""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import struct
import time
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple
from urllib.parse import quote

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from cryptography.fernet import Fernet, InvalidToken

from console.config import config

_hasher = PasswordHasher()
# Usado quando o e-mail não existe, para a resposta levar o mesmo tempo (não revela contas).
_HASH_FALSO = _hasher.hash(secrets.token_urlsafe(16))

TOTP_PASSO_S = 30
TOTP_DIGITOS = 6
SENHA_MINIMA = 12


# ------------------------------------------------------------------ senhas


def hash_senha(senha: str) -> str:
    if len(senha) < SENHA_MINIMA:
        raise ValueError(f"A senha deve ter pelo menos {SENHA_MINIMA} caracteres.")
    return _hasher.hash(senha)


def conferir_senha(senha: str, hash_: Optional[str]) -> bool:
    try:
        return _hasher.verify(hash_ or _HASH_FALSO, senha) and hash_ is not None
    except (VerificationError, InvalidHashError):
        return False


# ------------------------------------------------------------------ TOTP (RFC 6238)


def novo_segredo_totp() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def _codigo(segredo: str, passo: int) -> str:
    chave = base64.b32decode(segredo + "=" * (-len(segredo) % 8), casefold=True)
    digest = hmac.new(chave, struct.pack(">Q", passo), hashlib.sha1).digest()
    deslocamento = digest[-1] & 0x0F
    numero = struct.unpack(">I", digest[deslocamento:deslocamento + 4])[0] & 0x7FFFFFFF
    return str(numero % 10 ** TOTP_DIGITOS).zfill(TOTP_DIGITOS)


def codigo_totp(segredo: str, instante: Optional[float] = None) -> str:
    return _codigo(segredo, int((time.time() if instante is None else instante) // TOTP_PASSO_S))


def conferir_totp(segredo: str, codigo: str, ultimo_passo: int, instante: Optional[float] = None) -> Optional[int]:
    """Passo aceito (para gravar e impedir reuso) ou None. Tolera 1 passo de diferença de relógio."""
    codigo = (codigo or "").replace(" ", "")
    if not (codigo.isdigit() and len(codigo) == TOTP_DIGITOS):
        return None
    atual = int((time.time() if instante is None else instante) // TOTP_PASSO_S)
    for passo in (atual - 1, atual, atual + 1):
        if passo > ultimo_passo and hmac.compare_digest(_codigo(segredo, passo), codigo):
            return passo
    return None


def uri_totp(segredo: str, email: str) -> str:
    """otpauth:// para cadastrar no app autenticador (Google Authenticator, 1Password...)."""
    return f"otpauth://totp/NEXUS%20Console:{quote(email)}?secret={segredo}&issuer=NEXUS%20Console&digits=6&period=30"


# ------------------------------------------------------------------ segredos no banco


def _fernet() -> Fernet:
    if not config.segredos_chave:
        raise RuntimeError("CONSOLE_SECRETS_KEY não configurado.")
    return Fernet(config.segredos_chave.encode())


def cifrar(texto: str) -> str:
    return _fernet().encrypt(texto.encode()).decode()


def decifrar(texto: str) -> str:
    try:
        return _fernet().decrypt(texto.encode()).decode()
    except InvalidToken as exc:
        raise RuntimeError("Não foi possível decifrar um segredo (CONSOLE_SECRETS_KEY mudou?).") from exc


# ------------------------------------------------------------------ sessões

COOKIE_SESSAO = "console_sessao"


def _segredo_jwt() -> str:
    if config.jwt_segredo:
        return config.jwt_segredo
    if config.producao:
        raise RuntimeError("CONSOLE_JWT_SECRET não configurado.")
    return "desenvolvimento-apenas-" + "x" * 32


def emitir_sessao(operador_id: str, sessao_versao: int) -> Tuple[str, datetime]:
    expira = datetime.now(timezone.utc) + timedelta(hours=config.sessao_horas)
    token = jwt.encode(
        {"sub": operador_id, "sv": sessao_versao, "exp": expira, "iat": datetime.now(timezone.utc)},
        _segredo_jwt(),
        algorithm="HS256",
    )
    return token, expira


def ler_sessao(token: Optional[str]) -> Optional[Tuple[str, int]]:
    if not token:
        return None
    try:
        dados = jwt.decode(token, _segredo_jwt(), algorithms=["HS256"], options={"require": ["exp", "sub"]})
    except jwt.PyJWTError:
        return None
    return str(dados["sub"]), int(dados.get("sv", 0))
