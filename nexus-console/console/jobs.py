"""Tarefas em passos: provisionar um cliente novo e atualizar a versão do NEXUS dos clientes.

Cada chamada a :func:`avancar` executa passos até esgotar um orçamento de tempo (cabe no limite de
uma função da Vercel) ou até um passo pedir para esperar (deploy em andamento) ou pedir uma ação
manual do operador. Quem chama: a tela (enquanto o operador acompanha) e o cron do Console.

Todo passo é idempotente: grava em ``dados`` o que criou e, numa nova tentativa, reaproveita. Um erro
deixa a tarefa como ``falhou`` no mesmo passo; "tentar de novo" continua dali.
"""
from __future__ import annotations

import json
import logging
import secrets
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Awaitable, Callable, Dict, List, Optional

import httpx
import psycopg2
from cryptography.fernet import Fernet
from starlette.concurrency import run_in_threadpool

from console import nexus_db, publicacao
from console import repositorio as repo
from console.assinatura import chave_publica_b64
from console.config import config
from console.instalacao_api import ClienteInstalacao, ErroInstalacao
from console.provedores import ErroProvedor, NeonApi, VercelApi, variaveis
from console.seguranca import cifrar, decifrar

logger = logging.getLogger(__name__)

ORCAMENTO_S = 25.0
# Tempo por chamada do passo de cópia de arquivos (o resto fica para a próxima chamada, da tela ou do cron).
ORCAMENTO_ARQUIVOS_S = 15.0
LIMITE_DEPLOY_MIN = 25

PASSOS: Dict[str, List[str]] = {
    "provisionamento": [
        "banco", "esquema", "carga", "projeto_api", "projeto_front", "dominios", "variaveis", "blob", "arquivos",
        "deploy_api", "aguardar_api", "conectar", "configuracao", "deploy_front", "aguardar_front", "licenca", "verificar",
    ],
    "atualizacao": ["migrar", "deploy_api", "aguardar_api", "deploy_front", "aguardar_front", "verificar"],
    # Carga inicial executada à parte, numa instalação que já existe ("Executar carga agora").
    "carga": ["carga", "arquivos"],
}

TITULOS = {
    "banco": "Criar o banco (Neon)",
    "esquema": "Criar as tabelas e o administrador",
    "carga": "Carga inicial da base atual (polo e cursos)",
    "arquivos": "Copiar os arquivos da carga (materiais e AVA)",
    "projeto_api": "Criar o projeto da API (Vercel)",
    "projeto_front": "Criar o projeto do frontend (Vercel)",
    "dominios": "Endereços e domínios",
    "variaveis": "Variáveis de ambiente",
    "blob": "Armazenamento de arquivos (manual)",
    "deploy_api": "Publicar a API",
    "aguardar_api": "Aguardar a API ficar no ar",
    "conectar": "Conectar ao Console",
    "configuracao": "Aplicar marca, tema e módulos",
    "deploy_front": "Publicar o frontend",
    "aguardar_front": "Aguardar o frontend ficar no ar",
    "licenca": "Emitir a licença de uso",
    "verificar": "Verificação final",
    "migrar": "Aplicar migrações do banco",
}


class ErroPasso(Exception):
    pass


@dataclass
class Contexto:
    job: Dict[str, Any]
    cliente: Dict[str, Any]
    dados: Dict[str, Any]
    segredos: Dict[str, Any]
    eventos: List[tuple] = field(default_factory=list)

    @property
    def passo(self) -> str:
        return self.job["passo"]

    @property
    def parametros(self) -> Dict[str, Any]:
        return self.dados.get("parametros", {})

    def log(self, mensagem: str, nivel: str = "info") -> None:
        self.eventos.append((self.passo, nivel, mensagem))


PassoFn = Callable[[Contexto], Awaitable[str]]


# Injetáveis nos testes.
def provedores() -> tuple:
    return NeonApi(config.neon_token, config.neon_org_id), VercelApi(config.vercel_token, config.vercel_team_id)


async def checar_frontend(url: str) -> str:
    """HTML da página inicial do frontend publicado."""
    async with httpx.AsyncClient(timeout=30, follow_redirects=True) as cliente:
        resposta = await cliente.get(url)
        resposta.raise_for_status()
        return resposta.text


