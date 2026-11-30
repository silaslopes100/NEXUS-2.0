"""Leitura (com cache) e gravação da configuração da instalação."""
from __future__ import annotations

import logging
import threading
import time
from typing import Optional

from pydantic import ValidationError

from app.modules.instalacao.repository import get_instalacao_repository
from app.modules.instalacao.schemas import InstalacaoConfig

logger = logging.getLogger(__name__)

# Em serverless cada instância tem o seu cache: uma publicação do Console chega a todas
# em no máximo este intervalo.
CACHE_TTL_S = 60.0

_lock = threading.Lock()
_cache: Optional[InstalacaoConfig] = None
_cache_ate = 0.0


class VersaoDesatualizada(Exception):
    """A config enviada não é mais nova que a gravada (replay ou publicação fora de ordem)."""


def config_em_cache() -> Optional[InstalacaoConfig]:
    """Config ainda válida no cache, sem tocar no banco (uso no middleware assíncrono)."""
    return _cache if _cache is not None and time.monotonic() < _cache_ate else None


def obter_config() -> InstalacaoConfig:
    global _cache, _cache_ate
    atual = config_em_cache()
    if atual is not None:
        return atual
    with _lock:
        atual = config_em_cache()
        if atual is not None:
            return atual
        try:
            row = get_instalacao_repository().obter()
            cfg = InstalacaoConfig.model_validate({**row["config"], "versao": row["versao"]}) if row else InstalacaoConfig()
        except (ValidationError, KeyError, TypeError) as exc:
            # Config gravada incompatível com esta versão do código: mantém a última boa.
            logger.error("Configuração da instalação inválida; usando a última válida: %s", exc)
            cfg = _cache or InstalacaoConfig()
        except Exception as exc:  # banco fora do ar ou migração 040 ainda não aplicada
            logger.warning("Não foi possível ler a configuração da instalação: %s", exc)
            cfg = _cache or InstalacaoConfig()
        _cache, _cache_ate = cfg, time.monotonic() + CACHE_TTL_S
        return cfg


def invalidar_cache() -> None:
    global _cache, _cache_ate
    with _lock:
        _cache, _cache_ate = None, 0.0


def salvar_config(nova: InstalacaoConfig, origem: str = "console") -> InstalacaoConfig:
    if nova.versao <= 0:
        raise VersaoDesatualizada("A versão da configuração deve ser maior que zero.")
    dados = nova.model_dump(exclude={"versao"})
    if not get_instalacao_repository().salvar(nova.versao, dados, origem):
        raise VersaoDesatualizada(
            f"A instalação já tem uma configuração com versão igual ou maior que {nova.versao}."
        )
    invalidar_cache()
    return obter_config()
