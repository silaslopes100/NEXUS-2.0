"""API do Console (servida em /api, no mesmo domínio da interface)."""
from __future__ import annotations

import hashlib
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, FastAPI, File, Form, HTTPException, Query, Request, Response, UploadFile, status
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from console import repositorio as repo
from console.assinatura import chave_publica_b64
from console.catalogo import validar_selecao
from console.config import config
from console.instalacao_api import ClienteInstalacao, ErroInstalacao
from console.nexus_db import catalogo_embutido
from console.publicacao import ErroPublicacao, publicar
from console.schemas import (
    ClienteEdicao, ClienteNovo, ConfigDados, ConfirmacaoExclusao, InstalacaoDados, Login, TesteInstalacao,
)
from console.seguranca import (
    COOKIE_SESSAO, cifrar, conferir_senha, conferir_totp, decifrar, emitir_sessao, ler_sessao,
)

HEADER_CSRF = "X-Console-Requisicao"
MAX_ASSET = 4 * 1024 * 1024
_ASSINATURAS_IMAGEM = {b"\x89PNG\r\n\x1a\n": "image/png", b"\xff\xd8\xff": "image/jpeg"}

app = FastAPI(title="NEXUS Console", docs_url=None if config.producao else "/api/docs",
              openapi_url=None if config.producao else "/api/openapi.json", redoc_url=None)


@app.middleware("http")
async def protecao_csrf(request: Request, call_next):
    """Escritas exigem um cabeçalho que só o próprio frontend envia (formulários de outros sites não conseguem)."""
    # O webhook do Asaas é chamado pelo Asaas (autenticado pelo token dele, sem cookie de sessão).
    if (request.method not in ("GET", "HEAD", "OPTIONS") and request.headers.get(HEADER_CSRF) != "1"
            and request.url.path != "/api/webhooks/asaas"):
        return JSONResponse({"detail": "Requisição recusada (cabeçalho de origem ausente)."}, status_code=403)
    resposta = await call_next(request)
    resposta.headers.setdefault("Cache-Control", "no-store")
    return resposta


def _ip(request: Request) -> Optional[str]:
    encaminhado = request.headers.get("x-forwarded-for", "")
    return (encaminhado.split(",")[0].strip() or (request.client.host if request.client else None) or None)


async def operador_atual(request: Request) -> Dict[str, Any]:
    sessao = ler_sessao(request.cookies.get(COOKIE_SESSAO))
    if not sessao:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Sessão expirada. Entre novamente.")
    operador_id, versao = sessao
    op = await run_in_threadpool(repo.operador, operador_id)
    if not op or not op["ativo"] or op["sessao_versao"] != versao:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Sessão encerrada. Entre novamente.")
    return op


api = APIRouter(prefix="/api")
privado = APIRouter(prefix="/api", dependencies=[Depends(operador_atual)])


def _serializar_operador(op: Dict[str, Any]) -> Dict[str, Any]:
    return {"id": str(op["id"]), "nome": op["nome"], "email": op["email"]}


# ------------------------------------------------------------------ sessão


@api.post("/sessao/login")
async def login(dados: Login, request: Request, response: Response) -> Dict[str, Any]:
    ip = _ip(request)
    email = dados.email.strip().lower()
    if await run_in_threadpool(repo.falhas_recentes, email, config.janela_tentativas_min) >= config.max_tentativas_login:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                            detail=f"Muitas tentativas. Aguarde {config.janela_tentativas_min} minutos.")
    op = await run_in_threadpool(repo.operador_por_email, email)
    senha_ok = conferir_senha(dados.senha, op["senha_hash"] if op else None)
    passo = None
    if op and senha_ok and op["ativo"]:
        passo = conferir_totp(decifrar(op["totp_segredo_cripto"]), dados.codigo, int(op["totp_ultimo_passo"]))
    if passo is None or not await run_in_threadpool(repo.confirmar_login, str(op["id"]), passo):
        await run_in_threadpool(repo.registrar_tentativa, email, ip, False)
        await run_in_threadpool(repo.auditar, str(op["id"]) if op else None, "login_falhou", None, {"email": email}, ip)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="E-mail, senha ou código inválidos.")
    await run_in_threadpool(repo.registrar_tentativa, email, ip, True)
    await run_in_threadpool(repo.auditar, str(op["id"]), "login", None, None, ip)
    token, expira = emitir_sessao(str(op["id"]), int(op["sessao_versao"]))
    response.set_cookie(COOKIE_SESSAO, token, expires=expira, httponly=True, secure=config.producao,
                        samesite="strict", path="/api")
    return _serializar_operador(op)


