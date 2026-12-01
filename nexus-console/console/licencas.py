"""Licença de uso das instalações: emissão assinada, envio, cobrança no Asaas e renovação automática.

A licença é um token assinado com ``CONSOLE_PRIVATE_KEY`` (domínio ``nexus-licenca-v1``); a instalação
confere com a chave pública e decide sozinha se está ativa, em aviso, em carência ou suspensa
(``nexus-backend/app/modules/instalacao/licenca.py``). O teste ``tests/test_compat.py`` garante que os
dois lados falam o mesmo formato.

Ciclo: o cron diário gera a cobrança do próximo período alguns dias antes do vencimento; o Asaas manda a
fatura para a escola; o webhook do pagamento estende a validade e envia a licença nova na hora.
"""
from __future__ import annotations

import base64
import calendar
import json
import logging
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import psycopg2
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from starlette.concurrency import run_in_threadpool

from console import repositorio as repo
from console.asaas import AsaasApi, ErroAsaas, interpretar_webhook
from console.assinatura import chave_privada
from console.config import config
from console.instalacao_api import ClienteInstalacao, ErroInstalacao

logger = logging.getLogger(__name__)

DOMINIO = b"nexus-licenca-v1\n"
# Brasil sem horário de verão: UTC-3 fixo, igual à instalação.
FUSO = timezone(timedelta(hours=-3))
PERIODO_MESES = {"mensal": 1, "trimestral": 3, "semestral": 6, "anual": 12}
NOMES_PLANO = {"mensal": "mensal", "trimestral": "trimestral", "semestral": "semestral", "anual": "anual"}
CARENCIA_PADRAO = 7
AVISO_PADRAO = 15


class ErroLicenca(Exception):
    pass


# Injetável nos testes (Asaas simulado).
def asaas() -> AsaasApi:
    return AsaasApi(config.asaas_token, config.asaas_ambiente)


def hoje() -> date:
    return datetime.now(FUSO).date()


def somar_meses(dia: date, meses: int) -> date:
    mes = dia.month - 1 + meses
    ano, mes = dia.year + mes // 12, mes % 12 + 1
    return date(ano, mes, min(dia.day, calendar.monthrange(ano, mes)[1]))


def situacao(valida_ate: Optional[date], carencia: int, aviso: int, dia: date) -> str:
    """Mesma regra da instalação: ativa, aviso, carencia, suspensa (ou sem_licenca)."""
    if valida_ate is None:
        return "sem_licenca"
    dias = (valida_ate - dia).days
    if dias >= 0:
        return "aviso" if dias <= aviso else "ativa"
    return "carencia" if -dias <= carencia else "suspensa"


def _regras(contrato: Optional[Dict[str, Any]]) -> tuple:
    if not contrato:
        return CARENCIA_PADRAO, AVISO_PADRAO
    return int(contrato["carencia_dias"]), int(contrato["aviso_dias"])


# ------------------------------------------------------------------ token


def _b64(dados: bytes) -> str:
    return base64.urlsafe_b64encode(dados).decode().rstrip("=")


