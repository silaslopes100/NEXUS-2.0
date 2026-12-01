"""Licença de uso da plataforma, emitida pelo Console.

A licença é um token ``base64url(payload).base64url(assinatura)``: o payload é um JSON com a validade
e a assinatura é Ed25519 da chave **privada** do Console sobre ``nexus-licenca-v1\\n`` + payload.
A instalação confere com a ``CONSOLE_PUBLIC_KEY`` que já tem; decide sozinha (sem depender do Console
no ar) e ninguém consegue forjar ou esticar a validade.

Situações (fuso de Brasília):

- ``ativa``: dentro da validade;
- ``aviso``: faltam ``aviso_dias`` ou menos para vencer (aviso aos administradores);
- ``carencia``: venceu há ``carencia_dias`` ou menos (aviso a todos);
- ``suspensa``: passou da carência, ou licença obrigatória e nenhuma recebida (acesso bloqueado).

Sem ``LICENCA_OBRIGATORIA`` a instalação nunca bloqueia (instalação original e as feitas à mão).
"""
from __future__ import annotations

import base64
import binascii
import json
import logging
import threading
import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Protocol

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from app.core.config import settings
from app.modules.instalacao.assinatura import carregar_chave_publica

logger = logging.getLogger(__name__)

DOMINIO = b"nexus-licenca-v1\n"
# Brasil sem horário de verão desde 2019: UTC-3 fixo (não depende de tzdata no servidor).
FUSO = timezone(timedelta(hours=-3), "America/Sao_Paulo")
CACHE_TTL_S = 60.0


class LicencaInvalida(Exception):
    """Token com assinatura errada, de outra instalação ou mal formado."""


class LicencaAntiga(Exception):
    """Número igual ou menor que o da licença atual (reenvio de uma licença velha)."""


@dataclass(frozen=True)
class Licenca:
    instalacao_id: str
    numero: int
    valida_ate: date
    carencia_dias: int
    aviso_dias: int
    plano: str
    emitida_em: str


@dataclass(frozen=True)
class Situacao:
    situacao: str  # ativa | aviso | carencia | suspensa
    obrigatoria: bool
    licenca: Optional[Licenca]

    @property
    def bloqueada(self) -> bool:
        return self.situacao == "suspensa"

    def publico(self, hoje: Optional[date] = None) -> Optional[Dict[str, Any]]:
        """O que vai no GET /instalacao/config (None quando a licença não é obrigatória)."""
        if not self.obrigatoria:
            return None
        if self.licenca is None:
            return {"situacao": self.situacao, "valida_ate": None, "dias_restantes": None, "suspensao_em": None}
        hoje = hoje or hoje_local()
        suspensao = self.licenca.valida_ate + timedelta(days=self.licenca.carencia_dias + 1)
        return {
            "situacao": self.situacao,
            "valida_ate": self.licenca.valida_ate.isoformat(),
            "dias_restantes": (self.licenca.valida_ate - hoje).days,
            "suspensao_em": suspensao.isoformat(),
        }


def hoje_local() -> date:
    return datetime.now(FUSO).date()


# ------------------------------------------------------------------ token


def _b64(dados: bytes) -> str:
    return base64.urlsafe_b64encode(dados).decode().rstrip("=")


def _de_b64(texto: str) -> bytes:
    return base64.urlsafe_b64decode(texto + "=" * (-len(texto) % 4))