def _nomes(slug: str) -> Dict[str, str]:
    return {"api": f"nexus-{slug}-api", "front": f"nexus-{slug}"}


def _agora() -> float:
    return datetime.now(timezone.utc).timestamp()


# ------------------------------------------------------------------ passos do provisionamento


async def _banco(ctx: Contexto) -> str:
    if ctx.dados.get("neon_projeto_id"):
        return "ok"
    neon, _ = provedores()
    nome = _nomes(ctx.cliente["slug"])["front"]
    criado = await neon.criar_projeto(nome, ctx.parametros.get("regiao") or config.neon_regiao, config.neon_pg_versao)
    ctx.dados["neon_projeto_id"] = criado.projeto_id
    ctx.segredos.update(dsn=criado.dsn, dsn_direto=criado.dsn_direto)
    ctx.log(f"Projeto Neon {nome} criado ({criado.projeto_id}).")
    return "ok"


async def _esquema(ctx: Contexto) -> str:
    migrar = nexus_db.migrar()
    dsn = ctx.segredos["dsn_direto"]
    try:
        situacao = await run_in_threadpool(migrar.situacao, dsn)
    except migrar.ErroMigracao as exc:
        if "vazio" not in str(exc):
            raise ErroPasso(str(exc)) from exc
        situacao = None
    except psycopg2.OperationalError as exc:
        # Banco recém-criado pode levar alguns segundos para aceitar conexões.
        ctx.dados["esperas_banco"] = ctx.dados.get("esperas_banco", 0) + 1
        if ctx.dados["esperas_banco"] > 20:
            raise ErroPasso(f"O banco não aceitou conexões: {exc}") from exc
        ctx.log("Banco ainda iniciando; nova tentativa em instantes.")
        return "aguardar"
    if situacao is not None:
        ctx.log(f"Banco já criado numa tentativa anterior ({len(situacao.aplicadas)} migrações registradas).")
        return "ok"
    p = ctx.parametros
    nome, _, sobrenome = p["admin_nome"].strip().partition(" ")
    criado = await run_in_threadpool(migrar.criar_banco_novo, dsn, nome, p["admin_email"], sobrenome, lambda _m: None)
    ctx.segredos["convite_token"] = criado.convite_token
    ctx.dados["admin_email"] = criado.admin_email
    ctx.log(f"Tabelas criadas (base até {migrar.ultima_da_base()}) e administrador {criado.admin_email} convidado.")
    for nome_migracao in criado.migracoes_posteriores:
        ctx.log(f"Migração aplicada: {nome_migracao}")
    return "ok"


def _prefixo_matricula(cliente_id: str, tipo_job: str) -> str:
    """Prefixo das matrículas (marca.prefixo_codigos) que a instalação usa.

    No provisionamento vale a última configuração salva (é ela que o passo "configuracao" publica); numa
    instalação existente, a publicada (a que está valendo lá). Sem configuração, o padrão do NEXUS.
    """
    cfg = (repo.ultima_publicada(cliente_id) if tipo_job != "provisionamento" else None) or repo.config(cliente_id)
    dados = (cfg or {}).get("dados") or {}
    return ((dados.get("marca") or {}).get("prefixo_codigos") or "NX").strip().upper()


async def _carga(ctx: Contexto) -> str:
    """Copia da base atual do NEXUS o que a aba "Carga inicial" do cliente pede (polo, cursos)."""
    from console import carga

    if ctx.dados.get("carga") is not None:
        return "ok"
    dsn = ctx.segredos.get("dsn_direto")
    if not dsn:
        inst = await run_in_threadpool(repo.instalacao, str(ctx.cliente["id"]))
        if not inst or not inst.get("dsn_cripto"):
            raise ErroPasso("Instalação sem banco registrado no Console (criada à mão): não dá para carregar daqui.")
        dsn = decifrar(inst["dsn_cripto"])
    salvo = await run_in_threadpool(repo.carga_inicial, str(ctx.cliente["id"]))
    parametros = carga.normalizar(salvo["parametros"]) if salvo else carga.vazio()
    if not carga.tem_carga(parametros):
        ctx.log("Sem carga inicial definida para este cliente; a instalação começa vazia.")
        ctx.dados["carga"] = {}
        return "ok"
    prefixo = await run_in_threadpool(_prefixo_matricula, str(ctx.cliente["id"]), ctx.job["tipo"])
    try:
        resultado = await run_in_threadpool(carga.executar, config.nexus_origem_dsn, dsn,
                                            parametros, ctx.log, prefixo)
    except carga.ErroCarga as exc:
        raise ErroPasso(str(exc)) from exc
    ctx.dados["carga"] = resultado
    ctx.dados["carga_parametros"] = parametros
    total = sum(r["inseridos"] for r in resultado.values())
    ctx.log(f"Carga inicial concluída: {total} registro(s) em {len(resultado)} tabela(s).")
    return "ok"


