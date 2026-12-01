"""Rotas da licença de uso e da cobrança das escolas (Asaas), mais o webhook e o cron diário."""
from __future__ import annotations

import json
from datetime import date
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, Request, status
from starlette.concurrency import run_in_threadpool

from console import licencas
from console import repositorio as repo
from console.app import _cliente_ou_404, _ip, operador_atual
from console.asaas import ErroAsaas, token_webhook_valido
from console.config import config
from console.schemas import AjusteLicenca, Contrato, PagamentoManual

router = APIRouter(prefix="/api", dependencies=[Depends(operador_atual)])
publico = APIRouter(prefix="/api")


def _data(texto: str) -> date:
    try:
        return date.fromisoformat(texto)
    except ValueError:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Data inválida.") from None


async def _cobranca_ou_404(cobranca_id: str) -> Dict[str, Any]:
    try:
        c = await run_in_threadpool(repo.cobranca, cobranca_id)
    except Exception:  # id que não é UUID
        c = None
    if not c:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Cobrança não encontrada.")
    return c


def _erro(exc: Exception) -> HTTPException:
    codigo = status.HTTP_502_BAD_GATEWAY if isinstance(exc, ErroAsaas) else status.HTTP_409_CONFLICT
    return HTTPException(codigo, detail=str(exc))


@router.get("/clientes/{cliente_id}/licenca")
async def licenca_do_cliente(cliente_id: str) -> Dict[str, Any]:
    await run_in_threadpool(_cliente_ou_404, cliente_id)
    return await run_in_threadpool(licencas.resumo_cliente, cliente_id)


@router.put("/clientes/{cliente_id}/contrato")
async def salvar_contrato(cliente_id: str, dados: Contrato, request: Request,
                          op: Dict[str, Any] = Depends(operador_atual)) -> Dict[str, Any]:
    await run_in_threadpool(_cliente_ou_404, cliente_id)
    await run_in_threadpool(repo.salvar_contrato, cliente_id, dados.model_dump())
    await run_in_threadpool(repo.auditar, str(op["id"]), "contrato_salvo", cliente_id,
                            dados.model_dump(exclude={"pagador_documento", "pagador_telefone"}), _ip(request))
    return await run_in_threadpool(licencas.resumo_cliente, cliente_id)


@router.post("/clientes/{cliente_id}/cobrancas", status_code=201)
async def gerar_cobranca(cliente_id: str, request: Request, op: Dict[str, Any] = Depends(operador_atual)) -> Dict[str, Any]:
    await run_in_threadpool(_cliente_ou_404, cliente_id)
    try:
        cobranca = await licencas.gerar_cobranca(cliente_id, str(op["id"]))
    except (licencas.ErroLicenca, ErroAsaas) as exc:
        raise _erro(exc) from None
    if cobranca.get("ja_existia"):
        raise HTTPException(status.HTTP_409_CONFLICT,
                            detail="Já existe uma cobrança em aberto para este cliente. Cancele-a para gerar outra.")
    await run_in_threadpool(repo.auditar, str(op["id"]), "cobranca_gerada", cliente_id,
                            {"cobranca": str(cobranca["id"]), "vencimento": str(cobranca["vencimento"]),
                             "valor": float(cobranca["valor"])}, _ip(request))
    return cobranca


@router.post("/cobrancas/{cobranca_id}/pagamento-manual")
async def pagamento_manual(cobranca_id: str, dados: PagamentoManual, request: Request,
                           op: Dict[str, Any] = Depends(operador_atual)) -> Dict[str, Any]:
    cobranca = await _cobranca_ou_404(cobranca_id)
    if cobranca["status"] not in ("pendente", "vencido"):
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Só uma cobrança em aberto pode ser dada como paga.")
    data = _data(dados.data)
    if cobranca.get("asaas_id"):
        try:
            # Avisa o Asaas para não cobrar mais nem mandar lembretes.
            await licencas.asaas().receber_em_dinheiro(cobranca["asaas_id"], data, float(cobranca["valor"]))
        except ErroAsaas as exc:
            raise _erro(exc) from None
    licenca = await licencas.pagamento_confirmado(cobranca, "MANUAL", str(op["id"]))
    await run_in_threadpool(repo.auditar, str(op["id"]), "pagamento_manual", str(cobranca["cliente_id"]),
                            {"cobranca": cobranca_id, "data": dados.data, "observacao": dados.observacao,
                             "licenca": licenca["numero"] if licenca else None}, _ip(request))
    return {"licenca": licenca}


