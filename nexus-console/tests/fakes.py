"""Neon e Vercel simuladas para os testes de provisionamento e atualização.

A Neon simulada cria bancos de verdade no PostgreSQL de teste (NEXUS_TEST_POSTGRES_DSN), para o
esquema do cliente ser criado e migrado de fato. A Vercel simulada guarda projetos, variáveis e
deploys em memória; cada deploy fica pronto depois de ``polls_ate_pronto`` consultas.
"""
from __future__ import annotations

import uuid
from contextlib import closing
from typing import Any, Dict, List, Optional

import psycopg2

from console.provedores import BancoCriado, Deploy, ErroProvedor


class FakeNeon:
    def __init__(self, dsn_admin: str):
        self.dsn_admin = dsn_admin
        self.bancos: Dict[str, str] = {}  # projeto_id -> nome do banco
        self.criacoes = 0

    def _dsn(self, banco: str) -> str:
        return f"{self.dsn_admin.rpartition('/')[0]}/{banco}"

    def _sql(self, comando: str) -> None:
        with closing(psycopg2.connect(self.dsn_admin)) as adm:
            adm.autocommit = True
            with adm.cursor() as cur:
                cur.execute(comando)

    async def conferir_credenciais(self) -> Dict[str, Any]:
        return {"id": "usuario"}

    async def criar_projeto(self, nome: str, regiao: str, pg_version: int) -> BancoCriado:
        self.criacoes += 1
        banco = f"cli_{uuid.uuid4().hex[:10]}"
        self._sql(f"CREATE DATABASE {banco}")
        projeto_id = f"neon-{banco}"
        self.bancos[projeto_id] = banco
        return BancoCriado(projeto_id, self._dsn(banco), self._dsn(banco))

    async def excluir_projeto(self, projeto_id: str) -> None:
        banco = self.bancos.pop(projeto_id)
        self._sql(f"DROP DATABASE IF EXISTS {banco} WITH (FORCE)")

    def limpar(self) -> None:
        for projeto_id in list(self.bancos):
            banco = self.bancos.pop(projeto_id)
            self._sql(f"DROP DATABASE IF EXISTS {banco} WITH (FORCE)")


class FakeVercel:
    def __init__(self, polls_ate_pronto: int = 1):
        self.projetos: Dict[str, Dict[str, Any]] = {}
        self.deploys: Dict[str, Dict[str, Any]] = {}
        self.polls_ate_pronto = polls_ate_pronto
        self.falhas: Dict[str, int] = {}  # método -> quantas vezes falhar
        self.deploy_com_erro: List[str] = []  # nomes de projeto cujo próximo deploy termina em ERROR

    def _talvez_falhar(self, metodo: str) -> None:
        if self.falhas.get(metodo, 0) > 0:
            self.falhas[metodo] -= 1
            raise ErroProvedor("Vercel", f"HTTP 500 simulado em {metodo}", 500)

    async def conferir_credenciais(self) -> Dict[str, Any]:
        return {"user": {}}

    async def criar_projeto(self, nome, raiz, framework, repositorio, env) -> str:
        self._talvez_falhar("criar_projeto")
        projeto_id = f"prj_{uuid.uuid4().hex[:8]}"
        self.projetos[projeto_id] = {"nome": nome, "raiz": raiz, "framework": framework, "repo": repositorio,
                                     "env": {}, "dominios": [f"{nome}.vercel.app"], "push": True}
        return projeto_id

    async def projeto_por_nome(self, nome: str) -> Optional[Dict[str, Any]]:
        return next(({"id": i, **p} for i, p in self.projetos.items() if p["nome"] == nome), None)

    async def desativar_deploy_por_push(self, projeto_id: str) -> None:
        self.projetos[projeto_id]["push"] = False

    async def definir_env(self, projeto_id: str, env: List[Dict[str, Any]]) -> None:
        self.projetos[projeto_id]["env"].update({e["key"]: e for e in env})

    async def ler_env(self, projeto_id: str, chave: str) -> Optional[str]:
        env = self.projetos[projeto_id]["env"].get(chave)
        return env["value"] if env else None

    async def dominios(self, projeto_id: str) -> List[str]:
        return list(self.projetos[projeto_id]["dominios"])

    async def adicionar_dominio(self, projeto_id: str, dominio: str) -> None:
        self.projetos[projeto_id]["dominios"].append(dominio)

    async def criar_deploy(self, projeto_id, nome, repositorio, ref, sha) -> Deploy:
        self._talvez_falhar("criar_deploy")
        deploy_id = f"dpl_{uuid.uuid4().hex[:8]}"
        erro = nome in self.deploy_com_erro
        if erro:
            self.deploy_com_erro.remove(nome)
        self.deploys[deploy_id] = {"projeto": projeto_id, "nome": nome, "ref": ref, "sha": sha, "polls": 0, "erro": erro}
        return Deploy(deploy_id, "QUEUED", f"{nome}-{deploy_id}.vercel.app")

    async def deploy(self, deploy_id: str) -> Deploy:
        d = self.deploys[deploy_id]
        d["polls"] += 1
        if d["polls"] < self.polls_ate_pronto:
            return Deploy(deploy_id, "BUILDING", None)
        return Deploy(deploy_id, "ERROR" if d["erro"] else "READY", None)

    async def excluir_projeto(self, projeto_id: str) -> None:
        self.projetos.pop(projeto_id)