async def _tokens_destino(ctx: Contexto, precisa: Dict[str, bool]) -> tuple:
    """Tokens dos stores do Blob da instalação, lidos das variáveis do projeto da API (uma vez, guardados cifrados)."""
    faltando = [nome for nome, chave, uso in (("BLOB_READ_WRITE_TOKEN", "blob_privado", "privado"),
                                               ("CHAT_BLOB_READ_WRITE_TOKEN", "blob_publico", "publico"))
                if precisa[uso] and not ctx.segredos.get(chave)]
    if faltando:
        projeto = ctx.dados.get("vercel_api_projeto_id")
        if not projeto:
            inst = await run_in_threadpool(repo.instalacao, str(ctx.cliente["id"]))
            projeto = (inst or {}).get("vercel_api_projeto_id")
        if not projeto:
            raise ErroPasso("Instalação sem projeto da API registrado no Console: não dá para ler os tokens do Blob.")
        _, vercel = provedores()
        for nome in faltando:
            valor = await vercel.ler_env(projeto, nome)
            if not valor:
                raise ErroPasso(f"A variável {nome} não está no projeto da API do cliente. Crie o Blob store (passo "
                                "\"Armazenamento de arquivos\") e tente de novo.")
            ctx.segredos["blob_privado" if nome == "BLOB_READ_WRITE_TOKEN" else "blob_publico"] = valor
    return ctx.segredos.get("blob_privado"), ctx.segredos.get("blob_publico")


async def _arquivos(ctx: Contexto) -> str:
    """Copia os arquivos dos materiais e do AVA trazidos pela carga, em lotes por tempo."""
    from console import arquivos_carga, blob

    if ctx.dados.get("arquivos") is not None:
        return "ok"
    if not ctx.dados.get("carga"):
        ctx.dados["arquivos"] = {}
        return "ok"  # sem carga, nada a copiar
    dsn = ctx.segredos.get("dsn_direto")
    if not dsn:
        inst = await run_in_threadpool(repo.instalacao, str(ctx.cliente["id"]))
        dsn = decifrar(inst["dsn_cripto"])
    if "arquivos_fila" not in ctx.dados:
        # A fila depende do host do store público do destino (o que já aponta para ele não entra).
        _, publico = await _tokens_destino(ctx, {"privado": False, "publico": False})
        fila = await run_in_threadpool(arquivos_carga.montar_fila, config.nexus_origem_dsn, dsn,
                                       blob.host(publico, "public") if publico else None)
        precisa = arquivos_carga.precisa(fila)
        if precisa["publico"] and not publico:
            _, publico = await _tokens_destino(ctx, precisa)
            fila = await run_in_threadpool(arquivos_carga.montar_fila, config.nexus_origem_dsn, dsn,
                                           blob.host(publico, "public"))
        ctx.dados["arquivos_fila"] = fila
        ctx.dados["arquivos_total"] = len(fila)
        ctx.dados["arquivos_feitos"] = ctx.dados["arquivos_falhas"] = 0
        ctx.log(f"{len(fila)} arquivo(s) para copiar." if fila else "Nenhum arquivo para copiar.")
    fila = ctx.dados["arquivos_fila"]
    if fila:
        precisa = arquivos_carga.precisa(fila)
        if precisa["privado"] and not config.nexus_origem_blob_token:
            raise ErroPasso("Há materiais com arquivo: configure CONSOLE_NEXUS_ORIGEM_BLOB_TOKEN (Blob privado da "
                            "base atual) e tente de novo.")
        privado, publico = await _tokens_destino(ctx, precisa)
        tokens = arquivos_carga.Tokens(config.nexus_origem_blob_token or None, privado, publico)
        r = await arquivos_carga.processar(fila, tokens, dsn, ORCAMENTO_ARQUIVOS_S, ctx.log)
        ctx.dados["arquivos_feitos"] += r["feitos"]
        ctx.dados["arquivos_falhas"] += r["falhas"]
        if fila:
            feitos = ctx.dados["arquivos_feitos"] + ctx.dados["arquivos_falhas"]
            ctx.log(f"Arquivos: {feitos} de {ctx.dados['arquivos_total']} processado(s); continuando.")
            return "aguardar"
    resumo = {"total": ctx.dados.pop("arquivos_total"), "copiados": ctx.dados.pop("arquivos_feitos"),
              "falhas": ctx.dados.pop("arquivos_falhas")}
    ctx.dados.pop("arquivos_fila", None)
    ctx.dados["arquivos"] = resumo
    if resumo["total"]:
        ctx.log(f"Arquivos copiados: {resumo['copiados']} de {resumo['total']}"
                + (f"; {resumo['falhas']} com falha (veja os avisos acima)." if resumo["falhas"] else "."),
                "aviso" if resumo["falhas"] else "info")
    return "ok"


