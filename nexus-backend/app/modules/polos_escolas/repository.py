"""Repositório de dados do módulo `polos_escolas` do NEXUS 2.0."""
from __future__ import annotations

import json
import uuid
from contextlib import contextmanager, nullcontext
from copy import deepcopy
from datetime import date, datetime, timezone
from threading import RLock
from typing import Any, ContextManager, Dict, Iterator, List, Optional, Protocol, Tuple

from app.core.codigos import gerar_numero_licenca, prefixo_codigos, sql_nova_matricula
from app.core.busca import like_matricula, matricula_contem, sql_matricula
from app.core.database import get_db_cursor
from app.modules.auth.roles import nomes_equivalentes

# O secretário da escola é derivado de usuarios.escola_id (único vínculo escola<->usuário).
SECRETARIO_PERFIS = ("secretario_escola", "escola")
_SECRETARIO_COLS = (
    "sec.id AS secretario_usuario_id, sec.nome AS secretario_nome, sec.email AS secretario_email, sec.cpf AS secretario_cpf, "
    "sec.doc_internacional_tipo AS secretario_doc_tipo, sec.doc_internacional_numero AS secretario_doc_numero, "
    "sec.doc_internacional_pais AS secretario_doc_pais, "
    "(SELECT COUNT(*) FROM turmas t WHERE t.escola_id = e.id) AS total_turmas"
)
# Nome do polo da escola (LEFT JOIN: escolas migradas podem estar sem polo).
_POLO_COLS = "pl.nome AS polo_nome"
_POLO_JOIN = "LEFT JOIN polos pl ON pl.id = e.polo_id"

_SECRETARIO_JOIN = """
    LEFT JOIN LATERAL (
        SELECT u.id, u.nome, u.email, u.cpf,
               u.doc_internacional_tipo, u.doc_internacional_numero, u.doc_internacional_pais
        FROM usuarios u JOIN perfis p ON p.id = u.perfil_id
        WHERE u.escola_id = e.id AND lower(p.nome) IN ('secretario_escola', 'escola')
        ORDER BY u.criado_em ASC
        LIMIT 1
    ) sec ON TRUE
"""


# Boletos no formato legado (BoletoResponse) lidos da tabela canônica `pagamentos`.
_COLUNAS_BOLETO = (
    "id, polo_id, pedido_id AS compra_id, valor, COALESCE(status, 'pendente') AS status, "
    "vencimento_em AS data_vencimento, COALESCE(gateway_payment_id, asaas_payment_id) AS asaas_id, "
    "COALESCE(boleto_url, invoice_url) AS url_pdf, criado_em"
)

# Estoque por disciplina (migração 020): `materia_id=None` é o balde "Sem disciplina";
# `TODAS_DISCIPLINAS` soma todos os saldos do local (KPIs e dashboards).
TODAS_DISCIPLINAS = "*"


def _filtro_local(polo_id: Optional[str], escola_id: Optional[str], alias: str = "") -> Tuple[str, str]:
    """Linha de estoque do Polo (escola_id NULL) ou da Escola (polo_id NULL)."""
    p = f"{alias}." if alias else ""
    if escola_id:
        return f"{p}escola_id = %s AND {p}polo_id IS NULL", str(escola_id)
    return f"{p}polo_id = %s AND {p}escola_id IS NULL", str(polo_id)


