"""Cliente da API v3 do Asaas para cobrar a licença das escolas (conta da equipe do NEXUS).

Adaptado de ``nexus-backend/app/modules/financeiro/gateways/asaas.py`` (o financeiro de cada escola
cobra os alunos dela; aqui o Console cobra a escola). Docs: https://docs.asaas.com

- Autenticação: cabeçalho ``access_token``.
- Webhook: cabeçalho ``asaas-access-token`` com o token cadastrado no painel; corpo
  ``{id: "evt_...", event: "PAYMENT_...", payment: {...}}``.
"""
from __future__ import annotations

import hmac
from dataclasses import dataclass
from datetime import date
from typing import Any, Dict, Mapping, Optional

import httpx

BASE_URLS = {
    "sandbox": "https://api-sandbox.asaas.com/v3",
    "producao": "https://api.asaas.com/v3",
}

STATUS_MAP = {
    "PENDING": "pendente",
    "AWAITING_RISK_ANALYSIS": "pendente",
    "RECEIVED": "pago",
    "CONFIRMED": "pago",
    "RECEIVED_IN_CASH": "pago",
    "OVERDUE": "vencido",
    "REFUNDED": "estornado",
    "REFUND_REQUESTED": "estornado",
    "REFUND_IN_PROGRESS": "estornado",
    "CHARGEBACK_REQUESTED": "estornado",
    "CHARGEBACK_DISPUTE": "estornado",
    "AWAITING_CHARGEBACK_REVERSAL": "estornado",
}

# Eventos que definem o status independentemente de payment.status.
EVENTO_STATUS = {
    "PAYMENT_DELETED": "cancelado",
    "PAYMENT_BANK_SLIP_CANCELLED": "cancelado",
    "PAYMENT_REFUNDED": "estornado",
    "PAYMENT_CHARGEBACK_REQUESTED": "estornado",
    "PAYMENT_RECEIVED": "pago",
    "PAYMENT_CONFIRMED": "pago",
    "PAYMENT_RECEIVED_IN_CASH": "pago",
    "PAYMENT_OVERDUE": "vencido",
}

TIMEOUT_S = 30.0
# Testes injetam um transporte (Asaas simulado).
transporte_para_testes: Optional[httpx.AsyncBaseTransport] = None


class ErroAsaas(Exception):
    pass


def normalizar_status(status: Optional[str]) -> str:
    return STATUS_MAP.get((status or "").upper(), "pendente")


@dataclass
class CobrancaAsaas:
    id: str
    status: str
    invoice_url: Optional[str] = None
    boleto_url: Optional[str] = None
    pix_copia_cola: Optional[str] = None


@dataclass
class EventoAsaas:
    evento_id: str
    tipo: str
    asaas_id: Optional[str]
    status: Optional[str]
    forma_pagamento: Optional[str]


def token_webhook_valido(headers: Mapping[str, str], esperado: str) -> bool:
    recebido = headers.get("asaas-access-token") or ""
    return bool(esperado and recebido) and hmac.compare_digest(recebido.encode(), esperado.encode())


def interpretar_webhook(dados: Dict[str, Any]) -> EventoAsaas:
    evento = str(dados.get("event") or "")
    pagamento = dados.get("payment") or {}
    asaas_id = pagamento.get("id")
    status = EVENTO_STATUS.get(evento)
    if status is None and evento.startswith("PAYMENT_") and pagamento.get("status"):
        status = normalizar_status(pagamento.get("status"))
    return EventoAsaas(
        evento_id=str(dados.get("id") or f"{evento}:{asaas_id}"),
        tipo=evento,
        asaas_id=asaas_id,
        status=status,
        forma_pagamento=pagamento.get("billingType"),
    )


class AsaasApi:
    def __init__(self, token: str, ambiente: str = "sandbox"):
        if ambiente not in BASE_URLS:
            raise ErroAsaas(f"CONSOLE_ASAAS_AMBIENTE inválido: {ambiente} (use sandbox ou producao).")
        self.token = token
        self.base_url = BASE_URLS[ambiente]

    async def _req(self, metodo: str, caminho: str, **kw: Any) -> Dict[str, Any]:
        if not self.token:
            raise ErroAsaas("CONSOLE_ASAAS_API_KEY não configurado.")
        try:
            async with httpx.AsyncClient(base_url=self.base_url, timeout=TIMEOUT_S, transport=transporte_para_testes,
                                         headers={"access_token": self.token, "User-Agent": "nexus-console"}) as cli:
                resposta = await cli.request(metodo, caminho, **kw)
        except httpx.HTTPError as exc:
            raise ErroAsaas(f"Asaas inacessível: {exc.__class__.__name__}") from exc
        if resposta.status_code >= 400:
            try:
                erros = resposta.json().get("errors") or []
                detalhe = "; ".join(e.get("description", "") for e in erros) or resposta.text[:300]
            except ValueError:
                detalhe = resposta.text[:300]
            raise ErroAsaas(f"Asaas recusou ({resposta.status_code}): {detalhe}")
        return resposta.json() if resposta.content else {}

    async def conferir_credenciais(self) -> None:
        await self._req("GET", "/customers", params={"limit": 1})

    async def obter_ou_criar_cliente(self, nome: str, documento: str, email: str, telefone: Optional[str],
                                     referencia: str) -> str:
        encontrados = await self._req("GET", "/customers", params={"cpfCnpj": documento, "limit": 1})
        if encontrados.get("data"):
            return encontrados["data"][0]["id"]
        corpo = {"name": nome, "cpfCnpj": documento, "email": email, "mobilePhone": telefone,
                 "externalReference": referencia,
                 # O próprio Asaas envia a fatura e os lembretes por e-mail à escola.
                 "notificationDisabled": False}
        criado = await self._req("POST", "/customers", json={k: v for k, v in corpo.items() if v not in (None, "")})
        return criado["id"]

    async def criar_cobranca(self, cliente_asaas: str, valor: float, vencimento: date, meio: str,
                             descricao: str, referencia: str) -> CobrancaAsaas:
        pagamento = await self._req("POST", "/payments", json={
            "customer": cliente_asaas, "billingType": meio, "value": round(float(valor), 2),
            "dueDate": vencimento.isoformat(), "description": descricao[:500], "externalReference": referencia,
        })
        cobranca = CobrancaAsaas(id=pagamento["id"], status=normalizar_status(pagamento.get("status")),
                                 invoice_url=pagamento.get("invoiceUrl"), boleto_url=pagamento.get("bankSlipUrl"))
        if meio == "PIX":
            try:
                pix = await self._req("GET", f"/payments/{cobranca.id}/pixQrCode")
                cobranca.pix_copia_cola = pix.get("payload")
            except ErroAsaas:
                pass  # a fatura (invoice_url) também mostra o Pix
        return cobranca

    async def consultar(self, asaas_id: str) -> str:
        pagamento = await self._req("GET", f"/payments/{asaas_id}")
        return "cancelado" if pagamento.get("deleted") else normalizar_status(pagamento.get("status"))

    async def cancelar(self, asaas_id: str) -> None:
        await self._req("DELETE", f"/payments/{asaas_id}")

    async def receber_em_dinheiro(self, asaas_id: str, data: date, valor: float) -> None:
        """Pagamento feito fora do Asaas: avisa o Asaas para não cobrar mais (nem mandar lembretes)."""
        await self._req("POST", f"/payments/{asaas_id}/receiveInCash",
                        json={"paymentDate": data.isoformat(), "value": round(float(valor), 2), "notifyCustomer": False})