async def _projeto(ctx: Contexto, qual: str) -> str:
    chave = f"vercel_{qual}_projeto_id"
    if ctx.dados.get(chave):
        return "ok"
    _, vercel = provedores()
    nome = _nomes(ctx.cliente["slug"])[qual]
    existente = await vercel.projeto_por_nome(nome)
    if existente:
        # Sobra de uma tentativa que caiu entre criar e gravar: reaproveita.
        projeto_id = existente["id"]
        ctx.log(f"Projeto {nome} já existia; reaproveitado.", "aviso")
    else:
        raiz, framework = ("nexus-backend", config.framework_api) if qual == "api" else ("nexus-frontend", config.framework_front)
        projeto_id = await vercel.criar_projeto(nome, raiz, framework, config.git_repositorio, [])
        ctx.log(f"Projeto Vercel {nome} criado ({projeto_id}).")
    ctx.dados[chave] = projeto_id
    ctx.dados[f"vercel_{qual}_nome"] = nome
    try:
        await vercel.desativar_deploy_por_push(projeto_id)
    except ErroProvedor as exc:
        ctx.log(f"Não foi possível desligar o deploy automático por push em {nome}: {exc}. "
                "Desligue em Settings → Git para o cliente só mudar quando o Console atualizar.", "aviso")
    return "ok"


async def _dominios(ctx: Contexto) -> str:
    _, vercel = provedores()
    for qual in ("api", "front"):
        projeto_id = ctx.dados[f"vercel_{qual}_projeto_id"]
        padrao = next((d for d in await vercel.dominios(projeto_id) if d.endswith(".vercel.app")),
                      f"{ctx.dados[f'vercel_{qual}_nome']}.vercel.app")
        ctx.dados[f"{qual}_url"] = f"https://{padrao}"
        proprio = ctx.parametros.get(f"dominio_{qual}")
        if proprio:
            await vercel.adicionar_dominio(projeto_id, proprio)
            ctx.log(f"Domínio {proprio} adicionado ao projeto {qual}. Crie no DNS um CNAME para cname.vercel-dns.com.", "aviso")
    ctx.log(f"API em {ctx.dados['api_url']}; frontend em {ctx.dados['front_url']}.")
    return "ok"