@api.post("/sessao/sair")
async def sair(response: Response) -> Dict[str, str]:
    response.delete_cookie(COOKIE_SESSAO, path="/api")
    return {"ok": "sessão encerrada"}


@privado.post("/sessao/sair-de-todas")
async def sair_de_todas(request: Request, response: Response,
                        op: Dict[str, Any] = Depends(operador_atual)) -> Dict[str, str]:
    await run_in_threadpool(repo.encerrar_sessoes, str(op["id"]))
    await run_in_threadpool(repo.auditar, str(op["id"]), "sessoes_encerradas", None, None, _ip(request))
    response.delete_cookie(COOKIE_SESSAO, path="/api")
    return {"ok": "todas as sessões foram encerradas"}


@privado.get("/sessao")
async def sessao(op: Dict[str, Any] = Depends(operador_atual)) -> Dict[str, Any]:
    return _serializar_operador(op)


@privado.get("/console/chave-publica")
async def chave_publica() -> Dict[str, str]:
    """Valor de CONSOLE_PUBLIC_KEY a configurar na API de cada cliente."""
    try:
        return {"chave_publica": chave_publica_b64()}
    except RuntimeError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from None


# ------------------------------------------------------------------ clientes


def _cliente_ou_404(cliente_id: str) -> Dict[str, Any]:
    try:
        c = repo.cliente(cliente_id)
    except Exception:  # id que não é UUID
        c = None
    if not c:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Cliente não encontrado.")
    return c


@privado.get("/clientes")
async def listar_clientes() -> List[Dict[str, Any]]:
    from console.licencas import resumo_lista

    clientes = await run_in_threadpool(repo.listar_clientes)
    resumo_lista(clientes)
    return clientes


@privado.post("/clientes", status_code=201)
async def criar_cliente(dados: ClienteNovo, request: Request,
                        op: Dict[str, Any] = Depends(operador_atual)) -> Dict[str, Any]:
    if await run_in_threadpool(repo.slug_em_uso, dados.slug):
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Já existe um cliente com esse identificador.")
    cliente_id = await run_in_threadpool(repo.criar_cliente, dados.nome, dados.slug, dados.observacoes)
    await run_in_threadpool(repo.auditar, str(op["id"]), "cliente_criado", cliente_id,
                            {"nome": dados.nome, "slug": dados.slug}, _ip(request))
    return await run_in_threadpool(_cliente_ou_404, cliente_id)


@privado.get("/clientes/{cliente_id}")
async def obter_cliente(cliente_id: str) -> Dict[str, Any]:
    from console.licencas import resumo_lista

    cliente = await run_in_threadpool(_cliente_ou_404, cliente_id)
    resumo_lista([cliente])
    return cliente


@privado.put("/clientes/{cliente_id}")
async def editar_cliente(cliente_id: str, dados: ClienteEdicao, request: Request,
                         op: Dict[str, Any] = Depends(operador_atual)) -> Dict[str, Any]:
    await run_in_threadpool(_cliente_ou_404, cliente_id)
    await run_in_threadpool(repo.atualizar_cliente, cliente_id, dados.nome, dados.status, dados.observacoes)
    await run_in_threadpool(repo.auditar, str(op["id"]), "cliente_editado", cliente_id, dados.model_dump(), _ip(request))
    return await run_in_threadpool(_cliente_ou_404, cliente_id)