class PolosEscolasRepositoryInterface(Protocol):
    def transacao_criacao_polo(self) -> ContextManager[PolosEscolasRepositoryInterface]: ...
    def transacao_criacao_escola(self) -> ContextManager[PolosEscolasRepositoryInterface]: ...
    def get_usuario_para_vinculo(self, usuario_id: str) -> Optional[Dict[str, Any]]: ...
    # ---------- Usuários auxiliares ----------
    def get_perfil_id_by_nome(self, nome: str) -> Optional[str]: ...
    def get_usuario_by_email(self, email: str) -> Optional[Dict[str, Any]]: ...
    def get_usuario_by_cpf(self, cpf: str) -> Optional[Dict[str, Any]]: ...
    def get_usuario_by_id(self, usuario_id: str) -> Optional[Dict[str, Any]]: ...
    def get_usuarios_by_ids(self, usuario_ids: List[str]) -> Dict[str, Dict[str, Any]]: ...
    def create_usuario(self, data: Dict[str, Any]) -> str: ...
    def update_usuario(self, usuario_id: str, data: Dict[str, Any]) -> None: ...

    # NOVO: lista usuários de um perfil específico para vincular a Polos/Escolas
    def list_usuarios_por_perfil(
        self,
        perfil_nome: Optional[str] = None,
        q: Optional[str] = None,
        polo_id: Optional[str] = None,
        escola_id: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
        incluir_sem_polo: bool = False,
    ) -> Tuple[int, List[Dict[str, Any]]]: ...

    # ---------- Polos ----------
    def create_polo(self, data: Dict[str, Any]) -> str: ...
    def update_polo(self, polo_id: str, data: Dict[str, Any]) -> None: ...
    def get_polo(self, polo_id: str) -> Optional[Dict[str, Any]]: ...
    def list_polos(
        self, limit: int = 50, offset: int = 0, search: Optional[str] = None, polo_id: Optional[str] = None
    ) -> Tuple[int, List[Dict[str, Any]]]: ...

    # ---------- Escolas ----------
    def create_escola(self, data: Dict[str, Any]) -> str: ...
    def update_escola(self, escola_id: str, data: Dict[str, Any]) -> None: ...
    def get_escola(self, escola_id: str) -> Optional[Dict[str, Any]]: ...
    def list_escolas(
        self,
        polo_id: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
        q: Optional[str] = None,
        status_filter: Optional[str] = None,
        sem_polo: bool = False,
    ) -> Tuple[int, List[Dict[str, Any]]]: ...

    # ---------- Estoque de licenças ----------
    def get_estoque(
        self, polo_id: Optional[str] = None, escola_id: Optional[str] = None,
        materia_id: Optional[str] = TODAS_DISCIPLINAS,
    ) -> Dict[str, Any]: ...
    def ajustar_estoque(
        self,
        polo_id: Optional[str],
        escola_id: Optional[str],
        delta_disponivel: int,
        delta_vendida: int = 0,
        materia_id: Optional[str] = None,
    ) -> None: ...
    def creditar_pedido_pago(self, pedido_id: str, polo_id: str, movimentacoes: List[Dict[str, Any]]) -> bool: ...
    def list_estoque_por_disciplina(
        self, polo_id: Optional[str] = None, escola_id: Optional[str] = None
    ) -> List[Dict[str, Any]]: ...
    def list_estoques_escolas_do_polo(self, polo_id: str) -> List[Dict[str, Any]]: ...
    def get_disciplina_nome(self, disciplina_id: str) -> Optional[str]: ...

    # NOVO: contagens operacionais agregadas (tela de detalhe Polo/Escola)
    def contagens_operacionais(
        self, polo_id: Optional[str] = None, escola_id: Optional[str] = None
    ) -> Dict[str, int]: ...

    # ---------- Movimentações / compras / boletos ----------
    def registrar_compra(self, data: Dict[str, Any]) -> str: ...
    def registrar_movimentacao(self, data: Dict[str, Any]) -> str: ...
    def list_movimentacoes(
        self, polo_id: str, limit: int = 50, offset: int = 0
    ) -> Tuple[int, List[Dict[str, Any]]]: ...
    def list_movimentacoes_escola(
        self, escola_id: str, limit: int = 50, offset: int = 0
    ) -> Tuple[int, List[Dict[str, Any]]]: ...
    def sum_compradas(self, polo_id: str) -> int: ...
    def sum_distribuidas(self, polo_id: str) -> int: ...
    def list_compras(
        self,
        polo_id: str,
        data_inicio: Optional[date] = None,
        data_fim: Optional[date] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Tuple[int, List[Dict[str, Any]]]: ...
    def create_boleto(self, data: Dict[str, Any]) -> str: ...
    def get_boleto(self, boleto_id: str) -> Optional[Dict[str, Any]]: ...
    def list_boletos(
        self,
        polo_id: str,
        data_inicio: Optional[date] = None,
        data_fim: Optional[date] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Tuple[int, List[Dict[str, Any]]]: ...

    # ---------- Licenças de alunos ----------
    def vincular_licenca_aluno(self, data: Dict[str, Any]) -> str: ...
    def get_licenca_por_numero(self, numero: str) -> Optional[Dict[str, Any]]: ...
    def regerar_numero_licenca(self, licenca_id: str) -> str: ...
    def get_turma(self, turma_id: str) -> Optional[Dict[str, Any]]: ...
    def list_alunos_da_turma(self, turma_id: str) -> List[Dict[str, Any]]: ...
    def get_licenca_aluno_ativa(
        self, aluno_id: str, materia_id: Optional[str] = TODAS_DISCIPLINAS
    ) -> Optional[Dict[str, Any]]: ...
    def get_licenca_aluno(self, licenca_id: str) -> Optional[Dict[str, Any]]: ...
    def list_licencas_aluno_ativas(self, aluno_id: str) -> List[Dict[str, Any]]: ...
    def devolver_licenca_aluno(self, licenca_id: str) -> None: ...
    def count_licencas_vendidas_polo(self, polo_id: str) -> int: ...
    def count_licencas_vendidas_escola(self, escola_id: str) -> int: ...
    def list_alunos_licenciados_escola(
        self, escola_id: str, limit: int = 50, offset: int = 0
    ) -> Tuple[int, List[Dict[str, Any]]]: ...
    def top_alunos_escola(self, escola_id: str, limit: int = 10) -> List[Dict[str, Any]]: ...
    def evolucao_escola(self, escola_id: str, meses: int = 12) -> List[Dict[str, Any]]: ...

    # ---------- Alunos ----------
    def get_aluno_usuario(self, aluno_id: str) -> Optional[Dict[str, Any]]: ...
    def list_alunos_polo(
        self,
        polo_id: str,
        q: Optional[str] = None,
        escola_id: Optional[str] = None,
        status_filter: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Tuple[int, List[Dict[str, Any]]]: ...
    def create_aluno(self, data: Dict[str, Any]) -> str: ...
    def list_usuarios_aluno_disponiveis(self, polo_id: str, escola_id: Optional[str], somente_polo: bool, q: Optional[str], limit: int, offset: int) -> Tuple[int, List[Dict[str, Any]]]: ...
    def aluno_existe_para_usuario(self, usuario_id: str) -> bool: ...
    def create_aluno_de_usuario(self, data: Dict[str, Any]) -> str: ...
    def update_aluno(self, usuario_id: str, data: Dict[str, Any]) -> None: ...
    def create_password_reset(self, usuario_id: str, token_hash: str, expira_em: Any) -> None: ...
    def create_turma_escola(self, data: Dict[str, Any]) -> str: ...
    def list_turmas_escola(self, escola_id: str, limit: int = 50, offset: int = 0) -> Tuple[int, List[Dict[str, Any]]]: ...
    def list_aulas_escola(self, escola_id: str, limit: int = 50, offset: int = 0) -> Tuple[int, List[Dict[str, Any]]]: ...
    def registrar_nota(self, data: Dict[str, Any]) -> str: ...
    def contar_presencas_aluno(self, aluno_id: str) -> Tuple[int, int]: ...
    def create_requisicao(self, data: Dict[str, Any]) -> str: ...
    def list_requisicoes(
        self,
        polo_id: str,
        tipo: Optional[str] = None,
        status_filter: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Tuple[int, List[Dict[str, Any]]]: ...
    def list_alunos_desistentes(self, polo_id: str, dias_limite: int = 365) -> List[Dict[str, Any]]: ...
    def marcar_aluno_desistente(self, aluno_id: str) -> None: ...

    # ---------- Professores ----------
    def create_professor(self, data: Dict[str, Any]) -> str: ...
    def get_professor(self, professor_id: str) -> Optional[Dict[str, Any]]: ...
    def update_professor(self, professor_id: str, data: Dict[str, Any]) -> None: ...
    def list_professores(
        self,
        polo_id: str,
        data_inicio: Optional[date] = None,
        data_fim: Optional[date] = None,
        limit: int = 50,
        offset: int = 0,
        escola_id: Optional[str] = None,
    ) -> Tuple[int, List[Dict[str, Any]]]: ...
    def dashboard_professores(
        self, polo_id: str, data_inicio: Optional[date], data_fim: Optional[date]
    ) -> Dict[str, Any]: ...
    def list_anexos_professor(
        self, professor_id: str, data_inicio: Optional[date], data_fim: Optional[date]
    ) -> List[Dict[str, Any]]: ...
    def list_atas_professor(self, professor_id: str) -> List[Dict[str, Any]]: ...
    def list_chamada(self, professor_id: str, materia_id: str) -> List[Dict[str, Any]]: ...

    # ---------- Gestão pedagógica ----------
    def create_feed_post(self, data: Dict[str, Any]) -> str: ...
    def list_feed_posts(self, polo_id: Optional[str], limit: int, offset: int) -> Tuple[int, List[Dict[str, Any]]]: ...
    def create_lembrete(self, data: Dict[str, Any]) -> str: ...
    def list_lembretes(self, usuario_id: Optional[str], limit: int, offset: int) -> Tuple[int, List[Dict[str, Any]]]: ...
    def create_calendario_ead(self, data: Dict[str, Any]) -> str: ...
    def list_calendario_ead(self, limit: int, offset: int) -> Tuple[int, List[Dict[str, Any]]]: ...

    # ---------- Treinamentos ----------
    def list_treinamentos(self, limit: int, offset: int) -> Tuple[int, List[Dict[str, Any]]]: ...
    def inscrever_treinamento(self, treinamento_id: str, professor_id: str) -> str: ...
    def list_treinamentos_professor(self, professor_id: str) -> List[Dict[str, Any]]: ...

    # ---------- Auditoria ----------
    def record_audit_log(
        self,
        usuario_id: Optional[str],
        acao: str,
        entidade: str,
        entidade_id: Optional[str] = None,
        dados_antes: Optional[Dict[str, Any]] = None,
        dados_depois: Optional[Dict[str, Any]] = None,
        ip: Optional[str] = None,
    ) -> None: ...


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _colunas_endereco(data: Dict[str, Any]) -> Dict[str, Any]:
    """Converte as chaves de endereço da API (estado) para as colunas reais (uf)."""
    return {"uf" if chave == "estado" else chave: valor for chave, valor in data.items()}


class PostgresPolosEscolasRepository:
    """Implementação PostgreSQL do repositório de Polos & Escolas."""

    def __init__(self, cursor: Any = None) -> None:
        self._cursor_transacao = cursor

    def _cursor(self):
        return nullcontext(self._cursor_transacao) if self._cursor_transacao is not None else get_db_cursor()

    @contextmanager
    def transacao_criacao_polo(self) -> Iterator[PolosEscolasRepositoryInterface]:
        with get_db_cursor() as cursor:
            yield PostgresPolosEscolasRepository(cursor)

    def transacao_criacao_escola(self) -> ContextManager[PolosEscolasRepositoryInterface]:
        return self.transacao_criacao_polo()

    def get_usuario_para_vinculo(self, usuario_id: str) -> Optional[Dict[str, Any]]:
        with self._cursor() as cur:
            cur.execute("SELECT * FROM usuarios WHERE id = %s LIMIT 1 FOR UPDATE", (str(usuario_id),))
            row = cur.fetchone()
            return dict(row) if row else None

    # ---------- Usuários auxiliares ----------

    def get_perfil_id_by_nome(self, nome: str) -> Optional[str]:
        with self._cursor() as cur:
            cur.execute("SELECT id FROM perfis WHERE lower(nome) = lower(%s) LIMIT 1", (nome.strip(),))
            row = cur.fetchone()
            return str(row["id"]) if row else None

    def get_usuario_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        with self._cursor() as cur:
            cur.execute("SELECT * FROM usuarios WHERE lower(email) = lower(%s) LIMIT 1", (email.strip(),))
            row = cur.fetchone()
            return dict(row) if row else None

    def get_usuario_by_cpf(self, cpf: str) -> Optional[Dict[str, Any]]:
        clean = "".join(filter(str.isdigit, cpf))
        with self._cursor() as cur:
            cur.execute(
                "SELECT * FROM usuarios WHERE regexp_replace(cpf, '[^0-9]', '', 'g') = %s LIMIT 1", (clean,)
            )
            row = cur.fetchone()
            return dict(row) if row else None

    def get_usuario_by_id(self, usuario_id: str) -> Optional[Dict[str, Any]]:
        with self._cursor() as cur:
            cur.execute("SELECT * FROM usuarios WHERE id = %s LIMIT 1", (str(usuario_id),))
            row = cur.fetchone()
            return dict(row) if row else None

    def get_usuarios_by_ids(self, usuario_ids: List[str]) -> Dict[str, Dict[str, Any]]:
        ids = [str(uid) for uid in usuario_ids if uid]
        if not ids:
            return {}
        with get_db_cursor() as cur:
            cur.execute("SELECT * FROM usuarios WHERE id::text = ANY(%s::text[])", (ids,))
            rows = cur.fetchall()
        return {str(row["id"]): dict(row) for row in rows}

    def create_usuario(self, data: Dict[str, Any]) -> str:
        new_id = str(uuid.uuid4())
        with self._cursor() as cur:
            cur.execute(
                """
                INSERT INTO usuarios (
                    id, nome, sobrenome, email, cpf, senha_hash, senha_algoritmo,
                    perfil_id, polo_id, escola_id, status,
                    doc_internacional_tipo, doc_internacional_numero, doc_internacional_pais,
                    criado_em, atualizado_em
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, now(), now())
                """,
                (
                    new_id,
                    data.get("nome", ""),
                    data.get("sobrenome", ""),
                    data.get("email"),
                    data.get("cpf"),
                    data.get("senha_hash"),
                    data.get("senha_algoritmo", "argon2id"),
                    data.get("perfil_id"),
                    data.get("polo_id"),
                    data.get("escola_id"),
                    data.get("status", "ativo"),
                    data.get("doc_internacional_tipo"),
                    data.get("doc_internacional_numero"),
                    data.get("doc_internacional_pais"),
                ),
            )
        return new_id

    def update_usuario(self, usuario_id: str, data: Dict[str, Any]) -> None:
        if not data:
            return
        fields = [f"{k} = %s" for k in data]
        params = list(data.values())
        params.append(str(usuario_id))
        with self._cursor() as cur:
            cur.execute(
                f"UPDATE usuarios SET {', '.join(fields)}, atualizado_em = now() WHERE id = %s",
                tuple(params),
            )

    # NOVO: lista usuários para vinculação (perfil opcional - quando None, lista todos)
    def list_usuarios_por_perfil(
        self,
        perfil_nome: Optional[str] = None,
        q: Optional[str] = None,
        polo_id: Optional[str] = None,
        escola_id: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
        incluir_sem_polo: bool = False,
    ) -> Tuple[int, List[Dict[str, Any]]]:
        conds: List[str] = []
        params: List[Any] = []
        if perfil_nome:
            conds.append("lower(p.nome) = ANY(%s)")
            params.append(list(nomes_equivalentes(perfil_nome)))
        if q and q.strip():
            conds.append("(lower(concat_ws(' ', u.nome, u.sobrenome)) LIKE %s OR lower(u.email) LIKE %s OR lower(u.cpf) LIKE %s)")
            like = f"%{q.strip().lower()}%"
            params.extend([like, like, like])
        if polo_id:
            conds.append("(u.polo_id = %s OR u.polo_id IS NULL)" if incluir_sem_polo else "u.polo_id = %s")
            params.append(str(polo_id))
        if escola_id:
            conds.append("u.escola_id = %s")
            params.append(str(escola_id))
        where = "WHERE " + " AND ".join(conds) if conds else ""
        with get_db_cursor() as cur:
            cur.execute(
                f"""
                SELECT COUNT(*) as total
                FROM usuarios u
                JOIN perfis p ON p.id = u.perfil_id
                {where}
                """,
                tuple(params),
            )
            total = int(cur.fetchone()["total"])
            cur.execute(
                f"""
                SELECT u.*, p.nome AS perfil_nome
                FROM usuarios u
                JOIN perfis p ON p.id = u.perfil_id
                {where}
                ORDER BY u.nome ASC, u.id ASC
                LIMIT %s OFFSET %s
                """,
                tuple(params + [limit, offset]),
            )
            return total, [dict(r) for r in cur.fetchall()]

    # ---------- Polos ----------

    def create_polo(self, data: Dict[str, Any]) -> str:
        new_id = str(uuid.uuid4())
        with self._cursor() as cur:
            cur.execute(
                """
                INSERT INTO polos (
                    id, nome, logradouro, numero, complemento, bairro, cidade, uf, cep, pais,
                    coordenador_usuario_id, status, criado_em, atualizado_em
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, now(), now())
                """,
                (
                    new_id,
                    data["nome"],
                    data.get("logradouro", ""),
                    data.get("numero", ""),
                    data.get("complemento", ""),
                    data.get("bairro", ""),
                    data.get("cidade", ""),
                    data.get("estado", ""),
                    data.get("cep", ""),
                    data.get("pais") or "BR",
                    data.get("coordenador_usuario_id"),
                    data.get("status", "ativo"),
                ),
            )
        return new_id

    def update_polo(self, polo_id: str, data: Dict[str, Any]) -> None:
        data = _colunas_endereco(data)
        if not data:
            return
        fields = [f"{k} = %s" for k in data]
        params = list(data.values())
        params.append(str(polo_id))
        with self._cursor() as cur:
            cur.execute(
                f"UPDATE polos SET {', '.join(fields)}, atualizado_em = now() WHERE id = %s",
                tuple(params),
            )

    def get_polo(self, polo_id: str) -> Optional[Dict[str, Any]]:
        with self._cursor() as cur:
            cur.execute("SELECT * FROM polos WHERE id = %s LIMIT 1", (str(polo_id),))
            row = cur.fetchone()
            return dict(row) if row else None

    def list_polos(
        self, limit: int = 50, offset: int = 0, search: Optional[str] = None, polo_id: Optional[str] = None
    ) -> Tuple[int, List[Dict[str, Any]]]:
        conds: List[str] = []
        params: List[Any] = []
        if search and search.strip():
            conds.append("lower(nome) LIKE %s")
            params.append(f"%{search.strip().lower()}%")
        if polo_id:
            conds.append("id = %s")
            params.append(str(polo_id))
        where = f"WHERE {' AND '.join(conds)}" if conds else ""
        with get_db_cursor() as cur:
            cur.execute(f"SELECT COUNT(*) as total FROM polos {where}", tuple(params))
            total = int(cur.fetchone()["total"])
            cur.execute(
                f"SELECT * FROM polos {where} ORDER BY nome ASC LIMIT %s OFFSET %s",
                (*params, limit, offset),
            )
            return total, [dict(r) for r in cur.fetchall()]

    # ---------- Escolas ----------

    def create_escola(self, data: Dict[str, Any]) -> str:
        new_id = str(uuid.uuid4())
        with self._cursor() as cur:
            cur.execute(
                """
                INSERT INTO escolas (
                    id, polo_id, nome, logradouro, numero, complemento, bairro, cidade, uf, cep, pais,
                    status, criado_em, atualizado_em
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, now(), now())
                """,
                (
                    new_id,
                    data["polo_id"],
                    data["nome"],
                    data.get("logradouro", ""),
                    data.get("numero", ""),
                    data.get("complemento", ""),
                    data.get("bairro", ""),
                    data.get("cidade", ""),
                    data.get("estado", ""),
                    data.get("cep", ""),
                    data.get("pais") or "BR",
                    data.get("status", "ativo"),
                ),
            )
        return new_id

    def update_escola(self, escola_id: str, data: Dict[str, Any]) -> None:
        data = _colunas_endereco(data)
        if not data:
            return
        fields = [f"{k} = %s" for k in data]
        params = list(data.values())
        params.append(str(escola_id))
        with get_db_cursor() as cur:
            cur.execute(
                f"UPDATE escolas SET {', '.join(fields)}, atualizado_em = now() WHERE id = %s",
                tuple(params),
            )

    def get_escola(self, escola_id: str) -> Optional[Dict[str, Any]]:
        with self._cursor() as cur:
            cur.execute(
                f"""
                SELECT e.*, {_SECRETARIO_COLS}, {_POLO_COLS}
                FROM escolas e
                {_POLO_JOIN}
                {_SECRETARIO_JOIN}
                WHERE e.id = %s
                LIMIT 1
                """,
                (str(escola_id),),
            )
            row = cur.fetchone()
            return dict(row) if row else None

    def list_escolas(
        self,
        polo_id: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
        q: Optional[str] = None,
        status_filter: Optional[str] = None,
        sem_polo: bool = False,
    ) -> Tuple[int, List[Dict[str, Any]]]:
        conditions = []
        params: List[Any] = []
        if polo_id:
            conditions.append("e.polo_id = %s")
            params.append(str(polo_id))
        elif sem_polo:
            conditions.append("e.polo_id IS NULL")
        if q and q.strip():
            conditions.append("(lower(e.nome) LIKE %s OR lower(coalesce(e.cidade, '')) LIKE %s)")
            pattern = f"%{q.strip().lower()}%"
            params.extend([pattern, pattern])
        if status_filter:
            conditions.append("e.status = %s")
            params.append(status_filter)
        where = "WHERE " + " AND ".join(conditions) if conditions else ""
        with get_db_cursor() as cur:
            cur.execute(f"SELECT COUNT(*) as total FROM escolas e {where}", tuple(params))
            total = int(cur.fetchone()["total"])
            cur.execute(
                f"""
                SELECT e.*, {_SECRETARIO_COLS}, {_POLO_COLS}
                FROM escolas e
                {_POLO_JOIN}
                {_SECRETARIO_JOIN}
                {where}
                ORDER BY e.nome ASC
                LIMIT %s OFFSET %s
                """,
                tuple(params + [limit, offset]),
            )
            return total, [dict(row) for row in cur.fetchall()]

    # ---------- Estoque ----------

    def get_estoque(
        self, polo_id: Optional[str] = None, escola_id: Optional[str] = None,
        materia_id: Optional[str] = TODAS_DISCIPLINAS,
    ) -> Dict[str, Any]:
        filtro, valor = _filtro_local(polo_id, escola_id)
        params: List[Any] = [valor]
        if materia_id != TODAS_DISCIPLINAS:
            filtro += " AND materia_id IS NOT DISTINCT FROM %s::uuid"
            params.append(str(materia_id) if materia_id else None)
        with get_db_cursor() as cur:
            cur.execute(
                f"""
                SELECT COALESCE(SUM(quantidade_disponivel), 0) AS quantidade_disponivel,
                       COALESCE(SUM(quantidade_vendida), 0) AS quantidade_vendida
                  FROM licencas_estoque WHERE {filtro}
                """,
                tuple(params),
            )
            row = cur.fetchone() or {}
        return {
            "polo_id": None if escola_id else polo_id,
            "escola_id": escola_id,
            "materia_id": None if materia_id == TODAS_DISCIPLINAS else materia_id,
            "quantidade_disponivel": int(row.get("quantidade_disponivel") or 0),
            "quantidade_vendida": int(row.get("quantidade_vendida") or 0),
        }

    def ajustar_estoque(
        self,
        polo_id: Optional[str],
        escola_id: Optional[str],
        delta_disponivel: int,
        delta_vendida: int = 0,
        materia_id: Optional[str] = None,
    ) -> None:
        """Ajusta o saldo de um local/disciplina (None = "Sem disciplina"). Nunca deixa negativo."""
        with get_db_cursor() as cur:
            self._ajustar_estoque_cur(cur, polo_id, escola_id, delta_disponivel, delta_vendida, materia_id)

    @staticmethod
    def _ajustar_estoque_cur(
        cur,
        polo_id: Optional[str],
        escola_id: Optional[str],
        delta_disponivel: int,
        delta_vendida: int = 0,
        materia_id: Optional[str] = None,
    ) -> None:
        filtro, valor = _filtro_local(polo_id, escola_id)
        materia = str(materia_id) if materia_id else None
        selecionar = f"""
            SELECT id, quantidade_disponivel, quantidade_vendida FROM licencas_estoque
             WHERE {filtro} AND materia_id IS NOT DISTINCT FROM %s::uuid
             LIMIT 1 FOR UPDATE
        """
        cur.execute(selecionar, (valor, materia))
        row = cur.fetchone()
        if row is None:
            # Os índices únicos da 020 fazem a inserção concorrente virar no-op.
            cur.execute(
                """
                INSERT INTO licencas_estoque (polo_id, escola_id, materia_id, quantidade_disponivel,
                                              quantidade_vendida, atualizado_em)
                VALUES (%s, %s, %s, 0, 0, now())
                ON CONFLICT DO NOTHING
                """,
                (None if escola_id else str(polo_id), str(escola_id) if escola_id else None, materia),
            )
            cur.execute(selecionar, (valor, materia))
            row = cur.fetchone()
        if row is None:
            raise ValueError("Linha de estoque não encontrada")
        nova_disponivel = row["quantidade_disponivel"] + delta_disponivel
        nova_vendida = max(0, row["quantidade_vendida"] + delta_vendida)
        if nova_disponivel < 0:
            raise ValueError("Estoque insuficiente para esta operação")
        cur.execute(
            "UPDATE licencas_estoque SET quantidade_disponivel = %s, quantidade_vendida = %s, atualizado_em = now() WHERE id = %s",
            (nova_disponivel, nova_vendida, row["id"]),
        )

    def creditar_pedido_pago(self, pedido_id: str, polo_id: str, movimentacoes: List[Dict[str, Any]]) -> bool:
        """Credita no estoque do Polo as licenças de um pedido pago, uma única vez.

        Marca `pedidos.licencas_creditadas_em`, soma o estoque e grava o extrato na mesma transação:
        se algo falhar, nada fica gravado e o próximo reprocessamento tenta de novo sem creditar em dobro.
        Retorna False se o pedido já tinha sido creditado.
        """
        with get_db_cursor() as cur:
            cur.execute(
                "UPDATE pedidos SET licencas_creditadas_em = now() "
                "WHERE id = %s AND licencas_creditadas_em IS NULL RETURNING id",
                (str(pedido_id),),
            )
            if cur.fetchone() is None:
                return False
            for mov in movimentacoes:
                self._ajustar_estoque_cur(cur, polo_id, None, int(mov["quantidade"]), materia_id=mov.get("materia_id"))
                self._inserir_movimentacao(cur, {**mov, "polo_id": polo_id})
        return True

    def list_estoque_por_disciplina(
        self, polo_id: Optional[str] = None, escola_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        filtro, valor = _filtro_local(polo_id, escola_id, alias="le")
        with get_db_cursor() as cur:
            cur.execute(
                f"""
                SELECT le.materia_id, d.nome AS disciplina_nome,
                       le.quantidade_disponivel, le.quantidade_vendida, le.atualizado_em
                  FROM licencas_estoque le
                  LEFT JOIN disciplinas d ON d.id = le.materia_id
                 WHERE {filtro}
                 ORDER BY (le.materia_id IS NULL) DESC, d.nome ASC
                """,
                (valor,),
            )
            return [dict(r) for r in cur.fetchall()]

    def list_estoques_escolas_do_polo(self, polo_id: str) -> List[Dict[str, Any]]:
        with get_db_cursor() as cur:
            cur.execute(
                """
                SELECT e.id as escola_id, e.nome, COALESCE(SUM(le.quantidade_disponivel), 0) as disponivel,
                       COALESCE(SUM(le.quantidade_vendida), 0) as vendida
                FROM escolas e
                LEFT JOIN licencas_estoque le ON le.escola_id = e.id AND le.polo_id IS NULL
                WHERE e.polo_id = %s
                GROUP BY e.id, e.nome
                ORDER BY e.nome ASC
                """,
                (str(polo_id),),
            )
            return [dict(r) for r in cur.fetchall()]

    def get_disciplina_nome(self, disciplina_id: str) -> Optional[str]:
        try:
            uuid.UUID(str(disciplina_id))
        except ValueError:
            return None
        with get_db_cursor() as cur:
            cur.execute("SELECT nome FROM disciplinas WHERE id = %s", (str(disciplina_id),))
            row = cur.fetchone()
            return row["nome"] if row else None

    # NOVO: contagens operacionais agregadas (tela de detalhe Polo/Escola)
    def contagens_operacionais(
        self, polo_id: Optional[str] = None, escola_id: Optional[str] = None
    ) -> Dict[str, int]:
        if not polo_id and not escola_id:
            raise ValueError("polo_id ou escola_id é obrigatório")
        escopo = "polo_id" if polo_id else "escola_id"
        valor = str(polo_id or escola_id)
        with get_db_cursor() as cur:
            if polo_id:
                cur.execute(
                    """
                    SELECT
                        (SELECT COUNT(*) FROM escolas e WHERE e.polo_id = %s) AS escolas,
                        (SELECT COUNT(*) FROM turmas t WHERE t.polo_id = %s) AS turmas,
                        (SELECT COUNT(DISTINCT pl.professor_id) FROM professor_lotacoes pl WHERE pl.polo_id = %s) AS professores,
                        (SELECT COUNT(*) FROM alunos a WHERE a.polo_id = %s AND a.status = 'ativo') AS alunos,
                        (SELECT COUNT(*) FROM aulas au WHERE au.polo_id = %s) AS aulas,
                        (SELECT COALESCE(SUM(le.quantidade_disponivel), 0) FROM licencas_estoque le
                         WHERE le.polo_id = %s AND le.escola_id IS NULL) AS licencas_estoque,
                        (SELECT COUNT(*) FROM licencas_alunos la WHERE la.polo_id = %s AND la.status = 'ativa') AS licencas_atribuidas,
                        (SELECT COUNT(*) FROM licencas_movimentacoes lm WHERE lm.polo_id = %s) AS licencas_movimentacoes
                    """,
                    (valor,) * 8,
                )
            else:
                cur.execute(
                    """
                    SELECT
                        (SELECT COUNT(*) FROM alunos a WHERE a.escola_id = %s AND a.status = 'ativo') AS alunos,
                        (SELECT COUNT(*) FROM aulas au WHERE au.escola_id = %s) AS aulas,
                        (SELECT COALESCE(SUM(le.quantidade_disponivel), 0) FROM licencas_estoque le
                         WHERE le.escola_id = %s) AS licencas_estoque,
                        (SELECT COUNT(*) FROM licencas_alunos la WHERE la.escola_id = %s) AS licencas_alunos,
                        (SELECT COUNT(*) FROM licencas_alunos la WHERE la.escola_id = %s AND la.status = 'ativa') AS licencas_atribuidas,
                        (SELECT COUNT(*) FROM licencas_movimentacoes lm WHERE lm.escola_id = %s) AS licencas_movimentacoes,
                        (SELECT COUNT(DISTINCT pl.professor_id) FROM professor_lotacoes pl WHERE pl.escola_id = %s) AS professores,
                        (SELECT COUNT(*) FROM turmas t WHERE t.escola_id = %s) AS turmas
                    """,
                    (valor,) * 8,
                )
            row = cur.fetchone()
            result = {key: int(row[key] or 0) for key in row.keys()} if row else {}

            # Tabela única `pedidos` (migrations 016/017).
            cur.execute(
                f"""
                SELECT COUNT(*) FILTER (WHERE tipo = 'licenca') AS lic,
                       COUNT(*) FILTER (WHERE tipo = 'livro') AS liv
                  FROM pedidos WHERE {escopo} = %s
                """,
                (valor,),
            )
            contagem = cur.fetchone()
            result["pedidos_licencas"] = int(contagem["lic"] or 0)
            result["pedidos_livros"] = int(contagem["liv"] or 0)
            return result

    # ---------- Movimentações / compras / boletos ----------

    def registrar_compra(self, data: Dict[str, Any]) -> str:
        """Compra de licenças já paga (RN-02.1): vira um pedido `licenca/concluido`."""
        new_id = str(uuid.uuid4())
        quantidade = int(data["quantidade"])
        unitario = data.get("valor_unitario") or 0
        total = unitario * quantidade
        with get_db_cursor() as cur:
            cur.execute(
                """
                INSERT INTO pedidos (id, tipo, polo_id, solicitante_id, status, fornecedor,
                                     valor_bruto, valor_total, pago_em, criado_em, atualizado_em)
                VALUES (%s, 'licenca', %s, %s, 'concluido', %s, %s, %s, %s::date, now(), now())
                """,
                (new_id, data["polo_id"], data.get("actor_id"), data.get("fornecedor"),
                 total, total, data["data_compra"]),
            )
            cur.execute(
                """
                INSERT INTO pedidos_itens (pedido_id, disciplina_id, descricao, quantidade, valor_unitario, valor_total)
                VALUES (%s, %s, 'Licenças', %s, %s, %s)
                """,
                (new_id, data.get("materia_id"), quantidade, unitario, total),
            )
            cur.execute(
                """
                INSERT INTO pedidos_status_historico (pedido_id, status_de, status_para, usuario_id, origem, observacao)
                VALUES (%s, NULL, 'concluido', %s, 'usuario', 'Compra de licenças registrada')
                """,
                (new_id, data.get("actor_id")),
            )
        return new_id

    def registrar_movimentacao(self, data: Dict[str, Any]) -> str:
        with get_db_cursor() as cur:
            return self._inserir_movimentacao(cur, data)

    @staticmethod
    def _inserir_movimentacao(cur, data: Dict[str, Any]) -> str:
        new_id = str(uuid.uuid4())
        cur.execute(
            """
            INSERT INTO licencas_movimentacoes (
                id, tipo, polo_id, escola_id, aluno_id, materia_id, quantidade, valor_unitario,
                status, actor_id, observacao, criado_em
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, now())
            """,
            (
                new_id,
                data["tipo"],
                data.get("polo_id"),
                data.get("escola_id"),
                data.get("aluno_id"),
                data.get("materia_id"),
                data["quantidade"],
                data.get("valor_unitario"),
                data.get("status", "ativa"),
                data.get("actor_id"),
                data.get("observacao"),
            ),
        )
        return new_id

    def list_movimentacoes(
        self, polo_id: str, limit: int = 50, offset: int = 0
    ) -> Tuple[int, List[Dict[str, Any]]]:
        with get_db_cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) as total FROM licencas_movimentacoes WHERE polo_id = %s", (str(polo_id),)
            )
            total = int(cur.fetchone()["total"])
            cur.execute(
                """
                SELECT lm.*, d.nome AS disciplina_nome
                  FROM licencas_movimentacoes lm
                  LEFT JOIN disciplinas d ON d.id = lm.materia_id
                 WHERE lm.polo_id = %s
                ORDER BY lm.criado_em DESC LIMIT %s OFFSET %s
                """,
                (str(polo_id), limit, offset),
            )
            return total, [dict(r) for r in cur.fetchall()]

    def list_movimentacoes_escola(
        self, escola_id: str, limit: int = 50, offset: int = 0
    ) -> Tuple[int, List[Dict[str, Any]]]:
        with get_db_cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) AS total FROM licencas_movimentacoes WHERE escola_id = %s",
                (str(escola_id),),
            )
            total = int(cur.fetchone()["total"])
            cur.execute(
                """
                SELECT lm.*, d.nome AS disciplina_nome
                  FROM licencas_movimentacoes lm
                  LEFT JOIN disciplinas d ON d.id = lm.materia_id
                 WHERE lm.escola_id = %s
                ORDER BY lm.criado_em DESC LIMIT %s OFFSET %s
                """,
                (str(escola_id), limit, offset),
            )
            return total, [dict(row) for row in cur.fetchall()]

    def sum_compradas(self, polo_id: str) -> int:
        with get_db_cursor() as cur:
            cur.execute(
                """
                SELECT COALESCE(SUM(pi.quantidade), 0) AS total
                  FROM pedidos_itens pi
                  JOIN pedidos p ON p.id = pi.pedido_id
                 WHERE p.polo_id = %s AND p.tipo = 'licenca' AND p.status = 'concluido'
                """,
                (str(polo_id),),
            )
            return int(cur.fetchone()["total"])

    def sum_distribuidas(self, polo_id: str) -> int:
        with get_db_cursor() as cur:
            cur.execute(
                """
                SELECT COALESCE(SUM(quantidade), 0) as total FROM licencas_movimentacoes
                WHERE polo_id = %s AND tipo = 'distribuicao_polo_escola'
                """,
                (str(polo_id),),
            )
            return int(cur.fetchone()["total"])

    def list_compras(
        self,
        polo_id: str,
        data_inicio: Optional[date] = None,
        data_fim: Optional[date] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Tuple[int, List[Dict[str, Any]]]:
        # Compras = pedidos de licença concluídos (tabela única `pedidos`), no
        # formato legado de CompraLicencaResponse.
        data_compra = "COALESCE(p.pago_em, p.criado_em)::date"
        conds = ["p.polo_id = %s", "p.tipo = 'licenca'", "p.status = 'concluido'"]
        params: List[Any] = [str(polo_id)]
        if data_inicio:
            conds.append(f"{data_compra} >= %s")
            params.append(data_inicio)
        if data_fim:
            conds.append(f"{data_compra} <= %s")
            params.append(data_fim)
        where = "WHERE " + " AND ".join(conds)
        with get_db_cursor() as cur:
            cur.execute(f"SELECT COUNT(*) as total FROM pedidos p {where}", tuple(params))
            total = int(cur.fetchone()["total"])
            cur.execute(
                f"""
                SELECT p.id, p.polo_id, p.fornecedor,
                       COALESCE(q.quantidade, 0) AS quantidade,
                       CASE WHEN COALESCE(q.quantidade, 0) > 0
                            THEN ROUND(p.valor_total / q.quantidade, 2) END AS valor_unitario,
                       p.valor_total, {data_compra} AS data_compra,
                       (SELECT pg.id FROM pagamentos pg
                         WHERE pg.pedido_id = p.id AND pg.billing_type = 'BOLETO'
                         ORDER BY pg.criado_em DESC LIMIT 1) AS boleto_id,
                       p.criado_em
                  FROM pedidos p
                  LEFT JOIN LATERAL (
                       SELECT SUM(pi.quantidade) AS quantidade FROM pedidos_itens pi WHERE pi.pedido_id = p.id
                  ) q ON TRUE
                {where}
                ORDER BY {data_compra} DESC, p.criado_em DESC
                LIMIT %s OFFSET %s
                """,
                tuple(params + [limit, offset]),
            )
            return total, [dict(r) for r in cur.fetchall()]

    def create_boleto(self, data: Dict[str, Any]) -> str:
        new_id = str(uuid.uuid4())
        # Boletos vivem em `pagamentos` (billing_type = 'BOLETO').
        with get_db_cursor() as cur:
            cur.execute(
                """
                INSERT INTO pagamentos (id, pedido_id, polo_id, gateway, billing_type, valor, status,
                                        vencimento_em, gateway_payment_id, asaas_payment_id, boleto_url,
                                        criado_em, atualizado_em)
                VALUES (%s, %s, %s, 'asaas', 'BOLETO', %s, %s, %s, %s, %s, %s, now(), now())
                """,
                (
                    new_id,
                    data.get("compra_id"),
                    data["polo_id"],
                    data.get("valor"),
                    data.get("status", "pendente"),
                    data.get("data_vencimento"),
                    data.get("asaas_id"),
                    data.get("asaas_id"),
                    data.get("url_pdf"),
                ),
            )
        return new_id

    def get_boleto(self, boleto_id: str) -> Optional[Dict[str, Any]]:
        with get_db_cursor() as cur:
            cur.execute(
                f"SELECT {_COLUNAS_BOLETO} FROM pagamentos WHERE id = %s AND billing_type = 'BOLETO' LIMIT 1",
                (str(boleto_id),),
            )
            row = cur.fetchone()
            return dict(row) if row else None

    def list_boletos(
        self,
        polo_id: str,
        data_inicio: Optional[date] = None,
        data_fim: Optional[date] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Tuple[int, List[Dict[str, Any]]]:
        conds = ["polo_id = %s", "billing_type = 'BOLETO'"]
        params: List[Any] = [str(polo_id)]
        if data_inicio:
            conds.append("vencimento_em >= %s")
            params.append(data_inicio)
        if data_fim:
            conds.append("vencimento_em <= %s")
            params.append(data_fim)
        where = "WHERE " + " AND ".join(conds)
        with get_db_cursor() as cur:
            cur.execute(f"SELECT COUNT(*) as total FROM pagamentos {where}", tuple(params))
            total = int(cur.fetchone()["total"])
            cur.execute(
                f"SELECT {_COLUNAS_BOLETO} FROM pagamentos {where} "
                "ORDER BY vencimento_em DESC NULLS LAST, criado_em DESC LIMIT %s OFFSET %s",
                tuple(params + [limit, offset]),
            )
            return total, [dict(r) for r in cur.fetchall()]

    # ---------- Licenças de alunos ----------

    def vincular_licenca_aluno(self, data: Dict[str, Any]) -> str:
        new_id = str(uuid.uuid4())
        with get_db_cursor() as cur:
            cur.execute(
                """
                INSERT INTO licencas_alunos (id, aluno_id, escola_id, polo_id, materia_id, movimentacao_id,
                                             numero_licenca, status, ativada_em)
                VALUES (%s, %s, %s, %s, %s, %s, %s, 'ativa', now())
                """,
                (new_id, data["aluno_id"], data.get("escola_id"), data.get("polo_id"),
                 data.get("materia_id"), data.get("movimentacao_id"),
                 data.get("numero_licenca") or gerar_numero_licenca()),
            )
        return new_id

    def get_turma(self, turma_id: str) -> Optional[Dict[str, Any]]:
        try:
            uuid.UUID(str(turma_id))
        except ValueError:
            return None
        with get_db_cursor() as cur:
            cur.execute("SELECT id, nome, polo_id, escola_id, curso_id FROM turmas WHERE id = %s", (str(turma_id),))
            row = cur.fetchone()
            return dict(row) if row else None

    def list_alunos_da_turma(self, turma_id: str) -> List[Dict[str, Any]]:
        with get_db_cursor() as cur:
            cur.execute(
                """
                SELECT a.id AS aluno_id, a.escola_id, a.polo_id, a.modalidade, a.numero_matricula,
                       concat_ws(' ', u.nome, u.sobrenome) AS nome
                  FROM turma_alunos ta
                  JOIN alunos a ON a.id = ta.aluno_id
                  LEFT JOIN usuarios u ON u.id = a.usuario_id
                 WHERE ta.turma_id = %s AND COALESCE(ta.status, 'ativo') = 'ativo' AND a.status = 'ativo'
                 ORDER BY u.nome, u.sobrenome
                """,
                (str(turma_id),),
            )
            return [dict(r) for r in cur.fetchall()]

    def get_licenca_por_numero(self, numero: str) -> Optional[Dict[str, Any]]:
        with get_db_cursor() as cur:
            cur.execute("SELECT * FROM licencas_alunos WHERE numero_licenca = %s", (numero,))
            row = cur.fetchone()
            return dict(row) if row else None

    def regerar_numero_licenca(self, licenca_id: str) -> str:
        numero = gerar_numero_licenca()
        with get_db_cursor() as cur:
            cur.execute("UPDATE licencas_alunos SET numero_licenca = %s WHERE id = %s", (numero, str(licenca_id)))
        return numero

    def get_licenca_aluno_ativa(
        self, aluno_id: str, materia_id: Optional[str] = TODAS_DISCIPLINAS
    ) -> Optional[Dict[str, Any]]:
        sql = "SELECT * FROM licencas_alunos WHERE aluno_id = %s AND status = 'ativa'"
        params: List[Any] = [str(aluno_id)]
        if materia_id != TODAS_DISCIPLINAS:
            sql += " AND materia_id IS NOT DISTINCT FROM %s::uuid"
            params.append(str(materia_id) if materia_id else None)
        with get_db_cursor() as cur:
            cur.execute(sql + " ORDER BY ativada_em DESC LIMIT 1", tuple(params))
            row = cur.fetchone()
            return dict(row) if row else None

    def get_licenca_aluno(self, licenca_id: str) -> Optional[Dict[str, Any]]:
        with get_db_cursor() as cur:
            cur.execute("SELECT * FROM licencas_alunos WHERE id = %s", (str(licenca_id),))
            row = cur.fetchone()
            return dict(row) if row else None

    def list_licencas_aluno_ativas(self, aluno_id: str) -> List[Dict[str, Any]]:
        with get_db_cursor() as cur:
            cur.execute(
                """
                SELECT la.*, d.nome AS disciplina_nome
                  FROM licencas_alunos la
                  LEFT JOIN disciplinas d ON d.id = la.materia_id
                 WHERE la.aluno_id = %s AND la.status = 'ativa'
                 ORDER BY la.ativada_em DESC
                """,
                (str(aluno_id),),
            )
            return [dict(r) for r in cur.fetchall()]

    def devolver_licenca_aluno(self, licenca_id: str) -> None:
        with get_db_cursor() as cur:
            cur.execute(
                "UPDATE licencas_alunos SET status = 'devolvida', cancelada_em = now() WHERE id = %s",
                (str(licenca_id),),
            )

    def count_licencas_vendidas_polo(self, polo_id: str) -> int:
        with get_db_cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) as total FROM licencas_alunos WHERE polo_id = %s AND status = 'ativa'",
                (str(polo_id),),
            )
            return int(cur.fetchone()["total"])

    def count_licencas_vendidas_escola(self, escola_id: str) -> int:
        with get_db_cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) as total FROM licencas_alunos WHERE escola_id = %s AND status = 'ativa'",
                (str(escola_id),),
            )
            return int(cur.fetchone()["total"])

    def list_alunos_licenciados_escola(
        self, escola_id: str, limit: int = 50, offset: int = 0
    ) -> Tuple[int, List[Dict[str, Any]]]:
        with get_db_cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) as total FROM licencas_alunos WHERE escola_id = %s", (str(escola_id),)
            )
            total = int(cur.fetchone()["total"])
            cur.execute(
                """
                SELECT la.id, la.aluno_id, u.nome, u.sobrenome, la.status, la.ativada_em
                FROM licencas_alunos la
                JOIN alunos al ON al.id = la.aluno_id
                JOIN usuarios u ON u.id = al.usuario_id
                WHERE la.escola_id = %s
                ORDER BY la.ativada_em DESC LIMIT %s OFFSET %s
                """,
                (str(escola_id), limit, offset),
            )
            return total, [dict(r) for r in cur.fetchall()]

    def top_alunos_escola(self, escola_id: str, limit: int = 10) -> List[Dict[str, Any]]:
        with get_db_cursor() as cur:
            cur.execute(
                """
                SELECT la.aluno_id, u.nome, u.sobrenome, COUNT(*) as qtd_licencas
                FROM licencas_alunos la
                JOIN alunos al ON al.id = la.aluno_id
                JOIN usuarios u ON u.id = al.usuario_id
                WHERE la.escola_id = %s
                GROUP BY la.aluno_id, u.nome, u.sobrenome
                ORDER BY qtd_licencas DESC LIMIT %s
                """,
                (str(escola_id), limit),
            )
            return [dict(r) for r in cur.fetchall()]

    def evolucao_escola(self, escola_id: str, meses: int = 12) -> List[Dict[str, Any]]:
        with get_db_cursor() as cur:
            cur.execute(
                """
                SELECT date_trunc('month', criado_em) as mes_ref,
                       SUM(CASE WHEN tipo = 'venda_aluno' THEN quantidade ELSE 0 END) as vendidas,
                       SUM(CASE WHEN tipo = 'distribuicao_polo_escola' THEN quantidade ELSE 0 END) as distribuidas
                FROM licencas_movimentacoes
                WHERE escola_id = %s AND criado_em >= now() - (%s || ' months')::interval
                GROUP BY mes_ref
                ORDER BY mes_ref ASC
                """,
                (str(escola_id), str(meses)),
            )
            return [dict(r) for r in cur.fetchall()]

    # ---------- Alunos ----------

    def list_usuarios_aluno_disponiveis(self, polo_id: str, escola_id: Optional[str], somente_polo: bool, q: Optional[str], limit: int, offset: int) -> Tuple[int, List[Dict[str, Any]]]:
        conds = ["lower(p.nome) = 'aluno'", "u.status = 'ativo'", "NOT EXISTS (SELECT 1 FROM alunos a WHERE a.usuario_id = u.id)"]
        params: List[Any] = [str(polo_id)]
        conds.append("u.polo_id = %s" if somente_polo else "(u.polo_id = %s OR (u.polo_id IS NULL AND u.escola_id IS NULL))")
        if escola_id:
            conds.append("(u.escola_id IS NULL OR u.escola_id = %s)")
            params.append(str(escola_id))
        else:
            conds.append("u.escola_id IS NULL")
        if q and q.strip():
            conds.append("(lower(concat_ws(' ', u.nome, u.sobrenome)) LIKE %s OR lower(u.email) LIKE %s OR u.cpf LIKE %s)")
            like = f"%{q.strip().lower()}%"
            params.extend([like, like, like])
        where = " AND ".join(conds)
        with self._cursor() as cur:
            cur.execute(f"SELECT COUNT(*) AS total FROM usuarios u JOIN perfis p ON p.id = u.perfil_id WHERE {where}", tuple(params))
            total = int(cur.fetchone()["total"])
            cur.execute(f"""
                SELECT u.id, u.nome, u.sobrenome, u.email, u.cpf, u.polo_id, u.escola_id, u.status, p.nome AS perfil_nome
                FROM usuarios u JOIN perfis p ON p.id = u.perfil_id WHERE {where}
                ORDER BY u.nome, u.id LIMIT %s OFFSET %s
            """, tuple(params + [limit, offset]))
            return total, [dict(row) for row in cur.fetchall()]

    def aluno_existe_para_usuario(self, usuario_id: str) -> bool:
        with self._cursor() as cur:
            cur.execute("SELECT 1 FROM alunos WHERE usuario_id = %s LIMIT 1", (usuario_id,))
            return cur.fetchone() is not None

    def create_aluno_de_usuario(self, data: Dict[str, Any]) -> str:
        aluno_id = str(uuid.uuid4())
        with self._cursor() as cur:
            cur.execute(f"""
                INSERT INTO alunos (id, usuario_id, polo_id, escola_id, modalidade, numero_matricula,
                                    data_nascimento, status, ultima_movimentacao_em, criado_em, atualizado_em)
                VALUES (%s, %s, %s, %s, %s,
                        {sql_nova_matricula()},
                        %s, 'ativo', now(), now(), now())
            """, (aluno_id, data["usuario_id"], data["polo_id"], data.get("escola_id"), data["modalidade"], data["data_nascimento"]))
        return aluno_id

    def get_aluno_usuario(self, aluno_id: str) -> Optional[Dict[str, Any]]:
        """Resolve por alunos.id (id canônico); retorna a linha de usuarios (id = usuarios.id) + dados de alunos."""
        with self._cursor() as cur:
            cur.execute(
                """
                SELECT u.*, a.id AS aluno_id, a.numero_matricula, a.data_nascimento,
                       a.modalidade, a.status AS aluno_status
                FROM alunos a JOIN usuarios u ON u.id = a.usuario_id
                WHERE a.id::text = %s
                LIMIT 1
                """,
                (str(aluno_id),),
            )
            row = cur.fetchone()
            return dict(row) if row else None

    def list_alunos_polo(
        self,
        polo_id: str,
        q: Optional[str] = None,
        escola_id: Optional[str] = None,
        status_filter: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Tuple[int, List[Dict[str, Any]]]:
        conds = ["a.polo_id = %s"]
        params: List[Any] = [str(polo_id)]
        if q:
            conds.append(
                "(lower(concat_ws(' ', u.nome, u.sobrenome)) LIKE %s OR lower(u.email) LIKE %s "
                f"OR {sql_matricula('a.numero_matricula')} "
                "OR regexp_replace(coalesce(u.cpf,''), '[^0-9]', '', 'g') LIKE %s)"
            )
            like = f"%{q.lower()}%"
            digits = "".join(filter(str.isdigit, q))
            params.extend([like, like, like_matricula(q), f"%{digits}%" if digits else "no-digits"])
        if escola_id:
            conds.append("a.escola_id = %s")
            params.append(str(escola_id))
        if status_filter:
            conds.append("a.status = %s")
            params.append(status_filter)
        where = "WHERE " + " AND ".join(conds)
        with get_db_cursor() as cur:
            cur.execute(
                f"SELECT COUNT(*) AS total FROM alunos a JOIN usuarios u ON u.id = a.usuario_id {where}",
                tuple(params),
            )
            total = int(cur.fetchone()["total"])
            cur.execute(
                f"""
                SELECT a.id, u.id AS usuario_id, u.nome, u.sobrenome, u.email, u.cpf, u.criado_em,
                       a.polo_id, a.escola_id, a.modalidade, a.status,
                       a.numero_matricula, a.data_nascimento,
                       COALESCE(pr.presentes, 0) AS presentes, COALESCE(pr.total_aulas, 0) AS total_aulas
                FROM alunos a
                JOIN usuarios u ON u.id = a.usuario_id
                LEFT JOIN LATERAL (
                    SELECT COUNT(*) FILTER (WHERE p.presente) AS presentes, COUNT(*) AS total_aulas
                    FROM presencas p WHERE p.aluno_id = a.id
                ) pr ON TRUE
                {where}
                ORDER BY u.nome ASC LIMIT %s OFFSET %s
                """,
                tuple(params + [limit, offset]),
            )
            return total, [dict(r) for r in cur.fetchall()]

    def create_aluno(self, data: Dict[str, Any]) -> str:
        """Cria usuarios + alunos na mesma transação (matrícula NX-AAAA-NNNNNNN); retorna alunos.id."""
        usuario_id = str(uuid.uuid4())
        aluno_id = str(uuid.uuid4())
        with get_db_cursor() as cur:
            cur.execute(
                """
                INSERT INTO usuarios (
                    id, nome, sobrenome, email, cpf, senha_hash, senha_algoritmo,
                    perfil_id, polo_id, escola_id, status,
                    doc_internacional_tipo, doc_internacional_numero, doc_internacional_pais,
                    criado_em, atualizado_em
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'ativo', %s, %s, %s, now(), now())
                """,
                (
                    usuario_id,
                    data.get("nome", ""),
                    data.get("sobrenome", ""),
                    data.get("email"),
                    data.get("cpf"),
                    data.get("senha_hash"),
                    data.get("senha_algoritmo", "argon2id"),
                    data.get("perfil_id"),
                    data.get("polo_id"),
                    data.get("escola_id"),
                    data.get("doc_internacional_tipo"),
                    data.get("doc_internacional_numero"),
                    data.get("doc_internacional_pais"),
                ),
            )
            cur.execute(
                f"""
                INSERT INTO alunos (
                    id, usuario_id, polo_id, escola_id, modalidade, numero_matricula,
                    data_nascimento, status, ultima_movimentacao_em, criado_em, atualizado_em
                ) VALUES (
                    %s, %s, %s, %s, %s,
                    {sql_nova_matricula()},
                    %s, 'ativo', now(), now(), now()
                )
                """,
                (
                    aluno_id,
                    usuario_id,
                    data.get("polo_id"),
                    data.get("escola_id"),
                    data.get("modalidade", "polo"),
                    data.get("data_nascimento"),
                ),
            )
        return aluno_id

    def create_turma_escola(self, data: Dict[str, Any]) -> str:
        new_id = str(uuid.uuid4())
        with get_db_cursor() as cur:
            cur.execute(
                """
                INSERT INTO turmas (id, curso_id, polo_id, escola_id, nome, data_inicio, data_fim,
                                    criado_em, atualizado_em)
                VALUES (%s, %s, %s, %s, %s, %s, %s, now(), now())
                """,
                (
                    new_id,
                    data.get("curso_id"),
                    data.get("polo_id"),
                    data["escola_id"],
                    data["nome"],
                    data.get("data_inicio"),
                    data.get("data_fim"),
                ),
            )
        return new_id

    def list_turmas_escola(self, escola_id: str, limit: int = 50, offset: int = 0) -> Tuple[int, List[Dict[str, Any]]]:
        with get_db_cursor() as cur:
            cur.execute("SELECT COUNT(*) AS total FROM turmas WHERE escola_id = %s", (str(escola_id),))
            total = int(cur.fetchone()["total"])
            cur.execute(
                """
                SELECT t.*, (SELECT COUNT(*) FROM turma_alunos ta WHERE ta.turma_id = t.id) AS total_alunos
                FROM turmas t WHERE t.escola_id = %s
                ORDER BY t.nome ASC LIMIT %s OFFSET %s
                """,
                (str(escola_id), limit, offset),
            )
            return total, [dict(r) for r in cur.fetchall()]

    def list_aulas_escola(
        self, escola_id: str, limit: int = 50, offset: int = 0
    ) -> Tuple[int, List[Dict[str, Any]]]:
        with get_db_cursor() as cur:
            cur.execute("SELECT COUNT(*) AS total FROM aulas WHERE escola_id = %s", (str(escola_id),))
            total = int(cur.fetchone()["total"])
            cur.execute(
                """
                SELECT a.id, a.professor_id, u.nome AS professor_nome, a.materia_id,
                       a.data_aula, a.conteudo, a.total_aulas_previstas, a.criado_em
                FROM aulas a
                JOIN professores p ON p.id = a.professor_id
                JOIN usuarios u ON u.id = p.usuario_id
                WHERE a.escola_id = %s
                ORDER BY a.data_aula DESC, a.id
                LIMIT %s OFFSET %s
                """,
                (str(escola_id), limit, offset),
            )
            return total, [dict(row) for row in cur.fetchall()]

    def update_aluno(self, usuario_id: str, data: Dict[str, Any]) -> None:
        usuario_cols = {k: v for k, v in data.items() if k in ("nome", "sobrenome", "email", "escola_id")}
        aluno_cols = {k: v for k, v in data.items() if k in ("modalidade", "status", "escola_id", "data_nascimento")}
        if usuario_cols:
            self.update_usuario(usuario_id, usuario_cols)
        if aluno_cols:
            sets = ", ".join(f"{k} = %s" for k in aluno_cols)
            with get_db_cursor() as cur:
                cur.execute(
                    f"UPDATE alunos SET {sets}, ultima_movimentacao_em = now(), atualizado_em = now() WHERE usuario_id = %s",
                    tuple(list(aluno_cols.values()) + [str(usuario_id)]),
                )

    def create_password_reset(self, usuario_id: str, token_hash: str, expira_em: Any) -> None:
        with get_db_cursor() as cur:
            cur.execute(
                """
                INSERT INTO password_reset (usuario_id, token_hash, expira_em, criado_em, atualizado_em)
                VALUES (%s, %s, %s, now(), now())
                """,
                (str(usuario_id), token_hash, expira_em),
            )

    def registrar_nota(self, data: Dict[str, Any]) -> str:
        new_id = str(uuid.uuid4())
        with get_db_cursor() as cur:
            cur.execute(
                """
                INSERT INTO notas (id, aluno_id, disciplina_id, turma_id, origem, valor, lancado_por, lancado_em, criado_em, atualizado_em)
                SELECT %s, a.id, %s, %s, 'polo', %s, %s, now(), now(), now()
                FROM alunos a WHERE a.id::text = %s
                """,
                (
                    new_id,
                    data["materia_id"],
                    data.get("turma_id"),
                    data["valor"],
                    data.get("lancado_por"),
                    str(data["aluno_id"]),
                ),
            )
            if cur.rowcount == 0:
                raise ValueError("Aluno não encontrado")
        return new_id

    def contar_presencas_aluno(self, aluno_id: str) -> Tuple[int, int]:
        with get_db_cursor() as cur:
            cur.execute(
                """
                SELECT COUNT(*) FILTER (WHERE p.presente) AS presentes, COUNT(*) AS total
                FROM presencas p JOIN alunos a ON a.id = p.aluno_id
                WHERE a.id::text = %s
                """,
                (str(aluno_id),),
            )
            row = cur.fetchone()
            return int(row["presentes"] or 0), int(row["total"] or 0)

    def create_requisicao(self, data: Dict[str, Any]) -> str:
        new_id = str(uuid.uuid4())
        with get_db_cursor() as cur:
            cur.execute(
                """
                INSERT INTO requisicoes_troca (
                    id, aluno_id, tipo, polo_origem_id, polo_destino_id, modalidade_destino,
                    status, solicitado_por, criado_em
                ) VALUES (%s, %s, %s, %s, %s, %s, 'pendente', %s, now())
                """,
                (
                    new_id,
                    data["aluno_id"],
                    data["tipo"],
                    data.get("polo_origem_id"),
                    data.get("polo_destino_id"),
                    data.get("modalidade_destino"),
                    data.get("solicitado_por"),
                ),
            )
        return new_id

    def list_requisicoes(
        self,
        polo_id: str,
        tipo: Optional[str] = None,
        status_filter: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Tuple[int, List[Dict[str, Any]]]:
        conds = ["polo_origem_id = %s"]
        params: List[Any] = [str(polo_id)]
        if tipo:
            conds.append("tipo = %s")
            params.append(tipo)
        if status_filter:
            conds.append("status = %s")
            params.append(status_filter)
        where = "WHERE " + " AND ".join(conds)
        with get_db_cursor() as cur:
            cur.execute(f"SELECT COUNT(*) as total FROM requisicoes_troca {where}", tuple(params))
            total = int(cur.fetchone()["total"])
            cur.execute(
                f"SELECT * FROM requisicoes_troca {where} ORDER BY criado_em DESC LIMIT %s OFFSET %s",
                tuple(params + [limit, offset]),
            )
            return total, [dict(r) for r in cur.fetchall()]

    def list_alunos_desistentes(self, polo_id: str, dias_limite: int = 365) -> List[Dict[str, Any]]:
        with get_db_cursor() as cur:
            cur.execute(
                """
                SELECT a.id, u.nome, u.sobrenome, a.polo_id, u.ultimo_login_em,
                       COALESCE(a.ultima_movimentacao_em, a.atualizado_em) AS atualizado_em
                FROM alunos a JOIN usuarios u ON u.id = a.usuario_id
                WHERE a.polo_id = %s AND a.status = 'ativo'
                  AND COALESCE(a.ultima_movimentacao_em, a.atualizado_em, a.criado_em) < now() - (%s || ' days')::interval
                """,
                (str(polo_id), str(dias_limite)),
            )
            return [dict(r) for r in cur.fetchall()]

    def marcar_aluno_desistente(self, aluno_id: str) -> None:
        with get_db_cursor() as cur:
            cur.execute(
                "UPDATE alunos SET status = 'desistente', atualizado_em = now() WHERE id = %s",
                (str(aluno_id),),
            )

    # ---------- Professores ----------

    def create_professor(self, data: Dict[str, Any]) -> str:
        new_id = str(uuid.uuid4())
        with get_db_cursor() as cur:
            cur.execute(
                """
                INSERT INTO professores (
                    id, usuario_id, polo_id, escola_id, materias, data_inicio,
                    quantidade_aulas, horas_totais, valor_hora_aula, pix, conteudo_programatico, status, criado_em
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'ativo', now())
                """,
                (
                    new_id,
                    data["usuario_id"],
                    data.get("polo_id"),
                    data.get("escola_id"),
                    json.dumps(data.get("materias", [])),
                    data.get("data_inicio"),
                    data.get("quantidade_aulas", 0),
                    data.get("horas_totais", 0),
                    data.get("valor_hora_aula"),
                    data.get("pix"),
                    data.get("conteudo_programatico"),
                ),
            )
        return new_id

    def get_professor(self, professor_id: str) -> Optional[Dict[str, Any]]:
        with get_db_cursor() as cur:
            cur.execute(
                """
                SELECT prof.*, u.nome, u.email FROM professores prof
                JOIN usuarios u ON u.id = prof.usuario_id
                WHERE prof.id = %s LIMIT 1
                """,
                (str(professor_id),),
            )
            row = cur.fetchone()
            return dict(row) if row else None

    def update_professor(self, professor_id: str, data: Dict[str, Any]) -> None:
        if not data:
            return
        fields = []
        params: List[Any] = []
        for k, v in data.items():
            if k == "materias":
                fields.append("materias = %s")
                params.append(json.dumps(v))
            else:
                fields.append(f"{k} = %s")
                params.append(v)
        params.append(str(professor_id))
        with get_db_cursor() as cur:
            cur.execute(f"UPDATE professores SET {', '.join(fields)} WHERE id = %s", tuple(params))

    def list_professores(
        self,
        polo_id: str,
        data_inicio: Optional[date] = None,
        data_fim: Optional[date] = None,
        limit: int = 50,
        offset: int = 0,
        escola_id: Optional[str] = None,
    ) -> Tuple[int, List[Dict[str, Any]]]:
        conds = [
            "EXISTS (SELECT 1 FROM professor_lotacoes pl "
            "WHERE pl.professor_id = prof.id AND pl.polo_id = %s)"
        ]
        params: List[Any] = [str(polo_id)]
        if escola_id:
            conds.append(
                "EXISTS (SELECT 1 FROM professor_lotacoes pl "
                "WHERE pl.professor_id = prof.id AND pl.escola_id = %s)"
            )
            params.append(str(escola_id))
        if data_inicio:
            conds.append("prof.data_inicio >= %s")
            params.append(data_inicio)
        if data_fim:
            conds.append("prof.data_inicio <= %s")
            params.append(data_fim)
        where = "WHERE " + " AND ".join(conds)
        with get_db_cursor() as cur:
            cur.execute(f"SELECT COUNT(*) as total FROM professores prof {where}", tuple(params))
            total = int(cur.fetchone()["total"])
            cur.execute(
                f"""
                SELECT prof.*, u.nome, u.email FROM professores prof
                JOIN usuarios u ON u.id = prof.usuario_id
                {where}
                ORDER BY u.nome ASC LIMIT %s OFFSET %s
                """,
                tuple(params + [limit, offset]),
            )
            return total, [dict(r) for r in cur.fetchall()]

    def dashboard_professores(
        self, polo_id: str, data_inicio: Optional[date], data_fim: Optional[date]
    ) -> Dict[str, Any]:
        conds = ["polo_id = %s"]
        params: List[Any] = [str(polo_id)]
        if data_inicio:
            conds.append("data_aula >= %s")
            params.append(data_inicio)
        if data_fim:
            conds.append("data_aula <= %s")
            params.append(data_fim)
        where = "WHERE " + " AND ".join(conds)
        with get_db_cursor() as cur:
            cur.execute(
                f"SELECT COUNT(*) as qtd, COALESCE(SUM(total_aulas_previstas), 0) as horas FROM aulas {where}",
                tuple(params),
            )
            row = cur.fetchone()
            return {"quantidade_aulas": int(row["qtd"] or 0), "horas_aulas": float(row["horas"] or 0)}

    def list_anexos_professor(
        self, professor_id: str, data_inicio: Optional[date], data_fim: Optional[date]
    ) -> List[Dict[str, Any]]:
        conds = ["a.professor_id = %s"]
        params: List[Any] = [str(professor_id)]
        if data_inicio:
            conds.append("aula.data_aula >= %s")
            params.append(data_inicio)
        if data_fim:
            conds.append("aula.data_aula <= %s")
            params.append(data_fim)
        where = "WHERE " + " AND ".join(conds)
        with get_db_cursor() as cur:
            cur.execute(
                f"""
                SELECT a.*, aula.data_aula, aula.materia_id FROM anexos_aula a
                JOIN aulas aula ON aula.id = a.aula_id
                {where}
                ORDER BY aula.data_aula DESC
                """,
                tuple(params),
            )
            return [dict(r) for r in cur.fetchall()]

    def list_atas_professor(self, professor_id: str) -> List[Dict[str, Any]]:
        with get_db_cursor() as cur:
            cur.execute(
                "SELECT * FROM atas WHERE professor_id = %s ORDER BY criado_em DESC", (str(professor_id),)
            )
            return [dict(r) for r in cur.fetchall()]

    def list_chamada(self, professor_id: str, materia_id: str) -> List[Dict[str, Any]]:
        with get_db_cursor() as cur:
            cur.execute(
                """
                SELECT p.aluno_id, u.nome,
                       COUNT(*) FILTER (WHERE p.presente) as presencas,
                       COUNT(*) as total_registros,
                       MAX(aula.total_aulas_previstas) as total_previsto
                FROM presencas p
                JOIN aulas aula ON aula.id = p.aula_id
                JOIN usuarios u ON u.id = p.aluno_id
                WHERE aula.professor_id = %s AND aula.materia_id = %s
                GROUP BY p.aluno_id, u.nome
                """,
                (str(professor_id), str(materia_id)),
            )
            return [dict(r) for r in cur.fetchall()]

    # ---------- Gestão pedagógica ----------

    def create_feed_post(self, data: Dict[str, Any]) -> str:
        new_id = str(uuid.uuid4())
        with get_db_cursor() as cur:
            cur.execute(
                """
                INSERT INTO feed_noticias (id, autor_id, titulo, conteudo, tags, polo_id, criado_em)
                VALUES (%s, %s, %s, %s, %s, %s, now())
                """,
                (new_id, data["autor_id"], data["titulo"], data["conteudo"], json.dumps(data.get("tags", [])), data.get("polo_id")),
            )
        return new_id

    def list_feed_posts(
        self, polo_id: Optional[str], limit: int, offset: int
    ) -> Tuple[int, List[Dict[str, Any]]]:
        where = "WHERE polo_id = %s" if polo_id else ""
        params = [str(polo_id)] if polo_id else []
        with get_db_cursor() as cur:
            cur.execute(f"SELECT COUNT(*) as total FROM feed_noticias {where}", tuple(params))
            total = int(cur.fetchone()["total"])
            cur.execute(
                f"SELECT * FROM feed_noticias {where} ORDER BY criado_em DESC LIMIT %s OFFSET %s",
                tuple(params + [limit, offset]),
            )
            return total, [dict(r) for r in cur.fetchall()]

    def create_lembrete(self, data: Dict[str, Any]) -> str:
        new_id = str(uuid.uuid4())
        with get_db_cursor() as cur:
            cur.execute(
                """
                INSERT INTO lembretes (id, usuario_id, titulo, mensagem, data_expiracao, criado_em)
                VALUES (%s, %s, %s, %s, %s, now())
                """,
                (new_id, data.get("usuario_id"), data["titulo"], data["mensagem"], data.get("data_expiracao")),
            )
        return new_id

    def list_lembretes(
        self, usuario_id: Optional[str], limit: int, offset: int
    ) -> Tuple[int, List[Dict[str, Any]]]:
        where = "WHERE usuario_id = %s" if usuario_id else ""
        params = [str(usuario_id)] if usuario_id else []
        with get_db_cursor() as cur:
            cur.execute(f"SELECT COUNT(*) as total FROM lembretes {where}", tuple(params))
            total = int(cur.fetchone()["total"])
            cur.execute(
                f"SELECT * FROM lembretes {where} ORDER BY criado_em DESC LIMIT %s OFFSET %s",
                tuple(params + [limit, offset]),
            )
            return total, [dict(r) for r in cur.fetchall()]

    def create_calendario_ead(self, data: Dict[str, Any]) -> str:
        new_id = str(uuid.uuid4())
        with get_db_cursor() as cur:
            cur.execute(
                """
                INSERT INTO calendario_ead (id, materia_id, data_liberacao, semestre, ano, criado_por, criado_em)
                VALUES (%s, %s, %s, %s, %s, %s, now())
                """,
                (new_id, data["materia_id"], data["data_liberacao"], data.get("semestre"), data.get("ano"), data.get("criado_por")),
            )
        return new_id

    def list_calendario_ead(self, limit: int, offset: int) -> Tuple[int, List[Dict[str, Any]]]:
        with get_db_cursor() as cur:
            cur.execute("SELECT COUNT(*) as total FROM calendario_ead")
            total = int(cur.fetchone()["total"])
            cur.execute(
                "SELECT * FROM calendario_ead ORDER BY data_liberacao ASC LIMIT %s OFFSET %s",
                (limit, offset),
            )
            return total, [dict(r) for r in cur.fetchall()]

    # ---------- Treinamentos ----------

    def list_treinamentos(self, limit: int, offset: int) -> Tuple[int, List[Dict[str, Any]]]:
        with get_db_cursor() as cur:
            cur.execute("SELECT COUNT(*) as total FROM treinamentos")
            total = int(cur.fetchone()["total"])
            cur.execute(
                "SELECT * FROM treinamentos ORDER BY criado_em DESC LIMIT %s OFFSET %s", (limit, offset)
            )
            return total, [dict(r) for r in cur.fetchall()]

    def inscrever_treinamento(self, treinamento_id: str, professor_id: str) -> str:
        new_id = str(uuid.uuid4())
        with get_db_cursor() as cur:
            cur.execute(
                """
                INSERT INTO treinamentos_inscricoes (id, treinamento_id, professor_id, status, criado_em)
                VALUES (%s, %s, %s, 'inscrito', now())
                """,
                (new_id, treinamento_id, professor_id),
            )
        return new_id

    def list_treinamentos_professor(self, professor_id: str) -> List[Dict[str, Any]]:
        with get_db_cursor() as cur:
            cur.execute(
                """
                SELECT ti.*, t.titulo, t.carga_horaria FROM treinamentos_inscricoes ti
                JOIN treinamentos t ON t.id = ti.treinamento_id
                WHERE ti.professor_id = %s
                ORDER BY ti.criado_em DESC
                """,
                (str(professor_id),),
            )
            return [dict(r) for r in cur.fetchall()]

    # ---------- Auditoria ----------

    def record_audit_log(
        self,
        usuario_id: Optional[str],
        acao: str,
        entidade: str,
        entidade_id: Optional[str] = None,
        dados_antes: Optional[Dict[str, Any]] = None,
        dados_depois: Optional[Dict[str, Any]] = None,
        ip: Optional[str] = None,
    ) -> None:
        with self._cursor() as cur:
            cur.execute(
                """
                INSERT INTO logs_auditoria (
                    usuario_id, acao, entidade, entidade_id, dados_antes, dados_depois, ip, criado_em, atualizado_em
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, now(), now())
                """,
                (
                    str(usuario_id) if usuario_id else None,
                    acao,
                    entidade,
                    str(entidade_id) if entidade_id else None,
                    json.dumps(dados_antes, default=str) if dados_antes is not None else None,
                    json.dumps(dados_depois, default=str) if dados_depois is not None else None,
                    ip,
                ),
            )


class InMemoryPolosEscolasRepository:
    """Implementação em memória para testes unitários isolados."""

    def __init__(self) -> None:
        self._criacao_polo_lock = RLock()
        self.usuarios: Dict[str, Dict[str, Any]] = {}
        self.alunos: Dict[str, Dict[str, Any]] = {}
        self.perfis: Dict[str, str] = {
            "admin": "perfil-admin",
            "secretario_geral": "perfil-secgeral",
            "coordenador_polo": "perfil-coordpolo",
            "secretario_escola": "perfil-secescola",
            "professor": "perfil-professor",
            "monitor": "perfil-monitor",
            "aluno": "perfil-aluno",
        }
        self.polos: Dict[str, Dict[str, Any]] = {}
        self.escolas: Dict[str, Dict[str, Any]] = {}
        self.estoques: Dict[Tuple[str, str], Dict[str, Any]] = {}
        self.compras: Dict[str, Dict[str, Any]] = {}
        self.movimentacoes: Dict[str, Dict[str, Any]] = {}
        self.pedidos_creditados: set = set()
        self.boletos: Dict[str, Dict[str, Any]] = {}
        self.licencas_alunos: Dict[str, Dict[str, Any]] = {}
        self.notas: Dict[str, Dict[str, Any]] = {}
        self.requisicoes: Dict[str, Dict[str, Any]] = {}
        self.professores: Dict[str, Dict[str, Any]] = {}
        self.aulas: Dict[str, Dict[str, Any]] = {}
        self.anexos: Dict[str, Dict[str, Any]] = {}
        self.atas: Dict[str, Dict[str, Any]] = {}
        self.presencas: Dict[str, Dict[str, Any]] = {}
        self.feed: Dict[str, Dict[str, Any]] = {}
        self.lembretes: Dict[str, Dict[str, Any]] = {}
        self.calendario_ead: Dict[str, Dict[str, Any]] = {}
        self.treinamentos: Dict[str, Dict[str, Any]] = {}
        self.treinamentos_inscricoes: Dict[str, Dict[str, Any]] = {}
        self.logs_auditoria: List[Dict[str, Any]] = []

    @contextmanager
    def transacao_criacao_polo(self) -> Iterator[PolosEscolasRepositoryInterface]:
        with self._criacao_polo_lock:
            usuarios, polos, escolas, alunos, logs = deepcopy((self.usuarios, self.polos, self.escolas, self.alunos, self.logs_auditoria))
            try:
                yield self
            except BaseException:
                self.usuarios.clear()
                self.usuarios.update(usuarios)
                self.polos.clear()
                self.polos.update(polos)
                self.escolas.clear()
                self.escolas.update(escolas)
                self.alunos.clear()
                self.alunos.update(alunos)
                self.logs_auditoria[:] = logs
                raise

    def transacao_criacao_escola(self) -> ContextManager[PolosEscolasRepositoryInterface]:
        return self.transacao_criacao_polo()

    def get_usuario_para_vinculo(self, usuario_id: str) -> Optional[Dict[str, Any]]:
        return self.get_usuario_by_id(usuario_id)

    # ---------- Usuários ----------

    def get_perfil_id_by_nome(self, nome: str) -> Optional[str]:
        return self.perfis.get(nome.strip().lower())

    def get_usuario_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        email_clean = email.strip().lower()
        for u in self.usuarios.values():
            if (u.get("email") or "").lower() == email_clean:
                return u.copy()
        return None

    def get_usuario_by_cpf(self, cpf: str) -> Optional[Dict[str, Any]]:
        clean = "".join(filter(str.isdigit, cpf))
        for u in self.usuarios.values():
            if "".join(filter(str.isdigit, u.get("cpf") or "")) == clean:
                return u.copy()
        return None

    def get_usuario_by_id(self, usuario_id: str) -> Optional[Dict[str, Any]]:
        u = self.usuarios.get(str(usuario_id))
        return u.copy() if u else None

    def get_usuarios_by_ids(self, usuario_ids: List[str]) -> Dict[str, Dict[str, Any]]:
        result: Dict[str, Dict[str, Any]] = {}
        for usuario_id in usuario_ids:
            u = self.usuarios.get(str(usuario_id))
            if u:
                result[str(usuario_id)] = u.copy()
        return result

    def create_usuario(self, data: Dict[str, Any]) -> str:
        new_id = str(uuid.uuid4())
        self.usuarios[new_id] = {"id": new_id, "status": "ativo", "criado_em": _now(), "atualizado_em": _now(), **data}
        return new_id

    def update_usuario(self, usuario_id: str, data: Dict[str, Any]) -> None:
        u = self.usuarios.get(str(usuario_id))
        if u:
            u.update(data)
            u["atualizado_em"] = _now()

    # NOVO: lista usuários de um perfil para vinculação
    def list_usuarios_por_perfil(
        self,
        perfil_nome: Optional[str] = None,
        q: Optional[str] = None,
        polo_id: Optional[str] = None,
        escola_id: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
        incluir_sem_polo: bool = False,
    ) -> Tuple[int, List[Dict[str, Any]]]:
        items = list(self.usuarios.values())
        if perfil_nome:
            perfil_ids = {self.perfis[n] for n in nomes_equivalentes(perfil_nome) if n in self.perfis}
            items = [u for u in items if u.get("perfil_id") in perfil_ids]
        if q and q.strip():
            ql = q.strip().lower()
            items = [
                u for u in items
                if any(ql in value.lower() for value in (
                    " ".join(filter(None, (u.get("nome"), u.get("sobrenome")))),
                    u.get("email") or "",
                    u.get("cpf") or "",
                ))
            ]
        if polo_id:
            items = [
                u for u in items
                if str(u.get("polo_id")) == str(polo_id) or (incluir_sem_polo and not u.get("polo_id"))
            ]
        if escola_id:
            items = [u for u in items if str(u.get("escola_id")) == str(escola_id)]
        items.sort(key=lambda x: (x.get("nome") or "", str(x["id"])))
        return len(items), items[offset : offset + limit]

    # ---------- Polos ----------

    def create_polo(self, data: Dict[str, Any]) -> str:
        new_id = str(uuid.uuid4())
        self.polos[new_id] = {"id": new_id, "status": "ativo", "criado_em": _now(), "atualizado_em": _now(), **data}
        return new_id

    def update_polo(self, polo_id: str, data: Dict[str, Any]) -> None:
        p = self.polos.get(str(polo_id))
        if p:
            p.update(data)
            p["atualizado_em"] = _now()

    def get_polo(self, polo_id: str) -> Optional[Dict[str, Any]]:
        p = self.polos.get(str(polo_id))
        return p.copy() if p else None

    def list_polos(
        self, limit: int = 50, offset: int = 0, search: Optional[str] = None, polo_id: Optional[str] = None
    ) -> Tuple[int, List[Dict[str, Any]]]:
        items = sorted(self.polos.values(), key=lambda x: x["nome"])
        if search and search.strip():
            termo = search.strip().lower()
            items = [p for p in items if termo in str(p.get("nome") or "").lower()]
        if polo_id:
            items = [p for p in items if str(p.get("id")) == str(polo_id)]
        return len(items), items[offset : offset + limit]

    # ---------- Escolas ----------

    def create_escola(self, data: Dict[str, Any]) -> str:
        new_id = str(uuid.uuid4())
        self.escolas[new_id] = {"id": new_id, "status": "ativo", "criado_em": _now(), "atualizado_em": _now(), **data}
        return new_id

    def update_escola(self, escola_id: str, data: Dict[str, Any]) -> None:
        e = self.escolas.get(str(escola_id))
        if e:
            e.update(data)
            e["atualizado_em"] = _now()

    def get_escola(self, escola_id: str) -> Optional[Dict[str, Any]]:
        e = self.escolas.get(str(escola_id))
        if not e:
            return None
        return self._with_secretario(e)

    def _with_secretario(self, escola: Dict[str, Any]) -> Dict[str, Any]:
        data = escola.copy()
        perfis_sec = {self.perfis[n] for n in SECRETARIO_PERFIS if n in self.perfis}
        candidatos = sorted(
            (
                u for u in self.usuarios.values()
                if str(u.get("escola_id")) == str(escola["id"]) and u.get("perfil_id") in perfis_sec
            ),
            key=lambda u: u.get("criado_em") or _now(),
        )
        secretario = candidatos[0] if candidatos else None
        data["secretario_usuario_id"] = secretario["id"] if secretario else None
        data["secretario_nome"] = (secretario or {}).get("nome")
        data["secretario_email"] = (secretario or {}).get("email")
        data["secretario_cpf"] = (secretario or {}).get("cpf")
        polo = self.polos.get(str(escola.get("polo_id"))) if escola.get("polo_id") else None
        data["polo_nome"] = (polo or {}).get("nome")
        return data

    def list_escolas(
        self,
        polo_id: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
        q: Optional[str] = None,
        status_filter: Optional[str] = None,
        sem_polo: bool = False,
    ) -> Tuple[int, List[Dict[str, Any]]]:
        items = list(self.escolas.values())
        if polo_id:
            items = [e for e in items if str(e.get("polo_id")) == str(polo_id)]
        elif sem_polo:
            items = [e for e in items if not e.get("polo_id")]
        if q and q.strip():
            term = q.strip().lower()
            items = [
                e for e in items
                if term in str(e.get("nome") or "").lower()
                or term in str(e.get("cidade") or "").lower()
            ]
        if status_filter:
            items = [e for e in items if e.get("status") == status_filter]
        items.sort(key=lambda x: x["nome"])
        return len(items), [self._with_secretario(e) for e in items[offset : offset + limit]]

    # ---------- Estoque ----------

    def _estoque_key(
        self, polo_id: Optional[str], escola_id: Optional[str], materia_id: Optional[str] = None
    ) -> Tuple[str, str, str]:
        # Linha da escola não guarda polo_id (mesma regra do CHECK no Postgres).
        if escola_id:
            return ("", str(escola_id), str(materia_id) if materia_id else "")
        return (str(polo_id) if polo_id else "", "", str(materia_id) if materia_id else "")

    def get_estoque(
        self, polo_id: Optional[str] = None, escola_id: Optional[str] = None,
        materia_id: Optional[str] = TODAS_DISCIPLINAS,
    ) -> Dict[str, Any]:
        base = self._estoque_key(polo_id, escola_id)[:2]
        if materia_id == TODAS_DISCIPLINAS:
            linhas = [e for k, e in self.estoques.items() if k[:2] == base]
        else:
            e = self.estoques.get(self._estoque_key(polo_id, escola_id, materia_id))
            linhas = [e] if e else []
        return {
            "polo_id": None if escola_id else polo_id,
            "escola_id": escola_id,
            "materia_id": None if materia_id == TODAS_DISCIPLINAS else materia_id,
            "quantidade_disponivel": sum(e["quantidade_disponivel"] for e in linhas),
            "quantidade_vendida": sum(e["quantidade_vendida"] for e in linhas),
        }

    def ajustar_estoque(
        self,
        polo_id: Optional[str],
        escola_id: Optional[str],
        delta_disponivel: int,
        delta_vendida: int = 0,
        materia_id: Optional[str] = None,
    ) -> None:
        key = self._estoque_key(polo_id, escola_id, materia_id)
        estoque = self.estoques.setdefault(
            key, {"polo_id": None if escola_id else polo_id, "escola_id": escola_id, "materia_id": materia_id or None,
                  "quantidade_disponivel": 0, "quantidade_vendida": 0}
        )
        nova_disponivel = estoque["quantidade_disponivel"] + delta_disponivel
        if nova_disponivel < 0:
            raise ValueError("Estoque insuficiente para esta operação")
        estoque["quantidade_disponivel"] = nova_disponivel
        estoque["quantidade_vendida"] = max(0, estoque["quantidade_vendida"] + delta_vendida)

    def creditar_pedido_pago(self, pedido_id: str, polo_id: str, movimentacoes: List[Dict[str, Any]]) -> bool:
        if str(pedido_id) in self.pedidos_creditados:
            return False
        for mov in movimentacoes:
            self.ajustar_estoque(polo_id, None, int(mov["quantidade"]), materia_id=mov.get("materia_id"))
            self.registrar_movimentacao({**mov, "polo_id": polo_id})
        self.pedidos_creditados.add(str(pedido_id))
        return True

    def list_estoque_por_disciplina(
        self, polo_id: Optional[str] = None, escola_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        base = self._estoque_key(polo_id, escola_id)[:2]
        nomes = getattr(self, "disciplinas", {})
        itens = []
        for k, e in self.estoques.items():
            if k[:2] != base:
                continue
            materia = e.get("materia_id")
            itens.append({
                "materia_id": materia,
                "disciplina_nome": (nomes.get(str(materia)) or {}).get("nome") if materia else None,
                "quantidade_disponivel": e["quantidade_disponivel"],
                "quantidade_vendida": e["quantidade_vendida"],
            })
        itens.sort(key=lambda i: (i["materia_id"] is not None, i["disciplina_nome"] or ""))
        return itens

    def get_disciplina_nome(self, disciplina_id: str) -> Optional[str]:
        return (getattr(self, "disciplinas", {}).get(str(disciplina_id)) or {}).get("nome")

    def list_estoques_escolas_do_polo(self, polo_id: str) -> List[Dict[str, Any]]:
        result = []
        for escola in self.escolas.values():
            if str(escola.get("polo_id")) != str(polo_id):
                continue
            estoque = self.get_estoque(escola_id=escola["id"])
            result.append(
                {
                    "escola_id": escola["id"],
                    "nome": escola["nome"],
                    "disponivel": estoque["quantidade_disponivel"],
                    "vendida": estoque["quantidade_vendida"],
                }
            )
        return result

    # NOVO: contagens operacionais agregadas (tela de detalhe Polo/Escola)
    def contagens_operacionais(
        self, polo_id: Optional[str] = None, escola_id: Optional[str] = None
    ) -> Dict[str, int]:
        if not polo_id and not escola_id:
            raise ValueError("polo_id ou escola_id é obrigatório")
        pedidos_licenca = getattr(self, "pedidos_licenca", {})
        pedidos_livros = getattr(self, "pedidos_livros", {})
        if polo_id:
            return {
                "escolas": sum(1 for e in self.escolas.values() if str(e.get("polo_id")) == str(polo_id)),
                "turmas": sum(1 for t in getattr(self, "turmas", {}).values() if str(t.get("polo_id")) == str(polo_id)),
                "professores": sum(
                    1 for p in self.professores.values()
                    if str(p.get("polo_id")) == str(polo_id)
                ),
                "alunos": sum(
                    1 for a in self.alunos.values()
                    if str(a.get("polo_id")) == str(polo_id) and a.get("status", "ativo") == "ativo"
                ),
                "aulas": sum(1 for a in self.aulas.values() if str(a.get("polo_id")) == str(polo_id)),
                "licencas_estoque": int(self.get_estoque(polo_id=polo_id)["quantidade_disponivel"] or 0),
                "licencas_atribuidas": sum(
                    1 for lic in self.licencas_alunos.values()
                    if str(lic.get("polo_id")) == str(polo_id) and lic.get("status") == "ativa"
                ),
                "licencas_movimentacoes": sum(
                    1 for m in self.movimentacoes.values() if str(m.get("polo_id")) == str(polo_id)
                ),
                "pedidos_licencas": sum(1 for p in pedidos_licenca.values() if str(p.get("polo_id")) == str(polo_id)),
                "pedidos_livros": sum(1 for p in pedidos_livros.values() if str(p.get("polo_id")) == str(polo_id)),
            }
        return {
            "alunos": sum(
                1 for a in self.alunos.values()
                if str(a.get("escola_id")) == str(escola_id) and a.get("status", "ativo") == "ativo"
            ),
            "aulas": sum(1 for a in self.aulas.values() if str(a.get("escola_id")) == str(escola_id)),
            "licencas_estoque": int(self.get_estoque(escola_id=escola_id)["quantidade_disponivel"] or 0),
            "licencas_alunos": sum(
                1 for lic in self.licencas_alunos.values() if str(lic.get("escola_id")) == str(escola_id)
            ),
            "licencas_atribuidas": sum(
                1 for lic in self.licencas_alunos.values()
                if str(lic.get("escola_id")) == str(escola_id) and lic.get("status") == "ativa"
            ),
            "licencas_movimentacoes": sum(
                1 for m in self.movimentacoes.values() if str(m.get("escola_id")) == str(escola_id)
            ),
            "pedidos_licencas": sum(
                1 for p in pedidos_licenca.values() if str(p.get("escola_id")) == str(escola_id)
            ),
            "pedidos_livros": sum(1 for p in pedidos_livros.values() if str(p.get("escola_id")) == str(escola_id)),
            "professores": sum(
                1 for p in self.professores.values()
                if str(p.get("escola_id")) == str(escola_id)
            ),
            "turmas": sum(1 for t in getattr(self, "turmas", {}).values() if str(t.get("escola_id")) == str(escola_id)),
        }

    # ---------- Movimentações / compras / boletos ----------

    def registrar_compra(self, data: Dict[str, Any]) -> str:
        new_id = str(uuid.uuid4())
        valor_unitario = data.get("valor_unitario", 0)
        self.compras[new_id] = {
            "id": new_id,
            "polo_id": data["polo_id"],
            "fornecedor": data.get("fornecedor"),
            "quantidade": data["quantidade"],
            "valor_unitario": valor_unitario,
            "valor_total": valor_unitario * data["quantidade"],
            "data_compra": data["data_compra"],
            "criado_em": _now(),
        }
        return new_id

    def registrar_movimentacao(self, data: Dict[str, Any]) -> str:
        new_id = str(uuid.uuid4())
        self.movimentacoes[new_id] = {"id": new_id, "criado_em": _now(), "status": data.get("status", "ativa"), **data}
        return new_id

    def list_movimentacoes(
        self, polo_id: str, limit: int = 50, offset: int = 0
    ) -> Tuple[int, List[Dict[str, Any]]]:
        items = [m for m in self.movimentacoes.values() if str(m.get("polo_id")) == str(polo_id)]
        items.sort(key=lambda x: x["criado_em"], reverse=True)
        return len(items), items[offset : offset + limit]

    def list_movimentacoes_escola(
        self, escola_id: str, limit: int = 50, offset: int = 0
    ) -> Tuple[int, List[Dict[str, Any]]]:
        items = [m for m in self.movimentacoes.values() if str(m.get("escola_id")) == str(escola_id)]
        items.sort(key=lambda item: item["criado_em"], reverse=True)
        return len(items), items[offset : offset + limit]

    def sum_compradas(self, polo_id: str) -> int:
        return sum(c["quantidade"] for c in self.compras.values() if str(c["polo_id"]) == str(polo_id))

    def sum_distribuidas(self, polo_id: str) -> int:
        return sum(
            m["quantidade"]
            for m in self.movimentacoes.values()
            if str(m.get("polo_id")) == str(polo_id) and m.get("tipo") == "distribuicao_polo_escola"
        )

    def list_compras(
        self,
        polo_id: str,
        data_inicio: Optional[date] = None,
        data_fim: Optional[date] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Tuple[int, List[Dict[str, Any]]]:
        items = [c for c in self.compras.values() if str(c["polo_id"]) == str(polo_id)]
        if data_inicio:
            items = [c for c in items if c["data_compra"] >= data_inicio]
        if data_fim:
            items = [c for c in items if c["data_compra"] <= data_fim]
        items.sort(key=lambda x: x["data_compra"], reverse=True)
        return len(items), items[offset : offset + limit]

    def create_boleto(self, data: Dict[str, Any]) -> str:
        new_id = str(uuid.uuid4())
        self.boletos[new_id] = {"id": new_id, "status": data.get("status", "pendente"), "criado_em": _now(), **data}
        return new_id

    def get_boleto(self, boleto_id: str) -> Optional[Dict[str, Any]]:
        b = self.boletos.get(str(boleto_id))
        return b.copy() if b else None

    def list_boletos(
        self,
        polo_id: str,
        data_inicio: Optional[date] = None,
        data_fim: Optional[date] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Tuple[int, List[Dict[str, Any]]]:
        items = [b for b in self.boletos.values() if str(b["polo_id"]) == str(polo_id)]
        if data_inicio:
            items = [b for b in items if b.get("data_vencimento") and b["data_vencimento"] >= data_inicio]
        if data_fim:
            items = [b for b in items if b.get("data_vencimento") and b["data_vencimento"] <= data_fim]
        return len(items), items[offset : offset + limit]

    # ---------- Licenças de alunos ----------

    def vincular_licenca_aluno(self, data: Dict[str, Any]) -> str:
        new_id = str(uuid.uuid4())
        self.licencas_alunos[new_id] = {
            "id": new_id,
            "status": "ativa",
            "ativada_em": _now(),
            **data,
            "numero_licenca": data.get("numero_licenca") or gerar_numero_licenca(),
        }
        return new_id

    def get_turma(self, turma_id: str) -> Optional[Dict[str, Any]]:
        t = getattr(self, "turmas", {}).get(str(turma_id))
        return dict(t) if t else None

    def list_alunos_da_turma(self, turma_id: str) -> List[Dict[str, Any]]:
        saida = []
        for ta in getattr(self, "turma_alunos", []):
            if str(ta["turma_id"]) != str(turma_id):
                continue
            a = self.alunos.get(str(ta["aluno_id"]))
            if a and a.get("status", "ativo") == "ativo":
                saida.append({"aluno_id": a["id"], "escola_id": a.get("escola_id"), "polo_id": a.get("polo_id"),
                              "modalidade": a.get("modalidade"), "numero_matricula": a.get("numero_matricula"),
                              "nome": a.get("nome")})
        return saida

    def get_licenca_por_numero(self, numero: str) -> Optional[Dict[str, Any]]:
        for lic in self.licencas_alunos.values():
            if lic.get("numero_licenca") == numero:
                return lic.copy()
        return None

    def regerar_numero_licenca(self, licenca_id: str) -> str:
        numero = gerar_numero_licenca()
        self.licencas_alunos[str(licenca_id)]["numero_licenca"] = numero
        return numero

    def get_licenca_aluno_ativa(
        self, aluno_id: str, materia_id: Optional[str] = TODAS_DISCIPLINAS
    ) -> Optional[Dict[str, Any]]:
        for lic in self.licencas_alunos.values():
            if str(lic["aluno_id"]) != str(aluno_id) or lic["status"] != "ativa":
                continue
            if materia_id == TODAS_DISCIPLINAS or (lic.get("materia_id") or None) == (materia_id or None):
                return lic.copy()
        return None

    def get_licenca_aluno(self, licenca_id: str) -> Optional[Dict[str, Any]]:
        lic = self.licencas_alunos.get(str(licenca_id))
        return lic.copy() if lic else None

    def list_licencas_aluno_ativas(self, aluno_id: str) -> List[Dict[str, Any]]:
        nomes = getattr(self, "disciplinas", {})
        return [
            {**lic, "disciplina_nome": (nomes.get(str(lic.get("materia_id"))) or {}).get("nome")}
            for lic in self.licencas_alunos.values()
            if str(lic["aluno_id"]) == str(aluno_id) and lic["status"] == "ativa"
        ]

    def devolver_licenca_aluno(self, licenca_id: str) -> None:
        lic = self.licencas_alunos.get(str(licenca_id))
        if lic:
            lic["status"] = "devolvida"
            lic["cancelada_em"] = _now()

    def count_licencas_vendidas_polo(self, polo_id: str) -> int:
        return sum(
            1 for lic in self.licencas_alunos.values()
            if str(lic.get("polo_id")) == str(polo_id) and lic["status"] == "ativa"
        )

    def count_licencas_vendidas_escola(self, escola_id: str) -> int:
        return sum(
            1 for lic in self.licencas_alunos.values()
            if str(lic.get("escola_id")) == str(escola_id) and lic["status"] == "ativa"
        )

    def list_alunos_licenciados_escola(
        self, escola_id: str, limit: int = 50, offset: int = 0
    ) -> Tuple[int, List[Dict[str, Any]]]:
        items = [lic for lic in self.licencas_alunos.values() if str(lic.get("escola_id")) == str(escola_id)]
        result = []
        for lic in items:
            u = self.usuarios.get(str(lic["aluno_id"]), {})
            result.append({**lic, "nome": u.get("nome", ""), "sobrenome": u.get("sobrenome", "")})
        result.sort(key=lambda x: x["ativada_em"], reverse=True)
        return len(result), result[offset : offset + limit]

    def top_alunos_escola(self, escola_id: str, limit: int = 10) -> List[Dict[str, Any]]:
        counts: Dict[str, int] = {}
        for lic in self.licencas_alunos.values():
            if str(lic.get("escola_id")) == str(escola_id):
                counts[lic["aluno_id"]] = counts.get(lic["aluno_id"], 0) + 1
        ranked = sorted(counts.items(), key=lambda kv: kv[1], reverse=True)[:limit]
        result = []
        for aluno_id, qtd in ranked:
            u = self.usuarios.get(str(aluno_id), {})
            result.append({"aluno_id": aluno_id, "nome": u.get("nome", ""), "sobrenome": u.get("sobrenome", ""), "qtd_licencas": qtd})
        return result

    def evolucao_escola(self, escola_id: str, meses: int = 12) -> List[Dict[str, Any]]:
        buckets: Dict[Tuple[int, int], Dict[str, int]] = {}
        for m in self.movimentacoes.values():
            if str(m.get("escola_id")) != str(escola_id):
                continue
            criado = m["criado_em"]
            key = (criado.year, criado.month)
            bucket = buckets.setdefault(key, {"vendidas": 0, "distribuidas": 0})
            if m.get("tipo") == "venda_aluno":
                bucket["vendidas"] += m["quantidade"]
            elif m.get("tipo") == "distribuicao_polo_escola":
                bucket["distribuidas"] += m["quantidade"]
        result = [
            {"ano": ano, "mes": mes, **vals}
            for (ano, mes), vals in sorted(buckets.items())
        ]
        return result

    # ---------- Alunos ----------

    def list_usuarios_aluno_disponiveis(self, polo_id: str, escola_id: Optional[str], somente_polo: bool, q: Optional[str], limit: int, offset: int) -> Tuple[int, List[Dict[str, Any]]]:
        aluno_perfil = self.get_perfil_id_by_nome("aluno")
        usuarios_com_aluno = {str(a["usuario_id"]) for a in self.alunos.values()}
        items = [
            u for u in self.usuarios.values()
            if u.get("perfil_id") == aluno_perfil and u.get("status") == "ativo"
            and str(u["id"]) not in usuarios_com_aluno
            and (str(u.get("polo_id")) == str(polo_id) or (not somente_polo and not u.get("polo_id") and not u.get("escola_id")))
            and (not u.get("escola_id") or (escola_id and str(u["escola_id"]) == str(escola_id)))
        ]
        if q and q.strip():
            termo = q.strip().lower()
            items = [u for u in items if any(termo in s.lower() for s in (
                " ".join(filter(None, (u.get("nome"), u.get("sobrenome")))), u.get("email") or "", u.get("cpf") or ""
            ))]
        items.sort(key=lambda u: (u.get("nome") or "", str(u["id"])))
        return len(items), [{**u, "perfil_nome": "aluno"} for u in items[offset:offset + limit]]

    def aluno_existe_para_usuario(self, usuario_id: str) -> bool:
        return any(str(a["usuario_id"]) == str(usuario_id) for a in self.alunos.values())

    def create_aluno_de_usuario(self, data: Dict[str, Any]) -> str:
        self._seq_matricula = getattr(self, "_seq_matricula", 0) + 1
        aluno_id = str(uuid.uuid4())
        self.alunos[aluno_id] = {
            "id": aluno_id, **data, "numero_matricula": f"{prefixo_codigos()}-{_now().year}-{self._seq_matricula:07d}", "status": "ativo"
        }
        return aluno_id

    def get_aluno_usuario(self, aluno_id: str) -> Optional[Dict[str, Any]]:
        a = self.alunos.get(str(aluno_id))
        u = self.usuarios.get(str(a["usuario_id"])) if a else None
        if not a or not u:
            return None
        return {
            **u,
            "aluno_id": a["id"],
            "numero_matricula": a["numero_matricula"],
            "data_nascimento": a.get("data_nascimento"),
            "modalidade": a["modalidade"],
            "aluno_status": a["status"],
            "polo_id": a.get("polo_id"),
            "escola_id": a.get("escola_id"),
        }

    def list_alunos_polo(
        self,
        polo_id: str,
        q: Optional[str] = None,
        escola_id: Optional[str] = None,
        status_filter: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Tuple[int, List[Dict[str, Any]]]:
        items = [a for a in self.alunos.values() if str(a.get("polo_id")) == str(polo_id)]
        if q:
            ql = q.lower()
            items = [
                a for a in items
                if ql in (
                    self.usuarios[a["usuario_id"]].get("nome", "")
                    + (self.usuarios[a["usuario_id"]].get("email") or "")
                ).lower()
                or matricula_contem(a.get("numero_matricula"), q)
            ]
        if escola_id:
            items = [a for a in items if str(a.get("escola_id")) == str(escola_id)]
        if status_filter:
            items = [a for a in items if a.get("status") == status_filter]
        rows = []
        for a in items:
            u = self.usuarios[a["usuario_id"]]
            rows.append({**u, **a, "usuario_id": u["id"], "id": a["id"]})
        rows.sort(key=lambda x: x.get("nome", ""))
        return len(rows), rows[offset : offset + limit]

    def create_aluno(self, data: Dict[str, Any]) -> str:
        self._seq_matricula = getattr(self, "_seq_matricula", 0) + 1
        matricula = f"{prefixo_codigos()}-{_now().year}-{self._seq_matricula:07d}"
        usuario_id = self.create_usuario(
            {k: v for k, v in data.items() if k not in ("modalidade", "data_nascimento")}
        )
        aluno_id = str(uuid.uuid4())
        self.alunos[aluno_id] = {
            "id": aluno_id,
            "usuario_id": usuario_id,
            "polo_id": data.get("polo_id"),
            "escola_id": data.get("escola_id"),
            "modalidade": data.get("modalidade", "polo"),
            "data_nascimento": data.get("data_nascimento"),
            "numero_matricula": matricula,
            "status": "ativo",
        }
        return aluno_id

    def create_turma_escola(self, data: Dict[str, Any]) -> str:
        if not hasattr(self, "turmas"):
            self.turmas: Dict[str, Dict[str, Any]] = {}
        new_id = str(uuid.uuid4())
        self.turmas[new_id] = {"id": new_id, "criado_em": _now(), **data}
        return new_id

    def list_turmas_escola(self, escola_id: str, limit: int = 50, offset: int = 0) -> Tuple[int, List[Dict[str, Any]]]:
        items = [t for t in getattr(self, "turmas", {}).values() if str(t.get("escola_id")) == str(escola_id)]
        items.sort(key=lambda t: t["nome"])
        return len(items), items[offset : offset + limit]

    def list_aulas_escola(
        self, escola_id: str, limit: int = 50, offset: int = 0
    ) -> Tuple[int, List[Dict[str, Any]]]:
        items = []
        for aula in self.aulas.values():
            if str(aula.get("escola_id")) != str(escola_id):
                continue
            professor = self.professores.get(str(aula.get("professor_id")), {})
            usuario = self.usuarios.get(str(professor.get("usuario_id")), {})
            items.append({**aula, "professor_nome": usuario.get("nome", "")})
        items.sort(
            key=lambda item: (item.get("data_aula") or date.min, str(item.get("id"))),
            reverse=True,
        )
        return len(items), [{**t, "total_alunos": 0} for t in items[offset : offset + limit]]

    def update_aluno(self, usuario_id: str, data: Dict[str, Any]) -> None:
        self.update_usuario(usuario_id, {k: v for k, v in data.items() if k in ("nome", "sobrenome", "email", "escola_id")})
        for a in self.alunos.values():
            if str(a["usuario_id"]) == str(usuario_id):
                a.update({k: v for k, v in data.items() if k in ("modalidade", "status", "escola_id", "data_nascimento")})

    def create_password_reset(self, usuario_id: str, token_hash: str, expira_em: Any) -> None:
        if not hasattr(self, "password_reset"):
            self.password_reset: Dict[str, Dict[str, Any]] = {}
        self.password_reset[token_hash] = {"usuario_id": str(usuario_id), "expira_em": expira_em}

    def registrar_nota(self, data: Dict[str, Any]) -> str:
        new_id = str(uuid.uuid4())
        self.notas[new_id] = {"id": new_id, "criado_em": _now(), **data}
        return new_id

    def contar_presencas_aluno(self, aluno_id: str) -> Tuple[int, int]:
        registros = [p for p in self.presencas.values() if str(p["aluno_id"]) == str(aluno_id)]
        presentes = sum(1 for p in registros if p.get("presente"))
        return presentes, len(registros)

    def create_requisicao(self, data: Dict[str, Any]) -> str:
        new_id = str(uuid.uuid4())
        self.requisicoes[new_id] = {"id": new_id, "status": "pendente", "criado_em": _now(), **data}
        return new_id

    def list_requisicoes(
        self,
        polo_id: str,
        tipo: Optional[str] = None,
        status_filter: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Tuple[int, List[Dict[str, Any]]]:
        items = [r for r in self.requisicoes.values() if str(r.get("polo_origem_id")) == str(polo_id)]
        if tipo:
            items = [r for r in items if r.get("tipo") == tipo]
        if status_filter:
            items = [r for r in items if r.get("status") == status_filter]
        items.sort(key=lambda x: x["criado_em"], reverse=True)
        return len(items), items[offset : offset + limit]

    def list_alunos_desistentes(self, polo_id: str, dias_limite: int = 365) -> List[Dict[str, Any]]:
        cutoff = _now()
        result = []
        for a in self.alunos.values():
            if str(a.get("polo_id")) != str(polo_id) or a.get("status") != "ativo":
                continue
            u = self.usuarios[a["usuario_id"]]
            referencia = a.get("atualizado_em") or u.get("criado_em") or cutoff
            dias = (cutoff - referencia).days
            if dias >= dias_limite:
                result.append({**u, "id": a["id"], "atualizado_em": referencia, "dias_sem_movimentacao": dias})
        return result

    def marcar_aluno_desistente(self, aluno_id: str) -> None:
        a = self.alunos.get(str(aluno_id))
        if a:
            a["status"] = "desistente"
            a["atualizado_em"] = _now()

    # ---------- Professores ----------

    def create_professor(self, data: Dict[str, Any]) -> str:
        new_id = str(uuid.uuid4())
        self.professores[new_id] = {
            "id": new_id,
            "status": "ativo",
            "materias": data.get("materias", []),
            "quantidade_aulas": data.get("quantidade_aulas", 0),
            "horas_totais": data.get("horas_totais", 0),
            "criado_em": _now(),
            **{k: v for k, v in data.items() if k not in ("materias",)},
        }
        return new_id

    def get_professor(self, professor_id: str) -> Optional[Dict[str, Any]]:
        p = self.professores.get(str(professor_id))
        if not p:
            return None
        u = self.usuarios.get(str(p["usuario_id"]), {})
        return {**p, "nome": u.get("nome", ""), "email": u.get("email", "")}

    def update_professor(self, professor_id: str, data: Dict[str, Any]) -> None:
        p = self.professores.get(str(professor_id))
        if p:
            p.update(data)

    def list_professores(
        self,
        polo_id: str,
        data_inicio: Optional[date] = None,
        data_fim: Optional[date] = None,
        limit: int = 50,
        offset: int = 0,
        escola_id: Optional[str] = None,
    ) -> Tuple[int, List[Dict[str, Any]]]:
        items = [p for p in self.professores.values() if str(p.get("polo_id")) == str(polo_id)]
        if escola_id:
            items = [p for p in items if str(p.get("escola_id")) == str(escola_id)]
        if data_inicio:
            items = [p for p in items if p.get("data_inicio") and p["data_inicio"] >= data_inicio]
        if data_fim:
            items = [p for p in items if p.get("data_inicio") and p["data_inicio"] <= data_fim]
        result = []
        for p in items:
            u = self.usuarios.get(str(p["usuario_id"]), {})
            result.append({**p, "nome": u.get("nome", ""), "email": u.get("email", "")})
        return len(result), result[offset : offset + limit]

    def dashboard_professores(
        self, polo_id: str, data_inicio: Optional[date], data_fim: Optional[date]
    ) -> Dict[str, Any]:
        items = [a for a in self.aulas.values() if str(a.get("polo_id")) == str(polo_id)]
        if data_inicio:
            items = [a for a in items if a["data_aula"] >= data_inicio]
        if data_fim:
            items = [a for a in items if a["data_aula"] <= data_fim]
        horas = sum(a.get("total_aulas_previstas") or 0 for a in items)
        return {"quantidade_aulas": len(items), "horas_aulas": float(horas)}

    def list_anexos_professor(
        self, professor_id: str, data_inicio: Optional[date], data_fim: Optional[date]
    ) -> List[Dict[str, Any]]:
        result = []
        for anexo in self.anexos.values():
            aula = self.aulas.get(str(anexo["aula_id"]))
            if not aula or str(aula.get("professor_id")) != str(professor_id):
                continue
            if data_inicio and aula["data_aula"] < data_inicio:
                continue
            if data_fim and aula["data_aula"] > data_fim:
                continue
            result.append({**anexo, "data_aula": aula["data_aula"], "materia_id": aula.get("materia_id")})
        return result

    def list_atas_professor(self, professor_id: str) -> List[Dict[str, Any]]:
        return [a for a in self.atas.values() if str(a["professor_id"]) == str(professor_id)]

    def list_chamada(self, professor_id: str, materia_id: str) -> List[Dict[str, Any]]:
        aulas_prof = {
            aid: a for aid, a in self.aulas.items()
            if str(a.get("professor_id")) == str(professor_id) and str(a.get("materia_id")) == str(materia_id)
        }
        total_previsto = max((a.get("total_aulas_previstas") or 0 for a in aulas_prof.values()), default=0)
        por_aluno: Dict[str, Dict[str, int]] = {}
        for p in self.presencas.values():
            if str(p["aula_id"]) not in aulas_prof:
                continue
            info = por_aluno.setdefault(p["aluno_id"], {"presencas": 0, "total_registros": 0})
            info["total_registros"] += 1
            if p.get("presente"):
                info["presencas"] += 1
        result = []
        for aluno_id, info in por_aluno.items():
            u = self.usuarios.get(str(aluno_id), {})
            result.append({"aluno_id": aluno_id, "nome": u.get("nome", ""), "presencas": info["presencas"], "total_previsto": total_previsto})
        return result

    # ---------- Gestão pedagógica ----------

    def create_feed_post(self, data: Dict[str, Any]) -> str:
        new_id = str(uuid.uuid4())
        self.feed[new_id] = {"id": new_id, "criado_em": _now(), **data}
        return new_id

    def list_feed_posts(
        self, polo_id: Optional[str], limit: int, offset: int
    ) -> Tuple[int, List[Dict[str, Any]]]:
        items = list(self.feed.values())
        if polo_id:
            items = [f for f in items if str(f.get("polo_id")) == str(polo_id)]
        items.sort(key=lambda x: x["criado_em"], reverse=True)
        return len(items), items[offset : offset + limit]

    def create_lembrete(self, data: Dict[str, Any]) -> str:
        new_id = str(uuid.uuid4())
        self.lembretes[new_id] = {"id": new_id, "lido": False, "criado_em": _now(), **data}
        return new_id

    def list_lembretes(
        self, usuario_id: Optional[str], limit: int, offset: int
    ) -> Tuple[int, List[Dict[str, Any]]]:
        items = list(self.lembretes.values())
        if usuario_id:
            items = [l for l in items if str(l.get("usuario_id")) == str(usuario_id)]
        items.sort(key=lambda x: x["criado_em"], reverse=True)
        return len(items), items[offset : offset + limit]

    def create_calendario_ead(self, data: Dict[str, Any]) -> str:
        new_id = str(uuid.uuid4())
        self.calendario_ead[new_id] = {"id": new_id, "criado_em": _now(), **data}
        return new_id

    def list_calendario_ead(self, limit: int, offset: int) -> Tuple[int, List[Dict[str, Any]]]:
        items = sorted(self.calendario_ead.values(), key=lambda x: x["data_liberacao"])
        return len(items), items[offset : offset + limit]

    # ---------- Treinamentos ----------

    def list_treinamentos(self, limit: int, offset: int) -> Tuple[int, List[Dict[str, Any]]]:
        items = list(self.treinamentos.values())
        return len(items), items[offset : offset + limit]

    def inscrever_treinamento(self, treinamento_id: str, professor_id: str) -> str:
        new_id = str(uuid.uuid4())
        self.treinamentos_inscricoes[new_id] = {
            "id": new_id,
            "treinamento_id": treinamento_id,
            "professor_id": professor_id,
            "status": "inscrito",
            "criado_em": _now(),
        }
        return new_id

    def list_treinamentos_professor(self, professor_id: str) -> List[Dict[str, Any]]:
        result = []
        for insc in self.treinamentos_inscricoes.values():
            if str(insc["professor_id"]) != str(professor_id):
                continue
            t = self.treinamentos.get(str(insc["treinamento_id"]), {})
            result.append({**insc, "titulo": t.get("titulo"), "carga_horaria": t.get("carga_horaria")})
        return result

    # ---------- Auditoria ----------

    def record_audit_log(
        self,
        usuario_id: Optional[str],
        acao: str,
        entidade: str,
        entidade_id: Optional[str] = None,
        dados_antes: Optional[Dict[str, Any]] = None,
        dados_depois: Optional[Dict[str, Any]] = None,
        ip: Optional[str] = None,
    ) -> None:
        self.logs_auditoria.append(
            {
                "usuario_id": usuario_id,
                "acao": acao,
                "entidade": entidade,
                "entidade_id": entidade_id,
                "dados_antes": dados_antes,
                "dados_depois": dados_depois,
                "ip": ip,
                "criado_em": _now(),
            }
        )


_repo_instance: Optional[PolosEscolasRepositoryInterface] = None


def get_polos_escolas_repository() -> PolosEscolasRepositoryInterface:
    """Provedor padrão do repositório (PostgreSQL em produção)."""
    global _repo_instance
    if _repo_instance is None:
        _repo_instance = PostgresPolosEscolasRepository()
    return _repo_instance


def set_polos_escolas_repository(repo: PolosEscolasRepositoryInterface) -> None:
    """Permite injeção de um repositório alternativo (ex: InMemory nos testes)."""
    global _repo_instance
    _repo_instance = repo