async def _variaveis(ctx: Contexto) -> str:
    _, vercel = provedores()
    # Segredos gerados uma vez e guardados (cifrados): uma nova tentativa usa os mesmos.
    ctx.segredos.setdefault("jwt_secret", secrets.token_urlsafe(48))
    ctx.segredos.setdefault("payment_secrets_key", Fernet.generate_key().decode())
    ctx.segredos.setdefault("cron_secret", secrets.token_urlsafe(32))
    origens = [ctx.dados["front_url"]]
    if ctx.parametros.get("dominio_front"):
        origens.append(f"https://{ctx.parametros['dominio_front']}")
    instalacao_id = ctx.cliente["slug"]
    env_api = {
        "ENVIRONMENT": "production",
        "JWT_SECRET": ctx.segredos["jwt_secret"],
        "PG_DSN": ctx.segredos["dsn"],
        "CORS_ORIGINS": ",".join(origens),
        "PAYMENT_ENV": "sandbox",
        "PAYMENT_SECRETS_KEY": ctx.segredos["payment_secrets_key"],
        "PUBLIC_API_URL": ctx.dados["api_url"],
        "CRON_SECRET": ctx.segredos["cron_secret"],
        "CONSOLE_PUBLIC_KEY": chave_publica_b64(),
        "INSTALACAO_ID": instalacao_id,
        # A plataforma avisa perto do vencimento e suspende o acesso sem licença válida.
        "LICENCA_OBRIGATORIA": "1",
    }
    env_front = {"VITE_API_BASE_URL": ctx.dados["api_url"], "MARCA_OBRIGATORIA": "1"}
    await vercel.definir_env(ctx.dados["vercel_api_projeto_id"],
                             variaveis(env_api, sensiveis=("JWT_SECRET", "PG_DSN", "PAYMENT_SECRETS_KEY", "CRON_SECRET")))
    await vercel.definir_env(ctx.dados["vercel_front_projeto_id"], variaveis(env_front))
    ctx.dados["instalacao_id"] = instalacao_id
    await run_in_threadpool(repo.atualizar_instalacao, str(ctx.cliente["id"]), {
        "instalacao_id": instalacao_id, "api_url": ctx.dados["api_url"], "front_url": ctx.dados["front_url"],
        "neon_projeto_id": ctx.dados["neon_projeto_id"], "dsn_cripto": cifrar(ctx.segredos["dsn_direto"]),
        "vercel_api_projeto_id": ctx.dados["vercel_api_projeto_id"], "vercel_front_projeto_id": ctx.dados["vercel_front_projeto_id"],
        "vercel_api_nome": ctx.dados["vercel_api_nome"], "vercel_front_nome": ctx.dados["vercel_front_nome"],
    })
    ctx.log("Variáveis configuradas (PAYMENT_ENV=sandbox: cadastre os gateways e troque para producao quando for vender).")
    return "ok"


INSTRUCOES_BLOB = (
    "Na Vercel, projeto {api} → Storage: (1) crie um Blob store PRIVADO \"{api}-arquivos\" e conecte ao projeto "
    "(Production e Preview); (2) crie um Blob store PÚBLICO \"{api}-chat\" e copie o token de leitura e escrita "
    "para a variável CHAT_BLOB_READ_WRITE_TOKEN do projeto (sem marcar \"Sensitive\": o Console lê o token para "
    "copiar os arquivos da carga inicial). Se a escola for enviar e-mails, configure também "
    "SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD e SMTP_FROM_EMAIL. Depois clique em \"Já fiz\"."
)


async def _blob(ctx: Contexto) -> str:
    if ctx.dados.get("manual_confirmado", {}).get("blob"):
        return "ok"
    ctx.dados["acao_manual"] = INSTRUCOES_BLOB.format(api=ctx.dados["vercel_api_nome"])
    return "manual"


async def _deploy(ctx: Contexto, qual: str) -> str:
    chave = f"deploy_{qual}_id"
    if ctx.dados.get(chave):
        return "ok"
    _, vercel = provedores()
    deploy = await vercel.criar_deploy(ctx.dados[f"vercel_{qual}_projeto_id"], ctx.dados[f"vercel_{qual}_nome"],
                                       config.git_repositorio, config.git_ref, config.versao or None)
    ctx.dados[chave] = deploy.id
    ctx.dados[f"deploy_{qual}_inicio"] = _agora()
    ctx.log(f"Deploy {deploy.id} iniciado ({config.versao[:8] if config.versao else config.git_ref}).")
    return "ok"


async def _aguardar(ctx: Contexto, qual: str, criar: PassoFn) -> str:
    if not ctx.dados.get(f"deploy_{qual}_id"):
        # Nova tentativa depois de um deploy com erro: publica de novo e volta a esperar.
        await criar(ctx)
        return "aguardar"
    _, vercel = provedores()
    deploy = await vercel.deploy(ctx.dados[f"deploy_{qual}_id"])
    if deploy.estado == "READY":
        ctx.log(f"Deploy do {'frontend' if qual == 'front' else 'API'} no ar.")
        return "ok"
    if deploy.estado in ("ERROR", "CANCELED"):
        # Libera um novo deploy numa nova tentativa.
        ctx.dados.pop(f"deploy_{qual}_id", None)
        raise ErroPasso(f"O deploy terminou com {deploy.estado}. Veja o log de build na Vercel e tente de novo.")
    if _agora() - ctx.dados.get(f"deploy_{qual}_inicio", _agora()) > LIMITE_DEPLOY_MIN * 60:
        ctx.dados.pop(f"deploy_{qual}_id", None)
        raise ErroPasso(f"O deploy passou de {LIMITE_DEPLOY_MIN} minutos sem terminar.")
    return "aguardar"


