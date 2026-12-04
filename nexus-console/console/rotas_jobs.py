"""Rotas de provisionamento de clientes novos e de atualização de versão (tarefas em passos)."""
from __future__ import annotations

import uuid
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, Request, status
from starlette.concurrency import run_in_threadpool

from console import jobs
from console import repositorio as repo
from console.app import _cliente_ou_404, _ip, operador_atual
from console.config import config
from console.schemas import Desfazer, NovaAtualizacao, Provisionar

router = APIRouter(prefix="/api", dependencies=[Depends(operador_atual)])
cron = APIRouter(prefix="/api")


def _serializar_job(job: Dict[str, Any]) -> Dict[str, Any]:
    dados = dict(job.get("dados") or {})
    publico = {k: dados.get(k) for k in ("api_url", "front_url", "admin_email", "acao_manual", "parametros",
                                          "vercel_api_nome", "vercel_front_nome", "neon_projeto_id", "versao")}
    if isinstance(publico.get("parametros"), dict):
        publico["parametros"] = {k: v for k, v in publico["parametros"].items() if k != "admin_email"}
    return {
        "id": str(job["id"]), "tipo": job["tipo"], "cliente_id": str(job["cliente_id"]),
        "lote_id": str(job["lote_id"]) if job.get("lote_id") else None, "ordem": job.get("ordem"),
        "status": job["status"], "passo": job["passo"], "erro": job.get("erro"), "tentativas": job.get("tentativas"),
        "criado_em": job["criado_em"], "atualizado_em": job["atualizado_em"], "concluido_em": job.get("concluido_em"),
        "tem_convite": bool(job.get("tem_segredos")) and job["tipo"] == "provisionamento" and job["status"] == "concluido",
        "passos": [{"chave": p, "titulo": jobs.TITULOS[p]} for p in jobs.PASSOS[job["tipo"]]],
        **{k: v for k, v in publico.items() if v is not None},
    }


def pendencias_provedores() -> List[str]:
    faltando = []
    if not config.neon_token:
        faltando.append("CONSOLE_NEON_API_KEY")
    if not config.vercel_token:
        faltando.append("CONSOLE_VERCEL_TOKEN")
    if not config.git_repositorio or "/" not in config.git_repositorio:
        faltando.append("CONSOLE_GIT_REPO (dono/repositorio)")
    if not config.chave_privada:
        faltando.append("CONSOLE_PRIVATE_KEY")
    return faltando


async def _job_ou_404(job_id: str) -> Dict[str, Any]:
    try:
        job = await run_in_threadpool(repo.job, job_id)
    except Exception:  # id que não é UUID
        job = None
    if not job:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Tarefa não encontrada.")
    return job


# ------------------------------------------------------------------ provedores


@router.get("/provedores")
async def situacao_provedores() -> Dict[str, Any]:
    """O que falta configurar para provisionar e atualizar clientes automaticamente."""
    return {"pendencias": pendencias_provedores(), "versao": config.versao or None,
            "repositorio": config.git_repositorio or None, "ref": config.git_ref, "regiao_neon": config.neon_regiao}


@router.post("/provedores/verificar")
async def verificar_provedores() -> Dict[str, Any]:
    """Confere os tokens da Neon e da Vercel (chamadas só de leitura)."""
    neon, vercel = jobs.provedores()
    resultado: Dict[str, Any] = {}
    for nome, api in (("neon", neon), ("vercel", vercel)):
        try:
            await api.conferir_credenciais()
            resultado[nome] = {"ok": True}
        except Exception as exc:  # noqa: BLE001 - mostra ao operador o que falhou
            resultado[nome] = {"ok": False, "erro": str(exc)}
    return resultado


# ------------------------------------------------------------------ provisionamento


@router.post("/clientes/{cliente_id}/provisionar", status_code=201)
async def provisionar(cliente_id: str, dados: Provisionar, request: Request,
                      op: Dict[str, Any] = Depends(operador_atual)) -> Dict[str, Any]:
    await run_in_threadpool(_cliente_ou_404, cliente_id)
    faltando = pendencias_provedores()
    if faltando:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=f"Configure no Console: {', '.join(faltando)}.")
    if await run_in_threadpool(repo.instalacao, cliente_id):
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Este cliente já tem instalação.")
    if await run_in_threadpool(repo.provisionamento_ativo, cliente_id):
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Já existe um provisionamento para este cliente.")
    if not await run_in_threadpool(repo.config, cliente_id):
        raise HTTPException(status.HTTP_409_CONFLICT,
                            detail="Defina antes a configuração (marca, tema, edição e módulos) do cliente.")
    from console import carga

    salvo = await run_in_threadpool(repo.carga_inicial, cliente_id)
    if salvo and carga.tem_carga(carga.normalizar(salvo["parametros"])) and not config.nexus_origem_dsn:
        raise HTTPException(status.HTTP_409_CONFLICT,
                            detail="A carga inicial está definida, mas falta configurar CONSOLE_NEXUS_ORIGEM_DSN.")
    job =await run_in_threadpool(repo.criar_job, "provisionamento", cliente_id,
                                  {"parametros": dados.model_dump(), "versao": config.versao or config.git_ref},
                                  str(op["id"]), "em_andamento", jobs.PASSOS["provisionamento"][0])
    await run_in_threadpool(repo.auditar, str(op["id"]), "provisionamento_iniciado", cliente_id,
                            {"job": str(job["id"]), **dados.model_dump(exclude={"admin_email"})}, _ip(request))
    return _serializar_job(job)