@router.post("/cobrancas/{cobranca_id}/cancelar")
async def cancelar_cobranca(cobranca_id: str, request: Request, op: Dict[str, Any] = Depends(operador_atual)) -> Dict[str, Any]:
    cobranca = await _cobranca_ou_404(cobranca_id)
    if cobranca["status"] not in ("pendente", "vencido"):
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Só uma cobrança em aberto pode ser cancelada.")
    if cobranca.get("asaas_id"):
        try:
            await licencas.asaas().cancelar(cobranca["asaas_id"])
        except ErroAsaas as exc:
            raise _erro(exc) from None
    await run_in_threadpool(lambda: repo.atualizar_cobranca(cobranca_id, {"status": "cancelado"}, de=("pendente", "vencido")))
    await run_in_threadpool(repo.auditar, str(op["id"]), "cobranca_cancelada", str(cobranca["cliente_id"]),
                            {"cobranca": cobranca_id}, _ip(request))
    return {"ok": True}


@router.post("/clientes/{cliente_id}/licenca/ajustar")
async def ajustar_licenca(cliente_id: str, dados: AjusteLicenca, request: Request,
                          op: Dict[str, Any] = Depends(operador_atual)) -> Dict[str, Any]:
    cliente = await run_in_threadpool(_cliente_ou_404, cliente_id)
    if dados.confirmacao != cliente["slug"]:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Digite o identificador do cliente para confirmar.")
    valida_ate = _data(dados.valida_ate)
    try:
        licenca = await licencas.emitir(cliente_id, valida_ate, dados.motivo, observacao=dados.observacao,
                                        operador_id=str(op["id"]))
    except licencas.ErroLicenca as exc:
        raise _erro(exc) from None
    await run_in_threadpool(repo.auditar, str(op["id"]), "licenca_ajustada", cliente_id,
                            {"numero": licenca["numero"], "valida_ate": dados.valida_ate, "motivo": dados.motivo,
                             "observacao": dados.observacao}, _ip(request))
    return {"numero": licenca["numero"], "valida_ate": licenca["valida_ate"], "erro_envio": licenca["erro_envio"]}


@router.post("/clientes/{cliente_id}/licenca/reenviar")
async def reenviar_licenca(cliente_id: str) -> Dict[str, Any]:
    await run_in_threadpool(_cliente_ou_404, cliente_id)
    licenca = await run_in_threadpool(repo.ultima_licenca, cliente_id)
    if not licenca:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Este cliente ainda não tem licença.")
    erro = await licencas.enviar(licenca)
    if erro:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail=f"A instalação não recebeu a licença: {erro}")
    return {"ok": True, "numero": licenca["numero"]}


# ------------------------------------------------------------------ Asaas e cron (sem sessão)


@publico.post("/webhooks/asaas")
async def webhook_asaas(request: Request) -> Dict[str, Any]:
    if not token_webhook_valido(request.headers, config.asaas_webhook_token):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Token do webhook inválido.")
    try:
        dados = json.loads(await request.body() or b"{}")
    except ValueError:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Corpo inválido.") from None
    # Erro aqui devolve 500 e o Asaas reenvia o evento depois.
    return {"resultado": await licencas.processar_webhook(dados)}


@publico.get("/cron/licencas")
async def cron_licencas(request: Request) -> Dict[str, Any]:
    """Vercel Cron diário: confere pagamentos, gera cobranças do próximo período e reenvia licenças."""
    if not config.cron_segredo or request.headers.get("authorization") != f"Bearer {config.cron_segredo}":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Não autorizado.")
    return await licencas.rotina_diaria()
