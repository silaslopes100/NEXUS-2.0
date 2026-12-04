"""Rotas da carga inicial: parâmetros por cliente e consulta à base atual do NEXUS (polos e cursos)."""
from __future__ import annotations

from typing import Any, Dict, List

import psycopg2.errors
from fastapi import APIRouter, Depends, HTTPException, Request, status
from starlette.concurrency import run_in_threadpool

from console import carga, jobs
from console import repositorio as repo
from console.app import _cliente_ou_404, _ip, operador_atual
from console.config import config
from console.schemas import CargaInicial

router = APIRouter(prefix="/api", dependencies=[Depends(operador_atual)])


def _erro(exc: carga.ErroCarga) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, detail=str(exc))


@router.get("/origem/catalogo")
async def catalogo_carga() -> Dict[str, Any]:
    """Grupos carregáveis e as tabelas que vão junto com cada um."""
    return {"configurada": bool(config.nexus_origem_dsn), "grupos": carga.GRUPOS}


@router.get("/origem/polos")
async def polos_da_origem() -> List[Dict[str, Any]]:
    try:
        return await run_in_threadpool(carga.listar_polos, config.nexus_origem_dsn)
    except carga.ErroCarga as exc:
        raise _erro(exc) from None


@router.get("/origem/cursos")
async def cursos_da_origem() -> List[Dict[str, Any]]:
    try:
        return await run_in_threadpool(carga.listar_cursos, config.nexus_origem_dsn)
    except carga.ErroCarga as exc:
        raise _erro(exc) from None


def _impedimento_execucao(cliente_id: str) -> str | None:
    """Por que não dá para executar a carga agora numa instalação existente (None = pode)."""
    inst = repo.instalacao(cliente_id)
    if not inst:
        return "O cliente ainda não tem instalação: a carga roda no provisionamento."
    if not inst.get("dsn_cripto"):
        return "Instalação criada à mão (sem banco registrado no Console): a carga não pode ser executada daqui."
    prov = repo.provisionamento_ativo(cliente_id)
    if prov and prov["status"] != "concluido":
        return "O provisionamento ainda não terminou: a carga roda nele."
    if not config.nexus_origem_dsn:
        return "Falta configurar CONSOLE_NEXUS_ORIGEM_DSN."
    return None


def _resposta(cliente_id: str, salvo: Dict[str, Any] | None) -> Dict[str, Any]:
    execucao, job_atual = None, None
    for job in repo.jobs_do_cliente(cliente_id):  # mais recente primeiro
        if job["tipo"] == "carga" and job_atual is None and job["status"] != "cancelado":
            job_atual = str(job["id"])
        if job["tipo"] in ("provisionamento", "carga") and (job.get("dados") or {}).get("carga"):
            execucao = {"job_id": str(job["id"]), "tipo": job["tipo"], "concluido_em": job.get("concluido_em"),
                        "resultado": job["dados"]["carga"], "arquivos": job["dados"].get("arquivos")}
            break
    return {
        "impedimento_execucao": _impedimento_execucao(cliente_id),
        "job_atual": job_atual,
        "parametros": carga.normalizar(salvo["parametros"]) if salvo else carga.vazio(),
        "atualizado_em": salvo["atualizado_em"] if salvo else None,
        "atualizado_por_nome": salvo["atualizado_por_nome"] if salvo else None,
        "origem_configurada": bool(config.nexus_origem_dsn),
        "origem_arquivos_configurada": bool(config.nexus_origem_blob_token),
        "execucao": execucao,
    }


@router.get("/clientes/{cliente_id}/carga")
async def obter_carga(cliente_id: str) -> Dict[str, Any]:
    await run_in_threadpool(_cliente_ou_404, cliente_id)
    salvo = await run_in_threadpool(repo.carga_inicial, cliente_id)
    return await run_in_threadpool(_resposta, cliente_id, salvo)


@router.put("/clientes/{cliente_id}/carga")
async def salvar_carga(cliente_id: str, dados: CargaInicial, request: Request,
                       op: Dict[str, Any] = Depends(operador_atual)) -> Dict[str, Any]:
    await run_in_threadpool(_cliente_ou_404, cliente_id)
    parametros = carga.normalizar(dados.model_dump())
    if carga.tem_carga(parametros):
        try:
            await run_in_threadpool(carga.validar_selecao, config.nexus_origem_dsn, parametros)
        except carga.ErroCarga as exc:
            raise _erro(exc) from None
    await run_in_threadpool(repo.salvar_carga_inicial, cliente_id, parametros, str(op["id"]))
    await run_in_threadpool(repo.auditar, str(op["id"]), "carga_inicial_salva", cliente_id, parametros, _ip(request))
    salvo = await run_in_threadpool(repo.carga_inicial, cliente_id)
    return await run_in_threadpool(_resposta, cliente_id, salvo)


@router.post("/clientes/{cliente_id}/carga/executar", status_code=201)
async def executar_carga(cliente_id: str, request: Request, op: Dict[str, Any] = Depends(operador_atual)) -> Dict[str, Any]:
    """Executa agora, na instalação que já existe, a carga com os parâmetros salvos (tarefa acompanhável)."""
    from console.rotas_jobs import _serializar_job

    await run_in_threadpool(_cliente_ou_404, cliente_id)
    impedimento = await run_in_threadpool(_impedimento_execucao, cliente_id)
    if impedimento:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=impedimento)
    salvo = await run_in_threadpool(repo.carga_inicial, cliente_id)
    parametros = carga.normalizar(salvo["parametros"]) if salvo else carga.vazio()
    if not carga.tem_carga(parametros):
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Salve antes os parâmetros (polo e/ou cursos).")
    try:
        await run_in_threadpool(carga.validar_selecao, config.nexus_origem_dsn, parametros)
    except carga.ErroCarga as exc:
        raise _erro(exc) from None
    await run_in_threadpool(repo.cancelar_cargas_com_falha, cliente_id)
    try:
        job = await run_in_threadpool(repo.criar_job, "carga", cliente_id, {"carga_parametros": parametros},
                                      str(op["id"]), "em_andamento", jobs.PASSOS["carga"][0])
    except psycopg2.errors.UniqueViolation:  # uq_jobs_carga_ativa
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Já existe uma carga em execução para este cliente.") from None
    await run_in_threadpool(repo.auditar, str(op["id"]), "carga_inicial_executada", cliente_id,
                            {"job": str(job["id"]), **parametros}, _ip(request))
    return _serializar_job(job)
