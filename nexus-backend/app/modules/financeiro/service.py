"""Regras de negócio do núcleo Financeiro & Logística (pedidos, produtos, pagamentos)."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status

from app.core.endereco import MSG_SO_LICENCA, no_brasil
from app.modules.auth.dependencies import PERFIS_ESCOPO_GLOBAL
from app.modules.auth.roles import perfil_do_usuario
from app.modules.auth.schemas import UserResponse
from app.modules.financeiro import pedidos as regras
from app.modules.financeiro.repository import Escopo, FinanceiroRepositoryInterface
from app.modules.notificacoes import notificar, notificar_perfil
from app.modules.financeiro.schemas import (
    EnderecoEntrega,
    FiltrosPeriodo,
    PagamentoListResponse,
    PagamentoResponse,
    PedidoCreate,
    PedidoListResponse,
    PedidoResponse,
    ProdutoCreate,
    ProdutoListResponse,
    ProdutoResponse,
    ProdutoUpdate,
)

_CAMPOS_ENDERECO = ("nome", "cep", "logradouro", "numero", "complemento", "bairro", "cidade", "uf", "telefone")
_ENDERECO_OBRIGATORIO_LIVRO = ("cep", "logradouro", "cidade", "uf")


def escopo_do_usuario(user: UserResponse) -> Escopo:
    """Escopo de visibilidade: global, do Polo ou da Escola."""
    perfil = perfil_do_usuario(user)
    if perfil in PERFIS_ESCOPO_GLOBAL:
        return Escopo()
    if perfil == "polo":
        if not user.polo_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Usuário Polo sem vínculo.")
        return Escopo(polo_id=str(user.polo_id))
    if perfil == "escola":
        if not user.escola_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Usuário Escola sem vínculo.")
        return Escopo(escola_id=str(user.escola_id))
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Perfil não autorizado.")


def _no_escopo(registro: Dict[str, Any], escopo: Escopo) -> bool:
    if escopo.polo_id and str(registro.get("polo_id")) != escopo.polo_id:
        return False
    if escopo.escola_id and str(registro.get("escola_id")) != escopo.escola_id:
        return False
    return True


def pedido_response(p: Dict[str, Any]) -> PedidoResponse:
    endereco = EnderecoEntrega(**{c: p.get(f"entrega_{c}") for c in _CAMPOS_ENDERECO})
    dados = {k: v for k, v in p.items() if not k.startswith("entrega_")}
    for campo in ("itens", "historico", "envios"):
        dados[campo] = dados.get(campo) or []
    return PedidoResponse(**dados, endereco=endereco)


_AVISO_STATUS = {"enviado": "enviado", "entregue": "entregue", "cancelado": "cancelado"}


def _avisar_status(p: Dict[str, Any], de: str, para: str) -> None:
    """Avisa o dono do pedido (Escola, Polo ou aluno EAD) do pagamento e da entrega; a logística, do que há para enviar."""
    pago = de == "aguardando_pagamento" and para in ("pago_aguardando_envio", "concluido")
    # A troca avisa por conta própria (troca_service); recusar a troca também cancela o pedido.
    if not pago and (para not in _AVISO_STATUS or de == "troca_solicitada"):
        return
    titulo = f"Pagamento do pedido {p['numero']} confirmado" if pago else f"Pedido {p['numero']} {_AVISO_STATUS[para]}"
    evento = "pagamento_confirmado" if pago else "pedido_status"
    if p.get("escola_id"):
        notificar(titulo=titulo, link="/escola/livros", destino_escola_id=str(p["escola_id"]), evento=evento)
    elif p.get("polo_id"):
        notificar(titulo=titulo, link="/polo/livros", destino_polo_id=str(p["polo_id"]), evento=evento)
    elif p.get("aluno_usuario_id"):
        notificar(titulo=titulo, link="/aluno/compras", destino_usuario_id=str(p["aluno_usuario_id"]), evento=evento)
    if para == "pago_aguardando_envio":
        notificar_perfil("logistica", titulo=f"Pedido {p['numero']} pago: aguardando envio",
                         mensagem=p.get("escola_nome") or p.get("polo_nome") or p.get("aluno_nome"),
                         link=f"/admin/logistica/pendentes?pedido={p['id']}", evento="pagamento_confirmado")


class FinanceiroService:
    def __init__(self, repo: FinanceiroRepositoryInterface) -> None:
        self.repo = repo

    # ------------------------------------------------------------------
    # Produtos
    # ------------------------------------------------------------------

    def list_produtos(self, tipo: Optional[str] = None, ativo: Optional[bool] = True) -> ProdutoListResponse:
        items = self.repo.list_produtos(tipo=tipo, ativo=ativo)
        return ProdutoListResponse(total=len(items), items=[ProdutoResponse(**p) for p in items])

    _MSG_LICENCA_SEM_DISCIPLINA = "Produto de licença exige uma disciplina (o estoque de licenças é por disciplina)"

    def create_produto(self, payload: ProdutoCreate) -> ProdutoResponse:
        dados = payload.model_dump()
        dados["sku"] = dados["sku"].strip().upper()
        if regras.credita_licenca(dados["tipo"]) and not dados.get("disciplina_id"):
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=self._MSG_LICENCA_SEM_DISCIPLINA)
        return ProdutoResponse(**self.repo.create_produto(dados))

    def update_produto(self, produto_id: str, payload: ProdutoUpdate) -> ProdutoResponse:
        campos = payload.model_dump(exclude_unset=True)
        if "disciplina_id" in campos and not campos["disciplina_id"]:
            atual = self.repo.get_produtos_por_ids([produto_id]).get(str(produto_id))
            if atual and regras.credita_licenca(atual.get("tipo")):
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                                    detail=self._MSG_LICENCA_SEM_DISCIPLINA)
        atualizado = self.repo.update_produto(produto_id, campos)
        if not atualizado:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Produto não encontrado")
        return ProdutoResponse(**atualizado)

    # ------------------------------------------------------------------
    # Pedidos
    # ------------------------------------------------------------------

    def _resolver_unidade(self, payload: PedidoCreate, user: UserResponse) -> tuple[str, Optional[str]]:
        escopo = escopo_do_usuario(user)
        if escopo.escola_id:
            polo_id, escola_id = user.polo_id, escopo.escola_id
            if payload.escola_id and payload.escola_id != escopo.escola_id:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Escola fora do seu escopo")
        elif escopo.polo_id:
            if payload.polo_id and payload.polo_id != escopo.polo_id:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Polo fora do seu escopo")
            polo_id, escola_id = escopo.polo_id, payload.escola_id
        else:
            polo_id, escola_id = payload.polo_id, payload.escola_id
        if not polo_id:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Informe o Polo do pedido")
        return str(polo_id), (str(escola_id) if escola_id else None)

    def _montar_itens(self, payload: PedidoCreate) -> List[Dict[str, Any]]:
        quantidades: Dict[str, int] = {}
        for item in payload.itens:
            quantidades[item.produto_id] = quantidades.get(item.produto_id, 0) + item.quantidade
        produtos = self.repo.get_produtos_por_ids(list(quantidades))
        itens: List[Dict[str, Any]] = []
        for produto_id, qtd in quantidades.items():
            produto = produtos.get(produto_id)
            if produto and not produto.get("ativo") and produto.get("tipo") == "kit":
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"'{produto['nome']}' não está à venda: a disciplina está inativa ou sem preço",
                )
            if not produto or not produto.get("ativo"):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"Produto {produto_id} inexistente ou inativo",
                )
            if produto["tipo"] != payload.tipo:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"Produto '{produto['nome']}' não é do tipo '{payload.tipo}'",
                )
            # Preço sempre do catálogo, nunca do cliente.
            unitario = regras.arredondar(produto["preco"])
            itens.append({
                "produto_id": produto_id,
                "disciplina_id": produto.get("disciplina_id"),
                "descricao": produto["nome"],
                "quantidade": qtd,
                "valor_unitario": unitario,
                "valor_total": regras.arredondar(unitario * qtd),
            })
        return itens

    def _endereco(self, payload: PedidoCreate, polo_id: str) -> Dict[str, Any]:
        polo = self.repo.get_endereco_polo(polo_id) or {}
        if regras.tem_envio(payload.tipo) and not no_brasil(polo.get("pais")):
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=MSG_SO_LICENCA)
        base = payload.endereco.model_dump() if payload.endereco else polo
        endereco = {f"entrega_{c}": base.get(c) for c in _CAMPOS_ENDERECO}
        if regras.tem_envio(payload.tipo):  # livro ou kit: precisa de endereço de entrega
            faltando = [c for c in _ENDERECO_OBRIGATORIO_LIVRO if not endereco.get(f"entrega_{c}")]
            if faltando:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"Endereço de entrega incompleto: {', '.join(faltando)}",
                )
        return endereco

    def criar_pedido(self, payload: PedidoCreate, user: UserResponse) -> PedidoResponse:
        """Cria o pedido em 'aguardando_pagamento'. A cobrança é gerada na Fase 3 (checkout)."""
        if regras.eh_troca(payload.tipo):
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                                detail="Troca de licença é solicitada pela tela de licenças")
        polo_id, escola_id = self._resolver_unidade(payload, user)
        itens = self._montar_itens(payload)
        bruto, desconto, total = regras.calcular_totais(
            [(i["valor_unitario"], i["quantidade"]) for i in itens]
        )
        dados = {
            "tipo": payload.tipo,
            "polo_id": polo_id,
            "escola_id": escola_id,
            "solicitante_id": user.id,
            "status": "aguardando_pagamento",
            "valor_bruto": bruto,
            "desconto": desconto,
            "valor_total": total,
            "observacao": payload.observacao,
            **self._endereco(payload, polo_id),
        }
        pedido_id = self.repo.create_pedido(dados, itens, user.id)
        return pedido_response(self.repo.get_pedido(pedido_id))

    def alterar_status(
        self,
        pedido_id: str,
        para: str,
        usuario_id: Optional[str],
        origem: str = "usuario",
        observacao: Optional[str] = None,
        campos: Optional[Dict[str, Any]] = None,
    ) -> PedidoResponse:
        pedido = self.repo.get_pedido(pedido_id)
        if not pedido:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pedido não encontrado")
        de = pedido["status"]
        regras.validar_transicao_para_tipo(pedido["tipo"], de, para)
        extras = dict(campos or {})
        coluna_ts = regras.TIMESTAMP_DO_STATUS.get(para)
        if coluna_ts and not extras.get(coluna_ts):
            extras[coluna_ts] = datetime.now(timezone.utc)
        self.repo.alterar_status_pedido(pedido_id, de, para, usuario_id, origem, observacao, extras)
        atualizado = self.repo.get_pedido(pedido_id)
        _avisar_status(atualizado, de, para)
        return pedido_response(atualizado)

    def get_pedido(self, pedido_id: str, user: UserResponse) -> PedidoResponse:
        pedido = self.repo.get_pedido(pedido_id)
        if not pedido or not _no_escopo(pedido, escopo_do_usuario(user)):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Pedido não encontrado")
        return pedido_response(pedido)

    def list_pedidos(self, filtros: FiltrosPeriodo, user: UserResponse) -> PedidoListResponse:
        total, items = self.repo.list_pedidos(filtros, escopo_do_usuario(user))
        return PedidoListResponse(
            total=total, items=[pedido_response(p) for p in items],
            limit=filtros.limit, offset=filtros.offset,
        )

    # ------------------------------------------------------------------
    # Pagamentos
    # ------------------------------------------------------------------

    def list_pagamentos(self, filtros: FiltrosPeriodo, user: UserResponse) -> PagamentoListResponse:
        total, items = self.repo.list_pagamentos(filtros, escopo_do_usuario(user))
        return PagamentoListResponse(
            total=total, items=[PagamentoResponse(**p) for p in items],
            limit=filtros.limit, offset=filtros.offset,
        )