_MOTIVO_IMPEDIMENTO = {
    "provisionamento": "Há um provisionamento não concluído. Desfaça-o na aba Provisionamento antes de excluir.",
    "atualizacao": "Há uma atualização em andamento para este cliente. Espere terminar ou cancele o lote.",
}


@privado.post("/clientes/{cliente_id}/excluir")
async def excluir_cliente(cliente_id: str, dados: ConfirmacaoExclusao, request: Request,
                          op: Dict[str, Any] = Depends(operador_atual)) -> Dict[str, Any]:
    """Remove o cliente do Console. A instalação dele (banco, projetos, dados da escola) NÃO é apagada."""
    cliente = await run_in_threadpool(_cliente_ou_404, cliente_id)
    if dados.confirmacao != cliente["slug"]:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Digite o identificador do cliente para confirmar.")
    impedimento = await run_in_threadpool(repo.impedimento_exclusao, cliente_id)
    if impedimento:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=_MOTIVO_IMPEDIMENTO[impedimento["tipo"]])

    inst = await run_in_threadpool(repo.instalacao, cliente_id) or {}
    recursos = [texto for texto in (
        inst.get("api_url") and f"API {inst['api_url']}",
        inst.get("front_url") and f"Frontend {inst['front_url']}",
        inst.get("vercel_api_nome") and f"Projeto Vercel {inst['vercel_api_nome']}",
        inst.get("vercel_front_nome") and f"Projeto Vercel {inst['vercel_front_nome']}",
        inst.get("neon_projeto_id") and f"Projeto Neon {inst['neon_projeto_id']}",
    ) if texto]
    if not await run_in_threadpool(repo.excluir_cliente, cliente_id):
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Uma tarefa começou para este cliente agora; tente de novo.")
    # cliente_id nulo: o registro já não existe; os detalhes guardam quem era.
    await run_in_threadpool(repo.auditar, str(op["id"]), "cliente_excluido", None,
                            {"cliente_id": cliente_id, "nome": cliente["nome"], "slug": cliente["slug"],
                             "instalacao_id": inst.get("instalacao_id"), "recursos_mantidos": recursos}, _ip(request))
    return {"excluido": True, "recursos_mantidos": recursos}


# ------------------------------------------------------------------ instalação do cliente


async def _testar(api_url: str, instalacao_id: str) -> Dict[str, Any]:
    cliente = ClienteInstalacao(api_url, instalacao_id)
    try:
        catalogo = await cliente.catalogo()
    except ErroInstalacao as exc:
        return {"ok": False, "etapa": "catalogo", "erro": str(exc)}
    try:
        situacao = await cliente.status()
    except ErroInstalacao as exc:
        return {"ok": False, "etapa": "assinatura", "erro": str(exc), "catalogo": catalogo}
    return {"ok": True, "status": situacao, "catalogo": catalogo}


@privado.post("/instalacoes/testar")
async def testar_instalacao(dados: TesteInstalacao) -> Dict[str, Any]:
    """Confere se a API responde e aceita a assinatura do Console (antes de salvar)."""
    return await _testar(dados.api_url, dados.instalacao_id)


@privado.put("/clientes/{cliente_id}/instalacao")
async def salvar_instalacao(cliente_id: str, dados: InstalacaoDados, request: Request,
                            op: Dict[str, Any] = Depends(operador_atual)) -> Dict[str, Any]:
    await run_in_threadpool(_cliente_ou_404, cliente_id)
    if await run_in_threadpool(repo.instalacao_id_em_uso, dados.instalacao_id, cliente_id):
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Esse INSTALACAO_ID já pertence a outro cliente.")
    trocar = dados.deploy_hook is not None
    hook = cifrar(dados.deploy_hook) if dados.deploy_hook else None
    await run_in_threadpool(repo.salvar_instalacao, cliente_id, dados.instalacao_id, dados.api_url,
                            dados.front_url, hook, trocar)
    await run_in_threadpool(repo.auditar, str(op["id"]), "instalacao_salva", cliente_id, {
        "instalacao_id": dados.instalacao_id, "api_url": dados.api_url, "front_url": dados.front_url,
        "deploy_hook": "alterado" if trocar else "mantido",
    }, _ip(request))
    return await run_in_threadpool(_cliente_ou_404, cliente_id)