class FakeAsaas:
    """Asaas simulado: clientes e cobranças em memória; ``pagar`` gera o corpo do webhook."""

    def __init__(self):
        from console.asaas import CobrancaAsaas

        self._Cobranca = CobrancaAsaas
        self.clientes: Dict[str, Dict[str, Any]] = {}
        self.cobrancas: Dict[str, Dict[str, Any]] = {}
        self.canceladas: List[str] = []
        self.recebidas_em_dinheiro: List[str] = []

    async def conferir_credenciais(self) -> None:
        return None

    async def obter_ou_criar_cliente(self, nome, documento, email, telefone, referencia) -> str:
        for cid, c in self.clientes.items():
            if c["documento"] == documento:
                return cid
        cid = f"cus_{uuid.uuid4().hex[:8]}"
        self.clientes[cid] = {"nome": nome, "documento": documento, "email": email}
        return cid

    async def criar_cobranca(self, cliente_asaas, valor, vencimento, meio, descricao, referencia):
        pid = f"pay_{uuid.uuid4().hex[:10]}"
        self.cobrancas[pid] = {"cliente": cliente_asaas, "valor": valor, "vencimento": vencimento, "meio": meio,
                               "descricao": descricao, "status": "PENDING"}
        return self._Cobranca(id=pid, status="pendente", invoice_url=f"https://sandbox.asaas.com/i/{pid}",
                              pix_copia_cola="000201PIX" if meio == "PIX" else None)

    async def consultar(self, asaas_id: str) -> str:
        from console.asaas import normalizar_status

        return normalizar_status(self.cobrancas[asaas_id]["status"])

    async def cancelar(self, asaas_id: str) -> None:
        self.canceladas.append(asaas_id)
        self.cobrancas[asaas_id]["status"] = "DELETED"

    async def receber_em_dinheiro(self, asaas_id, data, valor) -> None:
        self.recebidas_em_dinheiro.append(asaas_id)
        self.cobrancas[asaas_id]["status"] = "RECEIVED_IN_CASH"

    def pagar(self, asaas_id: str, evento: str = "PAYMENT_RECEIVED") -> Dict[str, Any]:
        self.cobrancas[asaas_id]["status"] = "RECEIVED"
        return {"id": f"evt_{uuid.uuid4().hex[:10]}", "event": evento,
                "payment": {"id": asaas_id, "status": "RECEIVED", "billingType": "PIX"}}