@router.get("/clientes/{cliente_id}/jobs")
async def jobs_do_cliente(cliente_id: str) -> List[Dict[str, Any]]:
    await run_in_threadpool(_cliente_ou_404, cliente_id)
    return [_serializar_job(j) for j in await run_in_threadpool(repo.jobs_do_cliente, cliente_id)]


@router.get("/jobs/{job_id}")
async def obter_job(job_id: str) -> Dict[str, Any]:
    job = await _job_ou_404(job_id)
    eventos = await run_in_threadpool(repo.eventos_job, job_id)
    return {**_serializar_job(job), "eventos": eventos}


@router.post("/jobs/{job_id}/avancar")
async def avancar_job(job_id: str) -> Dict[str, Any]:
    job = await _job_ou_404(job_id)
    if job.get("lote_id"):
        await jobs.avancar_lote(str(job["lote_id"]))
    else:
        await jobs.avancar(job_id)
    return await obter_job(job_id)


@router.post("/jobs/{job_id}/confirmar")
async def confirmar_acao_manual(job_id: str, request: Request,
                                op: Dict[str, Any] = Depends(operador_atual)) -> Dict[str, Any]:
    job = await _job_ou_404(job_id)
    if job["status"] != "aguardando_acao":
        raise HTTPException(status.HTTP_409_CONFLICT, detail="A tarefa não está esperando uma ação manual.")
    dados = dict(job["dados"])
    dados.setdefault("manual_confirmado", {})[job["passo"]] = True
    await run_in_threadpool(lambda: repo.salvar_job(job_id, status="em_andamento", passo=job["passo"], dados=dados,
                                                     segredos_cripto=job.get("segredos_cripto")))
    await run_in_threadpool(repo.evento_job, job_id, job["passo"], f"Ação manual confirmada por {op['nome']}.")
    await run_in_threadpool(repo.auditar, str(op["id"]), "acao_manual_confirmada", str(job["cliente_id"]),
                            {"job": job_id, "passo": job["passo"]}, _ip(request))
    return await avancar_job(job_id)


@router.post("/jobs/{job_id}/tentar-de-novo")
async def tentar_de_novo(job_id: str, request: Request, op: Dict[str, Any] = Depends(operador_atual)) -> Dict[str, Any]:
    job = await _job_ou_404(job_id)
    if not await run_in_threadpool(repo.mudar_status_job, job_id, "em_andamento", ("falhou",)):
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Só dá para tentar de novo uma tarefa que falhou.")
    await run_in_threadpool(repo.evento_job, job_id, job["passo"], f"Nova tentativa pedida por {op['nome']}.")
    await run_in_threadpool(repo.auditar, str(op["id"]), "tarefa_retomada", str(job["cliente_id"]),
                            {"job": job_id, "passo": job["passo"]}, _ip(request))
    return await avancar_job(job_id)


@router.post("/jobs/{job_id}/desfazer")
async def desfazer(job_id: str, dados: Desfazer, request: Request,
                   op: Dict[str, Any] = Depends(operador_atual)) -> Dict[str, Any]:
    job = await _job_ou_404(job_id)
    cliente = await run_in_threadpool(_cliente_ou_404, str(job["cliente_id"]))
    if dados.confirmacao != cliente["slug"]:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Digite o identificador do cliente para confirmar.")
    try:
        feito = await jobs.desfazer_provisionamento(job_id)
    except jobs.ErroPasso as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=str(exc)) from None
    await run_in_threadpool(repo.auditar, str(op["id"]), "provisionamento_desfeito", str(cliente["id"]),
                            {"job": job_id, "resultado": feito}, _ip(request))
    return {"resultado": feito}