def emitir_token(chave_privada: Ed25519PrivateKey, dados: Dict[str, Any]) -> str:
    """Assina uma licença (usado pelo Console e pelos testes)."""
    payload = json.dumps(dados, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    return f"{_b64(payload)}.{_b64(chave_privada.sign(DOMINIO + payload))}"


def ler_token(token: str, chave_publica: Optional[str] = None, instalacao_id: Optional[str] = None) -> Licenca:
    chave_publica = chave_publica if chave_publica is not None else settings.CONSOLE_PUBLIC_KEY
    instalacao_id = instalacao_id if instalacao_id is not None else settings.INSTALACAO_ID
    if not chave_publica or not instalacao_id:
        raise LicencaInvalida("Esta instalação não está vinculada a um Console.")
    try:
        parte_payload, parte_assinatura = token.strip().split(".")
        payload = _de_b64(parte_payload)
        carregar_chave_publica(chave_publica).verify(_de_b64(parte_assinatura), DOMINIO + payload)
        dados = json.loads(payload)
        licenca = Licenca(
            instalacao_id=str(dados["instalacao_id"]),
            numero=int(dados["numero"]),
            valida_ate=date.fromisoformat(str(dados["valida_ate"])),
            carencia_dias=max(0, int(dados.get("carencia_dias", 7))),
            aviso_dias=max(0, int(dados.get("aviso_dias", 15))),
            plano=str(dados.get("plano") or ""),
            emitida_em=str(dados.get("emitida_em") or ""),
        )
    except (InvalidSignature, binascii.Error, ValueError, KeyError, TypeError, AttributeError):
        raise LicencaInvalida("Licença com assinatura inválida ou mal formada.") from None
    if licenca.instalacao_id != instalacao_id:
        raise LicencaInvalida("A licença é de outra instalação.")
    if licenca.numero <= 0:
        raise LicencaInvalida("Número de licença inválido.")
    return licenca


def calcular_situacao(licenca: Optional[Licenca], obrigatoria: bool, hoje: date) -> Situacao:
    if not obrigatoria:
        return Situacao("ativa", False, licenca)
    if licenca is None:
        return Situacao("suspensa", True, None)
    dias = (licenca.valida_ate - hoje).days
    if dias >= 0:
        return Situacao("aviso" if dias <= licenca.aviso_dias else "ativa", True, licenca)
    return Situacao("carencia" if -dias <= licenca.carencia_dias else "suspensa", True, licenca)


# ------------------------------------------------------------------ persistência


class LicencaRepositoryInterface(Protocol):
    def obter(self) -> Optional[Dict[str, Any]]: ...

    def salvar(self, licenca: Licenca, token: str) -> bool:
        """Grava se o número for maior que o atual; False se já existe licença igual ou mais nova."""
        ...

    def historico(self, limite: int) -> List[Dict[str, Any]]: ...


class PostgresLicencaRepository:
    def obter(self) -> Optional[Dict[str, Any]]:
        from app.core.database import get_db_cursor

        with get_db_cursor() as cur:
            cur.execute("SELECT token, numero, valida_ate, recebida_em FROM instalacao_licenca WHERE id = 1")
            row = cur.fetchone()
        return dict(row) if row else None

    def salvar(self, licenca: Licenca, token: str) -> bool:
        from app.core.database import get_db_cursor

        with get_db_cursor() as cur:
            cur.execute(
                """
                INSERT INTO instalacao_licenca (id, token, numero, valida_ate, recebida_em)
                VALUES (1, %s, %s, %s, now())
                ON CONFLICT (id) DO UPDATE
                   SET token = EXCLUDED.token, numero = EXCLUDED.numero,
                       valida_ate = EXCLUDED.valida_ate, recebida_em = now()
                 WHERE instalacao_licenca.numero < EXCLUDED.numero
                RETURNING numero
                """,
                (token, licenca.numero, licenca.valida_ate),
            )
            if cur.fetchone() is None:
                return False
            cur.execute(
                "INSERT INTO instalacao_licenca_historico (numero, valida_ate, token) VALUES (%s, %s, %s)",
                (licenca.numero, licenca.valida_ate, token),
            )
        return True

    def historico(self, limite: int) -> List[Dict[str, Any]]:
        from app.core.database import get_db_cursor

        with get_db_cursor() as cur:
            cur.execute(
                "SELECT numero, valida_ate, recebida_em FROM instalacao_licenca_historico "
                "ORDER BY recebida_em DESC LIMIT %s",
                (limite,),
            )
            return [dict(r) for r in cur.fetchall()]


class InMemoryLicencaRepository:
    def __init__(self) -> None:
        self.atual: Optional[Dict[str, Any]] = None
        self.registros: List[Dict[str, Any]] = []

    def obter(self) -> Optional[Dict[str, Any]]:
        return dict(self.atual) if self.atual else None

    def salvar(self, licenca: Licenca, token: str) -> bool:
        if self.atual and self.atual["numero"] >= licenca.numero:
            return False
        self.atual = {"token": token, "numero": licenca.numero, "valida_ate": licenca.valida_ate}
        self.registros.append({"numero": licenca.numero, "valida_ate": licenca.valida_ate})
        return True

    def historico(self, limite: int) -> List[Dict[str, Any]]:
        return list(reversed(self.registros))[:limite]


_repo: Optional[LicencaRepositoryInterface] = None


def get_licenca_repository() -> LicencaRepositoryInterface:
    global _repo
    if _repo is None:
        _repo = PostgresLicencaRepository() if settings.PG_DSN else InMemoryLicencaRepository()
    return _repo


def set_licenca_repository(repo: Optional[LicencaRepositoryInterface]) -> None:
    global _repo
    _repo = repo
    invalidar_cache()


# ------------------------------------------------------------------ leitura com cache e gravação

_lock = threading.Lock()
# Cache da licença lida do banco (a situação é recalculada a cada chamada, pois depende da data).
_cache: Optional[Licenca] = None
_cache_carregado = False
_cache_ate = 0.0


def invalidar_cache() -> None:
    global _cache, _cache_carregado, _cache_ate
    with _lock:
        _cache, _cache_carregado, _cache_ate = None, False, 0.0


def _licenca_do_banco() -> Optional[Licenca]:
    row = get_licenca_repository().obter()
    if not row:
        return None
    return ler_token(row["token"])


def licenca_em_cache() -> tuple:
    """(carregada, licença) sem tocar no banco: uso no middleware assíncrono."""
    if _cache_carregado and time.monotonic() < _cache_ate:
        return True, _cache
    return False, None


def obter_licenca() -> Optional[Licenca]:
    global _cache, _cache_carregado, _cache_ate
    carregada, licenca = licenca_em_cache()
    if carregada:
        return licenca
    with _lock:
        if _cache_carregado and time.monotonic() < _cache_ate:
            return _cache
        try:
            licenca = _licenca_do_banco()
        except LicencaInvalida as exc:
            # Token gravado não confere mais (ex.: chave do Console trocada): trata como sem licença.
            logger.error("Licença gravada inválida: %s", exc)
            licenca = None
        except Exception as exc:  # banco fora do ar ou migração 041 ainda não aplicada
            logger.warning("Não foi possível ler a licença da instalação: %s", exc)
            # Falha de leitura não derruba a escola: mantém a última licença conhecida, se houver.
            licenca = _cache
            if licenca is None and settings.LICENCA_OBRIGATORIA:
                _cache_ate = time.monotonic() + 5  # tenta de novo logo
                _cache_carregado = True
                _cache = None
                return None
        _cache, _cache_carregado, _cache_ate = licenca, True, time.monotonic() + CACHE_TTL_S
        return licenca


def situacao_atual(hoje: Optional[date] = None) -> Situacao:
    if not settings.LICENCA_OBRIGATORIA:
        return Situacao("ativa", False, None)
    return calcular_situacao(obter_licenca(), True, hoje or hoje_local())


def salvar_licenca(token: str) -> Licenca:
    licenca = ler_token(token)
    if not get_licenca_repository().salvar(licenca, token.strip()):
        raise LicencaAntiga(f"A instalação já tem uma licença com número igual ou maior que {licenca.numero}.")
    invalidar_cache()
    return licenca