async def _conectar(ctx: Contexto) -> str:
    api = ClienteInstalacao(ctx.dados["api_url"], ctx.dados["instalacao_id"])
    try:
        status = await api.status()
    except ErroInstalacao as exc:
        raise ErroPasso(f"A API publicada não respondeu ao Console: {exc}") from exc
    await run_in_threadpool(repo.gravar_status, str(ctx.cliente["id"]), {**status, "ok": True})
    ctx.log(f"API respondendo: versão {status.get('versao_app')}, migrações {len(status.get('migracoes') or [])}.")
    return "ok"


async def _configuracao(ctx: Contexto) -> str:
    cliente_id = str(ctx.cliente["id"])
    ultima = await run_in_threadpool(repo.config, cliente_id)
    if not ultima:
        raise ErroPasso("O cliente não tem configuração salva (marca, tema e módulos).")
    criado_por = ctx.job.get("criado_por")
    resultado = await publicacao.publicar(cliente_id, int(ultima["versao"]), str(criado_por) if criado_por else None, None)
    ctx.dados["config_versao"] = int(ultima["versao"])
    ctx.log(f"Configuração v{ultima['versao']} publicada (v{resultado['versao_instalacao']} na instalação).")
    return "ok"


async def _licenca(ctx: Contexto) -> str:
    """Licença inicial (período de teste). Sem ela, a instalação fica suspensa (LICENCA_OBRIGATORIA=1)."""
    from console import licencas

    cliente_id = str(ctx.cliente["id"])
    if not ctx.dados.get("licenca_numero"):
        existente = await run_in_threadpool(repo.ultima_licenca, cliente_id)
        if existente:
            ctx.dados["licenca_numero"] = existente["numero"]
        else:
            dias = int(ctx.parametros.get("dias_teste", 30))
            criado_por = ctx.job.get("criado_por")
            licenca = await licencas.emitir(cliente_id, licencas.hoje() + timedelta(days=dias), "inicial",
                                            observacao=f"Período inicial de {dias} dias (provisionamento).",
                                            operador_id=str(criado_por) if criado_por else None)
            ctx.dados["licenca_numero"] = licenca["numero"]
            ctx.log(f"Licença {licenca['numero']} emitida, válida até {licenca['valida_ate']:%d/%m/%Y}.")
    ultima = await run_in_threadpool(repo.ultima_licenca, cliente_id)
    if ultima and not ultima["enviada_em"]:
        erro = await licencas.enviar(ultima)
        if erro:
            raise ErroPasso(f"A instalação não recebeu a licença: {erro}")
    return "ok"


async def _verificar(ctx: Contexto) -> str:
    cliente_id = str(ctx.cliente["id"])
    inst = await run_in_threadpool(repo.instalacao, cliente_id)
    api = ClienteInstalacao(inst["api_url"], inst["instalacao_id"])
    try:
        publica = await api.config_publica()
        status = await api.status()
    except ErroInstalacao as exc:
        raise ErroPasso(f"A API não respondeu na verificação: {exc}") from exc
    try:
        html = await checar_frontend(inst["front_url"])
    except httpx.HTTPError as exc:
        raise ErroPasso(f"O frontend não respondeu em {inst['front_url']}: {exc.__class__.__name__}") from exc
    nome = publica["marca"]["nome"]
    if publica["versao"] > 0 and nome.split()[0] not in html:
        ctx.log(f"A página inicial não mostra \"{nome}\" no título; confira se o build leu a marca.", "aviso")
    await run_in_threadpool(repo.gravar_status, cliente_id, {**status, "ok": True})
    if config.versao:
        await run_in_threadpool(repo.atualizar_instalacao, cliente_id, {"versao_publicada": config.versao})
    if ctx.job["tipo"] == "provisionamento" and ctx.segredos.get("convite_token"):
        ctx.segredos["convite_url"] = f"{inst['front_url']}/auth/redefinir-senha?token={ctx.segredos['convite_token']}"
    ctx.log(f"Tudo no ar: {nome}, edição {publica.get('edicao')}, config v{publica['versao']}.")
    return "ok"