@router.get("/jobs/{job_id}/convite")
async def convite_do_admin(job_id: str, request: Request, op: Dict[str, Any] = Depends(operador_atual)) -> Dict[str, Any]:
    """Link para o primeiro admin definir a senha (exibido sob demanda e registrado na auditoria)."""
    job = await _job_ou_404(job_id)
    segredos = jobs._segredos(job)
    if job["status"] != "concluido" or not segredos.get("convite_url"):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Convite indisponível.")
    await run_in_threadpool(repo.auditar, str(op["id"]), "convite_admin_exibido", str(job["cliente_id"]),
                            {"job": job_id}, _ip(request))
    return {"convite_url": segredos["convite_url"], "admin_email": job["dados"].get("admin_email")}


# ------------------------------------------------------------------ atualizações em lote


@router.get("/atualizacoes")
async def painel_atualizacoes() -> Dict[str, Any]:
    clientes = await run_in_threadpool(repo.instalacoes_provisionadas)
    lotes = await run_in_threadpool(repo.lotes_recentes)
    return {"versao": config.versao or None, "ref": config.git_ref, "clientes": clientes, "lotes": lotes,
            "pendencias": pendencias_provedores()}


@router.get("/lotes/{lote_id}")
async def obter_lote(lote_id: str) -> Dict[str, Any]:
    try:
        lista = await run_in_threadpool(repo.jobs_do_lote, lote_id)
    except Exception:
        lista = []
    if not lista:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Lote não encontrado.")
    nomes = {c["id"]: c["nome"] for c in await run_in_threadpool(repo.listar_clientes)}
    return {"lote_id": lote_id, "jobs": [{**_serializar_job(j), "cliente_nome": nomes.get(j["cliente_id"])} for j in lista]}


@router.post("/atualizacoes", status_code=201)
async def criar_atualizacao(dados: NovaAtualizacao, request: Request,
                            op: Dict[str, Any] = Depends(operador_atual)) -> Dict[str, Any]:
    faltando = pendencias_provedores()
    if faltando:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=f"Configure no Console: {', '.join(faltando)}.")
    clientes = list(dict.fromkeys(dados.clientes))
    for cliente_id in clientes:
        try:
            inst = await run_in_threadpool(repo.instalacao, cliente_id)
        except Exception:
            inst = None
        if not inst or not inst.get("dsn_cripto") or not inst.get("vercel_api_projeto_id"):
            raise HTTPException(status.HTTP_409_CONFLICT,
                                detail="Só clientes provisionados pelo Console podem ser atualizados por aqui.")
    lote_id = str(uuid.uuid4())
    versao = config.versao or config.git_ref
    for ordem, cliente_id in enumerate(clientes):
        await run_in_threadpool(repo.criar_job, "atualizacao", cliente_id, {"versao": versao}, str(op["id"]),
                                "pendente", jobs.PASSOS["atualizacao"][0], lote_id, ordem)
    await run_in_threadpool(repo.auditar, str(op["id"]), "atualizacao_iniciada", None,
                            {"lote": lote_id, "versao": versao, "clientes": len(clientes)}, _ip(request))
    return await obter_lote(lote_id)


@router.post("/lotes/{lote_id}/avancar")
async def avancar_lote(lote_id: str) -> Dict[str, Any]:
    await jobs.avancar_lote(lote_id)
    return await obter_lote(lote_id)


@router.post("/lotes/{lote_id}/cancelar")
async def cancelar_lote(lote_id: str, request: Request, op: Dict[str, Any] = Depends(operador_atual)) -> Dict[str, Any]:
    """Cancela os clientes que ainda não foram atualizados (e o que falhou); os concluídos ficam."""
    for j in await run_in_threadpool(repo.jobs_do_lote, lote_id):
        if j["status"] in ("pendente", "falhou"):
            await run_in_threadpool(repo.mudar_status_job, str(j["id"]), "cancelado", ("pendente", "falhou"))
    await run_in_threadpool(repo.auditar, str(op["id"]), "atualizacao_cancelada", None, {"lote": lote_id}, _ip(request))
    return await obter_lote(lote_id)


# ------------------------------------------------------------------ cron


@cron.get("/cron/jobs")
async def cron_jobs(request: Request) -> Dict[str, Any]:
    """Vercel Cron: avança provisionamentos e atualizações mesmo sem ninguém com a tela aberta."""
    if not config.cron_segredo or request.headers.get("authorization") != f"Bearer {config.cron_segredo}":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Não autorizado.")
    avancados = 0
    for job_id in await run_in_threadpool(repo.jobs_em_andamento_sem_lote):
        await jobs.avancar(job_id, orcamento_s=10)
        avancados += 1
    for lote_id in await run_in_threadpool(repo.lotes_ativos):
        await jobs.avancar_lote(lote_id, orcamento_s=10)
        avancados += 1
    return {"avancados": avancados}
