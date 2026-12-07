"""Acesso à tabela `cupons`. Usos = pedidos não cancelados com o cupom."""
from __future__ import annotations

import uuid
from typing import Any, Dict, List, Optional

from app.core.database import get_db_cursor

_SELECT = """SELECT c.id, c.codigo, c.percentual_desconto, c.valor_desconto, c.valido_de, c.valido_ate,
                    c.limite_usos, c.uma_vez_por_aluno, c.ativo,
                    (SELECT count(*) FROM pedidos p WHERE p.cupom_id = c.id AND p.status <> 'cancelado') AS usos
               FROM cupons c"""
_CAMPOS = ("codigo", "percentual_desconto", "valor_desconto", "valido_de", "valido_ate",
           "limite_usos", "uma_vez_por_aluno", "ativo")


class PostgresCuponsRepository:
    def listar(self) -> List[Dict[str, Any]]:
        with get_db_cursor() as cur:
            cur.execute(f"{_SELECT} ORDER BY c.criado_em DESC")
            return [dict(r) for r in cur.fetchall()]

    def obter(self, cupom_id: str) -> Optional[Dict[str, Any]]:
        with get_db_cursor() as cur:
            cur.execute(f"{_SELECT} WHERE c.id::text = %s", (cupom_id,))
            r = cur.fetchone()
            return dict(r) if r else None

    def por_codigo(self, codigo: str) -> Optional[Dict[str, Any]]:
        # shortcut: o código não tem índice único (o legado pode repetir); vale o ativo mais recente.
        with get_db_cursor() as cur:
            cur.execute(f"{_SELECT} WHERE upper(c.codigo) = upper(%s) ORDER BY c.ativo DESC, c.criado_em DESC LIMIT 1",
                        (codigo,))
            r = cur.fetchone()
            return dict(r) if r else None

    def usos_do_aluno(self, cupom_id: str, aluno_id: str) -> int:
        with get_db_cursor() as cur:
            cur.execute("""SELECT count(*) AS n FROM pedidos
                            WHERE cupom_id = %s AND aluno_id = %s AND status <> 'cancelado'""", (cupom_id, aluno_id))
            return int(cur.fetchone()["n"])

    def salvar(self, dados: Dict[str, Any], cupom_id: Optional[str] = None) -> str:
        valores = [dados[c] for c in _CAMPOS]
        with get_db_cursor() as cur:
            if cupom_id:
                sets = ", ".join(f"{c} = %s" for c in _CAMPOS)
                cur.execute(f"UPDATE cupons SET {sets}, atualizado_em = now() WHERE id = %s", (*valores, cupom_id))
                return cupom_id
            cur.execute(f"INSERT INTO cupons ({', '.join(_CAMPOS)}) VALUES ({', '.join(['%s'] * len(_CAMPOS))}) RETURNING id",
                        valores)
            return str(cur.fetchone()["id"])


class InMemoryCuponsRepository:
    """Para testes: `usos` e `usos_aluno` são preenchidos à mão."""

    def __init__(self) -> None:
        self.cupons: Dict[str, Dict[str, Any]] = {}
        self.usos_aluno: Dict[tuple, int] = {}

    def listar(self) -> List[Dict[str, Any]]:
        return list(self.cupons.values())

    def obter(self, cupom_id: str) -> Optional[Dict[str, Any]]:
        return self.cupons.get(cupom_id)

    def por_codigo(self, codigo: str) -> Optional[Dict[str, Any]]:
        return next((c for c in self.cupons.values() if c["codigo"].upper() == codigo.upper()), None)

    def usos_do_aluno(self, cupom_id: str, aluno_id: str) -> int:
        return self.usos_aluno.get((cupom_id, aluno_id), 0)

    def salvar(self, dados: Dict[str, Any], cupom_id: Optional[str] = None) -> str:
        cupom_id = cupom_id or str(uuid.uuid4())
        anterior = self.cupons.get(cupom_id, {"usos": 0})
        self.cupons[cupom_id] = {**anterior, **dados, "id": cupom_id}
        return cupom_id


_repo: Any = None


def get_cupons_repository() -> Any:
    global _repo
    if _repo is None:
        _repo = PostgresCuponsRepository()
    return _repo


def set_cupons_repository(repo: Any) -> None:
    global _repo
    _repo = repo