# ------------------------------------------------------------------ passos da atualização


async def _migrar(ctx: Contexto) -> str:
    inst = await run_in_threadpool(repo.instalacao, str(ctx.cliente["id"]))
    if not inst or not inst.get("dsn_cripto"):
        raise ErroPasso("Instalação sem banco registrado no Console (criada à mão): atualize pelo procedimento manual.")
    migrar = nexus_db.migrar()
    feitas = await run_in_threadpool(migrar.aplicar_pendentes, decifrar(inst["dsn_cripto"]), lambda m: ctx.log(m))
    ctx.log(f"{len(feitas)} migração(ões) aplicada(s)." if feitas else "Nenhuma migração pendente.")
    return "ok"


async def _deploy_atualizacao(ctx: Contexto, qual: str) -> str:
    if not ctx.dados.get(f"vercel_{qual}_projeto_id"):
        inst = await run_in_threadpool(repo.instalacao, str(ctx.cliente["id"]))
        if not inst or not inst.get(f"vercel_{qual}_projeto_id"):
            raise ErroPasso("Instalação sem projetos Vercel registrados no Console.")
        ctx.dados[f"vercel_{qual}_projeto_id"] = inst[f"vercel_{qual}_projeto_id"]
        ctx.dados[f"vercel_{qual}_nome"] = inst[f"vercel_{qual}_nome"]
    return await _deploy(ctx, qual)


_PASSOS_FN: Dict[str, Dict[str, PassoFn]] = {
    "provisionamento": {
        "banco": _banco, "esquema": _esquema, "carga": _carga,
        "projeto_api": lambda c: _projeto(c, "api"), "projeto_front": lambda c: _projeto(c, "front"),
        "dominios": _dominios, "variaveis": _variaveis, "blob": _blob, "arquivos": _arquivos,
        "deploy_api": lambda c: _deploy(c, "api"),
        "aguardar_api": lambda c: _aguardar(c, "api", lambda x: _deploy(x, "api")),
        "conectar": _conectar, "configuracao": _configuracao,
        "deploy_front": lambda c: _deploy(c, "front"),
        "aguardar_front": lambda c: _aguardar(c, "front", lambda x: _deploy(x, "front")),
        "licenca": _licenca,
        "verificar": _verificar,
    },
    "atualizacao": {
        "migrar": _migrar,
        "deploy_api": lambda c: _deploy_atualizacao(c, "api"),
        "aguardar_api": lambda c: _aguardar(c, "api", lambda x: _deploy_atualizacao(x, "api")),
        "deploy_front": lambda c: _deploy_atualizacao(c, "front"),
        "aguardar_front": lambda c: _aguardar(c, "front", lambda x: _deploy_atualizacao(x, "front")),
        "verificar": _verificar,
    },
    "carga": {"carga": _carga, "arquivos": _arquivos},
}


# ------------------------------------------------------------------ motor


def _segredos(job: Dict[str, Any]) -> Dict[str, Any]:
    return json.loads(decifrar(job["segredos_cripto"])) if job.get("segredos_cripto") else {}