async def _instalacao_ou_409(cliente_id: str) -> Dict[str, Any]:
    await run_in_threadpool(_cliente_ou_404, cliente_id)
    inst = await run_in_threadpool(repo.instalacao, cliente_id)
    if not inst:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Cadastre a instalação do cliente primeiro.")
    return inst


@privado.post("/clientes/{cliente_id}/status")
async def atualizar_status(cliente_id: str) -> Dict[str, Any]:
    inst = await _instalacao_ou_409(cliente_id)
    resultado = await _testar(inst["api_url"], inst["instalacao_id"])
    registro = resultado.get("status") or {"erro": resultado.get("erro"), "etapa": resultado.get("etapa")}
    await run_in_threadpool(repo.gravar_status, cliente_id, {**registro, "ok": resultado["ok"]})
    return resultado


async def _catalogo(cliente_id: str) -> Dict[str, Any]:
    """Catálogo da instalação do cliente; sem instalação ainda, o da versão que o Console instala."""
    await run_in_threadpool(_cliente_ou_404, cliente_id)
    inst = await run_in_threadpool(repo.instalacao, cliente_id)
    if not inst:
        return catalogo_embutido()
    try:
        return await ClienteInstalacao(inst["api_url"], inst["instalacao_id"]).catalogo()
    except ErroInstalacao as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY,
                            detail=f"Não foi possível ler o catálogo da instalação: {exc}") from None


@privado.get("/clientes/{cliente_id}/catalogo")
async def catalogo_do_cliente(cliente_id: str) -> Dict[str, Any]:
    return await _catalogo(cliente_id)


# ------------------------------------------------------------------ arquivos de marca


def _mime_da_imagem(conteudo: bytes) -> Optional[str]:
    for assinatura, mime in _ASSINATURAS_IMAGEM.items():
        if conteudo.startswith(assinatura):
            return mime
    if conteudo[:4] == b"RIFF" and conteudo[8:12] == b"WEBP":
        return "image/webp"
    return None


@privado.post("/clientes/{cliente_id}/assets", status_code=201)
async def enviar_asset(cliente_id: str, request: Request, tipo: str = Form(...), arquivo: UploadFile = File(...),
                       op: Dict[str, Any] = Depends(operador_atual)) -> Dict[str, Any]:
    if tipo not in ("logo", "logo_negativo", "icone"):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Tipo de arquivo inválido.")
    await run_in_threadpool(_cliente_ou_404, cliente_id)
    conteudo = await arquivo.read(MAX_ASSET + 1)
    if len(conteudo) > MAX_ASSET:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, detail="A imagem deve ter no máximo 4 MB.")
    mime = _mime_da_imagem(conteudo)
    if not mime:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail="Envie uma imagem PNG, JPEG ou WebP.")
    sha = hashlib.sha256(conteudo).hexdigest()
    asset_id = await run_in_threadpool(repo.inserir_asset, cliente_id, tipo, conteudo, mime, sha,
                                       (arquivo.filename or "")[:255], str(op["id"]))
    await run_in_threadpool(repo.auditar, str(op["id"]), "arquivo_enviado", cliente_id,
                            {"tipo": tipo, "sha256": sha, "tamanho": len(conteudo)}, _ip(request))
    return {"id": asset_id, "tipo": tipo, "sha256": sha, "mime": mime}


