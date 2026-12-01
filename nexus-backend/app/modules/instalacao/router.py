"""Endpoints da configuração white-label da instalação.

Públicos (sem login): config da marca/módulos, catálogo e arquivos de logo/ícone.
Administrativos: só com assinatura do Console (``exigir_console``), nunca pelo admin do cliente.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status

from app.core.config import settings
from app.core.modulos import catalogo_publico
from app.modules.instalacao import assets
from app.modules.instalacao.assinatura import exigir_console
from app.modules.instalacao.licenca import (
    LicencaAntiga, LicencaInvalida, obter_licenca, salvar_licenca, situacao_atual,
)
from app.modules.instalacao.repository import get_instalacao_repository
from app.modules.instalacao.schemas import ConfigPublica, InstalacaoConfig, LicencaEnvio, TipoAsset, config_publica
from app.modules.instalacao.service import VersaoDesatualizada, obter_config, salvar_config

router = APIRouter(prefix="/instalacao", tags=["Instalação (white-label)"])


@router.get("/config", response_model=ConfigPublica, summary="Marca, tema e módulos ativos (público)")
async def get_config(response: Response) -> ConfigPublica:
    situacao = situacao_atual()
    # Com licença, o desbloqueio após o pagamento precisa aparecer na hora: sem cache no navegador.
    response.headers["Cache-Control"] = "no-cache" if situacao.obrigatoria else "public, max-age=60"
    publica = config_publica(obter_config())
    publica.licenca = situacao.publico()
    return publica


@router.get("/catalogo", summary="Catálogo de perfis, módulos e edições desta versão (público)")
async def get_catalogo() -> Dict[str, Any]:
    return catalogo_publico()


@router.get("/assets/{nome}", summary="Logo/ícone enviado pelo Console (público, cache imutável)")
async def get_asset(nome: str) -> Response:
    conteudo = await assets.ler(nome)
    return Response(
        content=conteudo,
        media_type=assets.media_type(nome),
        headers={"Cache-Control": "public, max-age=31536000, immutable"},
    )


@router.put(
    "/config",
    response_model=ConfigPublica,
    dependencies=[Depends(exigir_console)],
    summary="Publica uma nova versão da configuração (somente Console)",
)
async def put_config(dados: InstalacaoConfig) -> ConfigPublica:
    try:
        return config_publica(salvar_config(dados))
    except VersaoDesatualizada as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from None


@router.put(
    "/assets/{tipo}",
    dependencies=[Depends(exigir_console)],
    summary="Envia logo, logo negativo ou ícone (corpo = bytes da imagem; somente Console)",
)
async def put_asset(
    tipo: TipoAsset,
    request: Request,
    fundo: str = Query("#0B0F19", description="Cor de fundo dos ícones com fundo sólido (#RRGGBB)"),
) -> Dict[str, Any]:
    corpo = await request.body()
    if tipo == "icone":
        gerados = assets.preparar_icones(corpo, fundo)
        icones: Dict[str, str] = {}
        for chave, conteudo in gerados.items():
            nome = assets.nome_asset(chave, conteudo, "ico" if chave == "favicon" else "png")
            await assets.gravar(nome, conteudo)
            icones[chave] = nome
        return {"tipo": tipo, "icones": icones}

    _, conteudo = assets.preparar_logo(corpo)
    nome = assets.nome_asset(tipo.replace("_", "-"), conteudo)
    await assets.gravar(nome, conteudo)
    return {"tipo": tipo, "arquivo": nome}


@router.put(
    "/licenca",
    dependencies=[Depends(exigir_console)],
    summary="Grava uma nova licença de uso assinada pelo Console (somente Console)",
)
async def put_licenca(dados: LicencaEnvio) -> Dict[str, Any]:
    try:
        licenca = salvar_licenca(dados.token)
    except LicencaInvalida as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from None
    except LicencaAntiga as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from None
    situacao = situacao_atual()
    return {"numero": licenca.numero, "valida_ate": licenca.valida_ate.isoformat(),
            "obrigatoria": situacao.obrigatoria, "situacao": situacao.situacao}


def _licenca_status() -> Dict[str, Any]:
    situacao = situacao_atual()
    try:
        licenca = obter_licenca()
    except Exception:
        licenca = None
    return {
        "obrigatoria": situacao.obrigatoria,
        "situacao": situacao.situacao,
        "numero": licenca.numero if licenca else None,
        "valida_ate": licenca.valida_ate.isoformat() if licenca else None,
    }


def _migracoes_aplicadas() -> Optional[list]:
    """Migrações registradas (tabela criada pelo scripts/migrar.py); None se ainda não existir."""
    if not settings.PG_DSN:
        return None
    from app.core.database import get_db_cursor

    try:
        with get_db_cursor() as cur:
            cur.execute("SELECT to_regclass('schema_migrations') IS NOT NULL AS existe")
            if not cur.fetchone()["existe"]:
                return None
            cur.execute("SELECT nome FROM schema_migrations ORDER BY nome")
            return [r["nome"] for r in cur.fetchall()]
    except Exception:
        return None


@router.get("/status", dependencies=[Depends(exigir_console)], summary="Saúde e versões (somente Console)")
async def get_status() -> Dict[str, Any]:
    cfg = obter_config()
    return {
        "instalacao_id": settings.INSTALACAO_ID,
        "versao_app": settings.APP_VERSION,
        "versao_config": cfg.versao,
        "edicao": cfg.edicao,
        "migracoes": _migracoes_aplicadas(),
        "historico": get_instalacao_repository().historico(10),
        "licenca": _licenca_status(),
    }
