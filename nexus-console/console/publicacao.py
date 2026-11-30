"""Publicação de uma versão da configuração na instalação do cliente."""
from __future__ import annotations

import logging
from typing import Any, Dict, Optional

import httpx

from console import repositorio as repo
from console.instalacao_api import ClienteInstalacao, ErroInstalacao
from console.seguranca import decifrar

logger = logging.getLogger(__name__)

# Fundo dos ícones com fundo sólido (apple-touch, maskable) = cor da página no tema padrão.
FUNDO_ICONE = {"escuro": "#0B0F19", "claro": "#F3EFE6"}


class ErroPublicacao(Exception):
    pass


def estaticos(dados: Dict[str, Any]) -> Dict[str, Any]:
    """O que vai para os arquivos gerados no build do frontend (título, manifest, ícones, offline)."""
    marca, tema = dados.get("marca", {}), dados.get("tema", {})
    return {
        "nome": marca.get("nome"),
        "nome_curto": marca.get("nome_curto"),
        "subtitulo": marca.get("subtitulo"),
        "padrao": tema.get("padrao"),
        "cor_destaque": tema.get("cor_destaque"),
        "icone": (dados.get("logos") or {}).get("icone"),
    }


async def disparar_deploy_hook(url: str) -> None:
    """Deploy Hook da Vercel: um POST na URL secreta gera novo build do frontend do cliente."""
    async with httpx.AsyncClient(timeout=20) as cliente:
        resposta = await cliente.post(url)
        resposta.raise_for_status()


async def publicar(cliente_id: str, versao: int, operador_id: Optional[str], ip: Optional[str]) -> Dict[str, Any]:
    inst = repo.instalacao(cliente_id)
    if not inst:
        raise ErroPublicacao("Cadastre a instalação do cliente (URL da API e INSTALACAO_ID) antes de publicar.")
    cfg = repo.config(cliente_id, versao)
    if not cfg:
        raise ErroPublicacao(f"Versão {versao} não encontrada.")
    dados: Dict[str, Any] = cfg["dados"]
    logos_ids: Dict[str, Optional[str]] = dados.get("logos") or {}
    api = ClienteInstalacao(inst["api_url"], inst["instalacao_id"])

    try:
        remota = await api.config_publica()
        versao_instalacao = max(int(remota.get("versao", 0)), repo.maior_versao_instalacao(cliente_id)) + 1

        logos: Dict[str, Any] = {"icones": {}}
        for tipo in ("logo", "logo_negativo", "icone"):
            asset_id = logos_ids.get(tipo)
            if not asset_id:
                continue
            arquivo = repo.asset(cliente_id, asset_id)
            if not arquivo:
                raise ErroPublicacao(f"Arquivo de {tipo} não encontrado no Console.")
            fundo = FUNDO_ICONE.get(dados["tema"].get("padrao", "escuro"), FUNDO_ICONE["escuro"])
            resposta = await api.enviar_asset(tipo, arquivo["conteudo"], fundo)
            if tipo == "icone":
                logos["icones"] = resposta["icones"]
            else:
                logos[tipo] = resposta["arquivo"]

        corpo = {
            "versao": versao_instalacao,
            "edicao": dados["edicao"],
            "marca": dados["marca"],
            "tema": dados["tema"],
            "logos": logos,
            "modulos_ativos": dados["modulos_ativos"],
            "perfis_ativos": dados["perfis_ativos"],
        }
        publicada = await api.publicar_config(corpo)
    except (ErroInstalacao, ErroPublicacao) as exc:
        repo.marcar_falha(str(cfg["id"]), str(exc))
        repo.auditar(operador_id, "publicacao_falhou", cliente_id, {"versao": versao, "erro": str(exc)}, ip)
        raise ErroPublicacao(str(exc)) from exc

    anterior = repo.ultima_publicada(cliente_id)
    precisa_redeploy = anterior is None or estaticos(anterior["dados"]) != estaticos(dados)
    redeploy = False
    erro_redeploy = None
    if precisa_redeploy and inst.get("deploy_hook_cripto"):
        try:
            await disparar_deploy_hook(decifrar(inst["deploy_hook_cripto"]))
            redeploy = True
        except Exception as exc:  # a configuração já foi publicada; só o novo build ficou para depois
            erro_redeploy = f"{exc.__class__.__name__}"
            logger.warning("Deploy hook do cliente %s falhou: %s", cliente_id, exc)

    repo.marcar_publicada(str(cfg["id"]), versao_instalacao, operador_id, redeploy)
    repo.auditar(operador_id, "config_publicada", cliente_id, {
        "versao": versao, "versao_instalacao": versao_instalacao, "redeploy_disparado": redeploy,
        "erro_redeploy": erro_redeploy,
    }, ip)
    return {
        "versao": versao,
        "versao_instalacao": versao_instalacao,
        "precisa_redeploy": precisa_redeploy,
        "redeploy_disparado": redeploy,
        "erro_redeploy": erro_redeploy,
        "config": publicada,
    }