async def avancar(job_id: str, orcamento_s: float = ORCAMENTO_S) -> Optional[Dict[str, Any]]:
    """Executa passos da tarefa enquanto houver tempo; devolve a tarefa atualizada."""
    job = await run_in_threadpool(repo.reservar_job, job_id)
    if not job:
        return await run_in_threadpool(repo.job, job_id)  # outro executor está nela, ou não está em andamento
    cliente = await run_in_threadpool(repo.cliente, str(job["cliente_id"]))
    ctx = Contexto(job=job, cliente=cliente, dados=dict(job["dados"]), segredos=_segredos(job))
    passos = PASSOS[job["tipo"]]
    inicio = time.monotonic()
    status, erro, falhou = "em_andamento", None, False
    try:
        while True:
            fn = _PASSOS_FN[job["tipo"]][ctx.passo]
            resultado = await fn(ctx)
            if resultado == "aguardar":
                break
            if resultado == "manual":
                status = "aguardando_acao"
                break
            ctx.dados.pop("acao_manual", None)
            indice = passos.index(ctx.passo)
            if indice + 1 == len(passos):
                status = "concluido"
                break
            job["passo"] = passos[indice + 1]
            if time.monotonic() - inicio > orcamento_s:
                break
    except (ErroPasso, ErroProvedor, ErroInstalacao, publicacao.ErroPublicacao, Exception) as exc:  # noqa: B014
        status, erro, falhou = "falhou", str(exc) or exc.__class__.__name__, True
        if not isinstance(exc, (ErroPasso, ErroProvedor, ErroInstalacao, publicacao.ErroPublicacao)):
            logger.exception("Erro inesperado na tarefa %s (passo %s)", job_id, ctx.passo)
        ctx.log(erro, "erro")
    finally:
        for passo, nivel, mensagem in ctx.eventos:
            await run_in_threadpool(repo.evento_job, job_id, passo, mensagem, nivel)
        segredos_cripto = cifrar(json.dumps(ctx.segredos)) if ctx.segredos else None
        await run_in_threadpool(lambda: repo.salvar_job(job_id, status=status, passo=job["passo"], dados=ctx.dados,
                                                         segredos_cripto=segredos_cripto, erro=erro, falhou=falhou))
    return await run_in_threadpool(repo.job, job_id)


async def avancar_lote(lote_id: str, orcamento_s: float = ORCAMENTO_S) -> List[Dict[str, Any]]:
    """Atualizações em lote: um cliente por vez, na ordem; para no primeiro erro."""
    inicio = time.monotonic()
    while time.monotonic() - inicio < orcamento_s:
        jobs = await run_in_threadpool(repo.jobs_do_lote, lote_id)
        if any(j["status"] in ("falhou", "aguardando_acao") for j in jobs):
            break
        atual = next((j for j in jobs if j["status"] in ("pendente", "em_andamento")), None)
        if not atual:
            break
        if atual["status"] == "pendente":
            await run_in_threadpool(repo.mudar_status_job, str(atual["id"]), "em_andamento", ("pendente",))
        depois = await avancar(str(atual["id"]), orcamento_s - (time.monotonic() - inicio))
        if not depois or depois["status"] != "concluido":
            break
    return await run_in_threadpool(repo.jobs_do_lote, lote_id)


# ------------------------------------------------------------------ desfazer


async def desfazer_provisionamento(job_id: str) -> List[str]:
    """Remove o que um provisionamento NÃO concluído criou (Vercel, Neon e o registro da instalação)."""
    job = await run_in_threadpool(repo.job, job_id)
    if not job or job["tipo"] != "provisionamento" or job["status"] in ("concluido", "cancelado"):
        raise ErroPasso("Só dá para desfazer um provisionamento que não foi concluído.")
    if job["status"] == "em_andamento" and not await run_in_threadpool(repo.mudar_status_job, job_id, "cancelado", ("em_andamento",)):
        raise ErroPasso("A tarefa está executando agora; tente em instantes.")
    neon, vercel = provedores()
    dados, feito = job["dados"], []
    for qual in ("front", "api"):
        if dados.get(f"vercel_{qual}_projeto_id"):
            try:
                await vercel.excluir_projeto(dados[f"vercel_{qual}_projeto_id"])
                feito.append(f"Projeto Vercel {dados.get(f'vercel_{qual}_nome')} excluído.")
            except ErroProvedor as exc:
                feito.append(f"Falha ao excluir projeto Vercel {qual}: {exc}")
    if dados.get("neon_projeto_id"):
        try:
            await neon.excluir_projeto(dados["neon_projeto_id"])
            feito.append(f"Projeto Neon {dados['neon_projeto_id']} excluído.")
        except ErroProvedor as exc:
            feito.append(f"Falha ao excluir o projeto Neon: {exc}")
    inst = await run_in_threadpool(repo.instalacao, str(job["cliente_id"]))
    if inst and inst.get("neon_projeto_id") == dados.get("neon_projeto_id"):
        await run_in_threadpool(repo.remover_instalacao, str(job["cliente_id"]))
    for mensagem in feito:
        await run_in_threadpool(repo.evento_job, job_id, "desfazer", mensagem, "aviso" if "Falha" in mensagem else "info")
    await run_in_threadpool(lambda: repo.salvar_job(job_id, status="cancelado", passo=job["passo"], dados=dados,
                                                     segredos_cripto=None, erro=None))
    return feito