@privado.get("/clientes/{cliente_id}/assets/{asset_id}")
async def ver_asset(cliente_id: str, asset_id: str) -> Response:
    try:
        arquivo = await run_in_threadpool(repo.asset, cliente_id, asset_id)
    except Exception:
        arquivo = None
    if not arquivo:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Arquivo não encontrado.")
    return Response(arquivo["conteudo"], media_type=arquivo["mime"], headers={"Cache-Control": "private, max-age=3600"})


# ------------------------------------------------------------------ configurações


@privado.get("/clientes/{cliente_id}/configuracoes")
async def listar_configuracoes(cliente_id: str) -> List[Dict[str, Any]]:
    await run_in_threadpool(_cliente_ou_404, cliente_id)
    return await run_in_threadpool(repo.listar_configs, cliente_id)


@privado.get("/clientes/{cliente_id}/configuracoes/{versao}")
async def obter_configuracao(cliente_id: str, versao: int) -> Dict[str, Any]:
    await run_in_threadpool(_cliente_ou_404, cliente_id)
    cfg = await run_in_threadpool(repo.config, cliente_id, versao)
    if not cfg:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Versão não encontrada.")
    return cfg


@privado.post("/clientes/{cliente_id}/configuracoes", status_code=201)
async def salvar_configuracao(cliente_id: str, dados: ConfigDados, request: Request,
                              op: Dict[str, Any] = Depends(operador_atual)) -> Dict[str, Any]:
    """Grava uma nova versão (rascunho). Valida módulos/perfis com o catálogo da instalação
    (ou, antes de ela existir, com o da versão que o Console instala)."""
    catalogo = await _catalogo(cliente_id)
    erros, modulos, perfis = validar_selecao(catalogo, dados.edicao, dados.modulos_ativos, dados.perfis_ativos)
    if erros:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail="; ".join(erros))
    for tipo, asset_id in dados.logos.model_dump().items():
        if asset_id:
            arquivo = await run_in_threadpool(repo.asset, cliente_id, asset_id)
            if not arquivo or arquivo["tipo"] != tipo:
                raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=f"Arquivo de {tipo} inválido.")
    corpo = dados.model_dump()
    corpo["modulos_ativos"], corpo["perfis_ativos"] = modulos, perfis
    nova = await run_in_threadpool(repo.inserir_config, cliente_id, corpo, str(op["id"]))
    await run_in_threadpool(repo.auditar, str(op["id"]), "config_salva", cliente_id,
                            {"versao": nova["versao"], "edicao": dados.edicao}, _ip(request))
    return nova


@privado.post("/clientes/{cliente_id}/configuracoes/{versao}/publicar")
async def publicar_configuracao(cliente_id: str, versao: int, request: Request,
                                op: Dict[str, Any] = Depends(operador_atual)) -> Dict[str, Any]:
    await run_in_threadpool(_cliente_ou_404, cliente_id)
    try:
        return await publicar(cliente_id, versao, str(op["id"]), _ip(request))
    except ErroPublicacao as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from None


# ------------------------------------------------------------------ auditoria


@privado.get("/auditoria")
async def auditoria(cliente_id: Optional[str] = None, limite: int = Query(100, ge=1, le=500)) -> List[Dict[str, Any]]:
    return await run_in_threadpool(repo.listar_auditoria, cliente_id, limite)


app.include_router(api)
app.include_router(privado)

# Provisionamento e atualizações (importado no fim: o módulo usa as dependências definidas acima).
from console.rotas_jobs import cron, router as rotas_jobs  # noqa: E402

from console.rotas_licencas import publico as rotas_licencas_publicas, router as rotas_licencas  # noqa: E402
from console.rotas_carga import router as rotas_carga  # noqa: E402

app.include_router(rotas_jobs)
app.include_router(cron)
app.include_router(rotas_licencas)
app.include_router(rotas_licencas_publicas)
app.include_router(rotas_carga)
