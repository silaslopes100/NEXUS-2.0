"""Marca da instalação para textos gerados no backend (e-mails, PDFs, cobranças)."""
from __future__ import annotations

from app.modules.instalacao.schemas import Marca


def marca() -> Marca:
    from app.modules.instalacao.service import obter_config

    return obter_config().marca


def nome_plataforma() -> str:
    return marca().nome


def cabecalho_institucional() -> str:
    """"ETADEMP - NEXUS 2.0" (ou só o nome da plataforma, sem instituição)."""
    m = marca()
    return f"{m.instituicao} - {m.nome}" if m.instituicao else m.nome