def emitir_token(chave: Ed25519PrivateKey, dados: Dict[str, Any]) -> str:
    payload = json.dumps(dados, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    return f"{_b64(payload)}.{_b64(chave.sign(DOMINIO + payload))}"


# ------------------------------------------------------------------ emissão e envio


async def enviar(licenca: Dict[str, Any], inst: Optional[Dict[str, Any]] = None) -> Optional[str]:
    """Envia a licença à instalação; devolve o erro (ou None). Falhas ficam para o cron reenviar."""
    inst = inst or await run_in_threadpool(repo.instalacao, str(licenca["cliente_id"]))
    if not inst:
        erro = "Cliente sem instalação conectada."
        await run_in_threadpool(repo.marcar_licenca_enviada, str(licenca["id"]), erro)
        return erro
    try:
        await ClienteInstalacao(inst["api_url"], inst["instalacao_id"]).enviar_licenca(licenca["token"])
        erro = None
    except ErroInstalacao as exc:
        # 409 = a instalação já tem esta licença (ou uma mais nova): a resposta anterior se perdeu.
        erro = None if exc.status == 409 else str(exc)
    await run_in_threadpool(repo.marcar_licenca_enviada, str(licenca["id"]), erro)
    return erro


async def emitir(cliente_id: str, valida_ate: date, motivo: str, *, observacao: Optional[str] = None,
                 cobranca_id: Optional[str] = None, operador_id: Optional[str] = None) -> Dict[str, Any]:
    """Assina a próxima licença do cliente, grava e envia na hora. Devolve a licença com ``erro_envio``."""
    inst = await run_in_threadpool(repo.instalacao, cliente_id)
    if not inst:
        raise ErroLicenca("Conecte a instalação do cliente antes de emitir a licença.")
    contrato = await run_in_threadpool(repo.contrato, cliente_id)
    carencia, aviso = _regras(contrato)
    chave = chave_privada()
    base = {
        "instalacao_id": inst["instalacao_id"],
        "valida_ate": valida_ate.isoformat(),
        "carencia_dias": carencia,
        "aviso_dias": aviso,
        "plano": contrato["plano"] if contrato else motivo,
        "emitida_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    licenca = await run_in_threadpool(
        repo.inserir_licenca, cliente_id, valida_ate, motivo, observacao, cobranca_id, operador_id,
        lambda numero: emitir_token(chave, {**base, "numero": numero}),
    )
    licenca["erro_envio"] = await enviar(licenca, inst)
    return licenca


# ------------------------------------------------------------------ cobrança


def proxima_cobranca(contrato: Dict[str, Any], valida_ate: Optional[date], dia: date) -> tuple:
    """(início, fim, vencimento) do próximo período.

    Licença em dia: o período começa no dia seguinte ao fim da validade e a cobrança vence no último dia
    da licença atual (a carência cobre atrasos). Sem licença ou já suspensa: novo ciclo a partir de hoje.
    """
    carencia, _ = _regras(contrato)
    if valida_ate is None or valida_ate + timedelta(days=carencia) < dia:
        inicio = dia
    else:
        inicio = valida_ate + timedelta(days=1)
    fim = somar_meses(inicio, PERIODO_MESES[contrato["plano"]]) - timedelta(days=1)
    vencimento = max(inicio - timedelta(days=1), dia + timedelta(days=1))  # o Asaas não aceita vencimento no passado
    return inicio, fim, vencimento


def _br(d: date) -> str:
    return d.strftime("%d/%m/%Y")


async def gerar_cobranca(cliente_id: str, operador_id: Optional[str] = None, dia: Optional[date] = None) -> Dict[str, Any]:
    """Cobrança do próximo período no Asaas. Se já há uma em aberto, devolve essa (não duplica)."""
    dia = dia or hoje()
    contrato = await run_in_threadpool(repo.contrato, cliente_id)
    if not contrato:
        raise ErroLicenca("Cadastre o contrato (plano, valor e pagador) antes de cobrar.")
    abertas = [c for c in await run_in_threadpool(repo.listar_cobrancas, cliente_id, 20) if c["status"] in ("pendente", "vencido")]
    if abertas:
        return {**abertas[0], "ja_existia": True}
    cliente = await run_in_threadpool(repo.cliente, cliente_id)
    ultima = await run_in_threadpool(repo.ultima_licenca, cliente_id)
    inicio, fim, vencimento = proxima_cobranca(contrato, ultima["valida_ate"] if ultima else None, dia)
    existente = await run_in_threadpool(repo.cobranca_do_periodo, cliente_id, inicio)
    if existente:
        return {**existente, "ja_existia": True}

    api = asaas()
    cliente_asaas = contrato.get("asaas_cliente_id")
    if not cliente_asaas:
        cliente_asaas = await api.obter_ou_criar_cliente(
            contrato["pagador_nome"], contrato["pagador_documento"], contrato["pagador_email"],
            contrato.get("pagador_telefone"), f"cliente:{cliente_id}")
        await run_in_threadpool(repo.gravar_asaas_cliente, cliente_id, cliente_asaas)
    plataforma = cliente.get("nome_plataforma") or "NEXUS"
    criada = await api.criar_cobranca(
        cliente_asaas, float(contrato["valor"]), vencimento, contrato["meio"],
        f"Licença de uso {plataforma} - plano {NOMES_PLANO[contrato['plano']]} ({_br(inicio)} a {_br(fim)})",
        f"licenca:{cliente_id}:{inicio.isoformat()}",
    )
    try:
        return await run_in_threadpool(repo.inserir_cobranca, cliente_id, {
            "asaas_id": criada.id, "status": criada.status, "valor": contrato["valor"], "vencimento": vencimento,
            "periodo_inicio": inicio, "periodo_fim": fim, "meio": contrato["meio"],
            "invoice_url": criada.invoice_url, "boleto_url": criada.boleto_url, "pix_copia_cola": criada.pix_copia_cola,
        }, operador_id)
    except psycopg2.errors.UniqueViolation:
        # Outra execução criou a cobrança deste período ao mesmo tempo: desfaz a duplicada no Asaas.
        try:
            await api.cancelar(criada.id)
        except ErroAsaas:
            logger.warning("Cobrança duplicada %s não pôde ser cancelada no Asaas", criada.id)
        existente = await run_in_threadpool(repo.cobranca_do_periodo, cliente_id, inicio)
        return {**(existente or {}), "ja_existia": True}


async def pagamento_confirmado(cobranca: Dict[str, Any], forma: Optional[str], operador_id: Optional[str] = None,
                               dia: Optional[date] = None) -> Optional[Dict[str, Any]]:
    """Marca como paga (uma vez só) e estende a licença. Devolve a licença nova, se houve."""
    dia = dia or hoje()
    paga = await run_in_threadpool(lambda: repo.atualizar_cobranca(
        str(cobranca["id"]), {"status": "pago", "pago_em": datetime.now(timezone.utc), "forma_pagamento": forma},
        de=("pendente", "vencido")))
    if not paga:
        return None
    cliente_id = str(cobranca["cliente_id"])
    contrato = await run_in_threadpool(repo.contrato, cliente_id)
    carencia, _ = _regras(contrato)
    ultima = await run_in_threadpool(repo.ultima_licenca, cliente_id)
    atual: Optional[date] = ultima["valida_ate"] if ultima else None
    inicio, fim = cobranca["periodo_inicio"], cobranca["periodo_fim"]
    if atual is None or atual + timedelta(days=carencia) < dia:
        # Estava suspensa (ou nunca teve licença): o período pago vale inteiro a partir de hoje.
        nova = dia + (fim - inicio)
    else:
        nova = max(atual, fim)
    if atual is not None and nova <= atual:
        return None
    return await emitir(cliente_id, nova, "pagamento", observacao=f"Pagamento da cobrança de {_br(inicio)} a {_br(fim)}",
                        cobranca_id=str(cobranca["id"]), operador_id=operador_id)


async def processar_webhook(dados: Dict[str, Any]) -> str:
    evento = interpretar_webhook(dados)
    if not evento.asaas_id or not evento.status:
        return "ignorado"
    if not await run_in_threadpool(repo.registrar_evento_webhook, evento.evento_id, evento.tipo, evento.asaas_id):
        return "repetido"
    try:
        resultado = await _aplicar_evento(evento)
    except Exception:
        # Deixa o Asaas reenviar: o próximo envio do mesmo evento será processado.
        await run_in_threadpool(repo.esquecer_evento_webhook, evento.evento_id)
        raise
    await run_in_threadpool(repo.resultado_evento_webhook, evento.evento_id, resultado)
    return resultado


async def _aplicar_evento(evento) -> str:
    cobranca = await run_in_threadpool(repo.cobranca_por_asaas, evento.asaas_id)
    if not cobranca:
        return "cobrança desconhecida"  # outra cobrança da mesma conta Asaas
    cliente_id = str(cobranca["cliente_id"])
    resultado = await _aplicar_status(cobranca, evento.status, evento.forma_pagamento)
    await run_in_threadpool(repo.auditar, None, "webhook_asaas", cliente_id,
                            {"evento": evento.tipo, "cobranca": str(cobranca["id"]), "resultado": resultado}, None)
    return resultado


async def _aplicar_status(cobranca: Dict[str, Any], status: str, forma: Optional[str]) -> str:
    cobranca_id = str(cobranca["id"])
    if status == "pago":
        licenca = await pagamento_confirmado(cobranca, forma)
        if licenca:
            return f"licença {licenca['numero']} até {licenca['valida_ate']}" + (" (envio pendente)" if licenca.get("erro_envio") else "")
        return "pagamento já registrado"
    if status == "vencido":
        mudou = await run_in_threadpool(lambda: repo.atualizar_cobranca(cobranca_id, {"status": "vencido"}, de=("pendente",)))
        return "vencida" if mudou else "sem mudança"
    if status == "cancelado":
        mudou = await run_in_threadpool(lambda: repo.atualizar_cobranca(cobranca_id, {"status": "cancelado"}, de=("pendente", "vencido")))
        return "cancelada" if mudou else "sem mudança"
    if status == "estornado":
        mudou = await run_in_threadpool(lambda: repo.atualizar_cobranca(cobranca_id, {
            "status": "estornado",
            "alerta": "Pagamento estornado ou contestado no Asaas. A licença NÃO foi alterada: ajuste a validade se for o caso.",
        }, de=("pago", "pendente", "vencido")))
        return "estornada (requer decisão do operador)" if mudou else "sem mudança"
    return "sem mudança"


# ------------------------------------------------------------------ rotina diária (cron)


async def rotina_diaria(dia: Optional[date] = None) -> Dict[str, Any]:
    """Confere cobranças em aberto no Asaas, gera as do próximo período e reenvia licenças pendentes."""
    dia = dia or hoje()
    resumo: Dict[str, Any] = {"conferidas": 0, "pagas": 0, "geradas": 0, "reenviadas": 0, "erros": []}
    if config.asaas_token:
        api = asaas()
        for cobranca in await run_in_threadpool(repo.cobrancas_em_aberto):
            try:
                status = await api.consultar(cobranca["asaas_id"])
                resumo["conferidas"] += 1
                if status != cobranca["status"]:
                    if status == "pago":
                        resumo["pagas"] += 1
                    await _aplicar_status(cobranca, status, None)
            except Exception as exc:  # noqa: BLE001 - um cliente com problema não para os outros
                resumo["erros"].append(f"cobrança {cobranca['id']}: {exc}")
        for contrato in await run_in_threadpool(repo.contratos_ativos):
            cliente_id = str(contrato["cliente_id"])
            ultima = await run_in_threadpool(repo.ultima_licenca, cliente_id)
            if not ultima or (ultima["valida_ate"] - dia).days > int(contrato["antecedencia_cobranca_dias"]):
                continue
            try:
                cobranca = await gerar_cobranca(cliente_id, None, dia)
                if not cobranca.get("ja_existia"):
                    resumo["geradas"] += 1
                    await run_in_threadpool(repo.auditar, None, "cobranca_gerada", cliente_id,
                                            {"cobranca": str(cobranca["id"]), "automatica": True,
                                             "vencimento": str(cobranca["vencimento"])}, None)
            except Exception as exc:  # noqa: BLE001
                resumo["erros"].append(f"cliente {cliente_id}: {exc}")
    for licenca in await run_in_threadpool(repo.licencas_nao_enviadas):
        if not await enviar(licenca):
            resumo["reenviadas"] += 1
    return resumo


def resumo_cliente(cliente_id: str, dia: Optional[date] = None) -> Dict[str, Any]:
    """Tudo o que a aba Licença mostra."""
    dia = dia or hoje()
    contrato = repo.contrato(cliente_id)
    ultima = repo.ultima_licenca(cliente_id)
    carencia, aviso = _regras(contrato)
    valida_ate = ultima["valida_ate"] if ultima else None
    return {
        "situacao": situacao(valida_ate, carencia, aviso, dia),
        "valida_ate": valida_ate,
        "suspensao_em": valida_ate + timedelta(days=carencia + 1) if valida_ate else None,
        "numero": ultima["numero"] if ultima else None,
        "envio_pendente": bool(ultima and not ultima["enviada_em"]),
        "erro_envio": ultima["erro_envio"] if ultima else None,
        "contrato": contrato,
        "licencas": repo.listar_licencas(cliente_id),
        "cobrancas": repo.listar_cobrancas(cliente_id),
        "asaas_configurado": bool(config.asaas_token),
    }


def resumo_lista(clientes: List[Dict[str, Any]], dia: Optional[date] = None) -> None:
    """Acrescenta a situação da licença em cada cliente da listagem (sem consultas extras)."""
    dia = dia or hoje()
    for c in clientes:
        carencia = c.get("contrato_carencia_dias") or CARENCIA_PADRAO
        aviso = c.get("contrato_aviso_dias") or AVISO_PADRAO
        c["licenca_situacao"] = situacao(c.get("licenca_valida_ate"), int(carencia), int(aviso), dia)
