"""Repositório do módulo `carga_horaria` (PostgreSQL + implementação em memória para testes)."""
from __future__ import annotations

import json
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional, Protocol, Sequence

from psycopg2.extras import Json

from app.core.database import get_db_cursor
from app.modules.carga_horaria.cronograma import AulaPlanejada, status_aula_prevista
from app.modules.carga_horaria.schemas import TIPOS_QUE_ABATEM

_CAMPOS_CALENDARIO = (
    "nome", "descricao", "data_inicio", "data_fim", "dias_semana", "meses_recesso",
<<<<<<< HEAD
    "feriados", "datas_excluidas", "datas_extras", "regras", "ativo",
=======
    "feriados", "datas_excluidas", "datas_extras", "periodos_disciplinas", "regras", "ativo",
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
)


def _limpar(row: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if row is None:
        return None
    out: Dict[str, Any] = {}
    for k, v in dict(row).items():
        if isinstance(v, uuid.UUID):
            v = str(v)
        elif isinstance(v, Decimal):
            v = float(v)
        out[k] = v
    return out


class CargaHorariaRepositoryInterface(Protocol):
    # Calendários
    def listar_calendarios(self) -> List[Dict[str, Any]]: ...
    def obter_calendario(self, calendario_id: str) -> Optional[Dict[str, Any]]: ...
    def criar_calendario(self, dados: Dict[str, Any]) -> str: ...
    def atualizar_calendario(self, calendario_id: str, dados: Dict[str, Any]) -> None: ...
    def contar_cursos_do_calendario(self, calendario_id: str) -> int: ...
<<<<<<< HEAD
=======
    def disciplinas_do_calendario(self, calendario_id: str) -> List[Dict[str, Any]]: ...
    def calendarios_dos_modulos(self, curso_id: str) -> Dict[int, str]: ...
    def salvar_calendarios_modulos(self, curso_id: str, mapa: Dict[int, Optional[str]]) -> None: ...
    def semestres_do_curso(self, curso_id: str) -> Optional[int]: ...
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
    def excluir_calendario(self, calendario_id: str) -> None: ...

    # Turma
    def contexto_turma(self, turma_id: str) -> Optional[Dict[str, Any]]:
        """{id, nome, curso_id, polo_id, escola_id, data_inicio, data_fim, concluida_em, calendario}"""
        ...
    def disciplinas_do_curso(self, curso_id: str) -> List[Dict[str, Any]]: ...
    def listar_aulas_previstas(self, turma_id: str) -> List[Dict[str, Any]]: ...
    def obter_aula_prevista(self, aula_prevista_id: str) -> Optional[Dict[str, Any]]: ...
<<<<<<< HEAD
    def substituir_pendentes(self, turma_id: str, novas: Sequence[AulaPlanejada]) -> None: ...
=======
    def substituir_pendentes(self, turma_id: str, novas: Sequence[AulaPlanejada],
                             disciplina_ids: Optional[Sequence[str]] = None) -> None: ...
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
    def listar_atas_turma(self, turma_id: str) -> List[Dict[str, Any]]: ...
    def listar_presencas_turma(self, turma_id: str) -> List[Dict[str, Any]]: ...
    def alunos_turma(self, turma_id: str) -> List[Dict[str, Any]]: ...
    def notas_turma(self, aluno_ids: Sequence[str], disciplina_ids: Sequence[str]) -> List[Dict[str, Any]]: ...
    def concluir_turma(self, turma_id: str, usuario_id: str) -> datetime: ...

    # Auditoria
    def auditar(self, usuario_id: Optional[str], acao: str, entidade: str, entidade_id: Optional[str],
                antes: Optional[Dict[str, Any]] = None, depois: Optional[Dict[str, Any]] = None,
                ip: Optional[str] = None) -> None: ...


_SELECT_CALENDARIO = """
    SELECT c.id::text AS id, c.nome, c.descricao, c.data_inicio, c.data_fim, c.dias_semana,
<<<<<<< HEAD
           c.meses_recesso, c.feriados, c.datas_excluidas, c.datas_extras, c.regras, c.ativo,
           c.criado_em, c.atualizado_em,
           (SELECT COUNT(*) FROM cursos cu WHERE cu.calendario_id = c.id) AS total_cursos
=======
           c.meses_recesso, c.feriados, c.datas_excluidas, c.datas_extras, c.periodos_disciplinas, c.regras, c.ativo,
           c.criado_em, c.atualizado_em,
           (SELECT COUNT(DISTINCT x.curso_id) FROM (SELECT id AS curso_id FROM cursos WHERE calendario_id = c.id
                   UNION SELECT curso_id FROM curso_modulos WHERE calendario_id = c.id) x) AS total_cursos
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
      FROM calendarios_academicos c
"""

# Ata que cumpre cada aula prevista (prevista ou reposição): define o status.
_SELECT_AULA_PREVISTA = """
    SELECT ap.id::text AS id, ap.turma_id::text AS turma_id, ap.disciplina_id::text AS disciplina_id,
           d.nome AS disciplina_nome, ap.numero, ap.data_prevista, ap.horas_previstas,
           ata.id::text AS ata_id, ata.tipo AS ata_tipo, ata.data_aula AS ata_data
      FROM aulas_previstas ap
      JOIN disciplinas d ON d.id = ap.disciplina_id
      LEFT JOIN aulas_ministradas ata
        ON ata.aula_prevista_id = ap.id AND ata.tipo IN ('prevista', 'reposicao')
"""


def _com_status(row: Dict[str, Any]) -> Dict[str, Any]:
    row = _limpar(row) or {}
    row["status"] = status_aula_prevista(row.get("ata_tipo"))
    return row


class PostgresCargaHorariaRepository:
    # ---------- Calendários ----------

    def listar_calendarios(self) -> List[Dict[str, Any]]:
        with get_db_cursor() as cur:
            cur.execute(_SELECT_CALENDARIO + " ORDER BY c.ativo DESC, c.nome, c.id")
            return [_limpar(r) for r in cur.fetchall()]

    def obter_calendario(self, calendario_id: str) -> Optional[Dict[str, Any]]:
        with get_db_cursor() as cur:
            cur.execute(_SELECT_CALENDARIO + " WHERE c.id = %s", (str(calendario_id),))
            return _limpar(cur.fetchone())

    @staticmethod
    def _valores(dados: Dict[str, Any]) -> List[Any]:
        return [
<<<<<<< HEAD
            Json(dados[c]) if c in ("feriados", "regras") else dados[c]
=======
            Json(dados[c]) if c in ("feriados", "regras", "periodos_disciplinas") else dados[c]
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
            for c in _CAMPOS_CALENDARIO
        ]

    def criar_calendario(self, dados: Dict[str, Any]) -> str:
        novo_id = str(uuid.uuid4())
        colunas = ", ".join(_CAMPOS_CALENDARIO)
        marcadores = ", ".join(["%s"] * len(_CAMPOS_CALENDARIO))
        with get_db_cursor() as cur:
            cur.execute(
                f"INSERT INTO calendarios_academicos (id, {colunas}) VALUES (%s, {marcadores})",
                tuple([novo_id] + self._valores(dados)),
            )
        return novo_id

    def atualizar_calendario(self, calendario_id: str, dados: Dict[str, Any]) -> None:
        sets = ", ".join(f"{c} = %s" for c in _CAMPOS_CALENDARIO)
        with get_db_cursor() as cur:
            cur.execute(
                f"UPDATE calendarios_academicos SET {sets}, atualizado_em = now() WHERE id = %s",
                tuple(self._valores(dados) + [str(calendario_id)]),
            )

    def contar_cursos_do_calendario(self, calendario_id: str) -> int:
        with get_db_cursor() as cur:
<<<<<<< HEAD
            cur.execute("SELECT COUNT(*) AS n FROM cursos WHERE calendario_id = %s", (str(calendario_id),))
            return int(cur.fetchone()["n"])

=======
            cur.execute(
                "SELECT COUNT(DISTINCT x.curso_id) AS n FROM (SELECT id AS curso_id FROM cursos WHERE calendario_id = %s "
                "UNION SELECT curso_id FROM curso_modulos WHERE calendario_id = %s) x",
                (str(calendario_id), str(calendario_id)),
            )
            return int(cur.fetchone()["n"])

    def disciplinas_do_calendario(self, calendario_id: str) -> List[Dict[str, Any]]:
        with get_db_cursor() as cur:
            cur.execute(
                """
                SELECT d.id::text AS id, d.nome, cu.nome AS curso_nome, COALESCE(d.carga_horaria, 0) AS carga_horaria,
                       GREATEST(COALESCE(d.semestre, 1), 1) AS modulo
                  FROM disciplinas d JOIN cursos cu ON cu.id = d.curso_id
                 WHERE public.calendario_do_modulo(cu.id, GREATEST(COALESCE(d.semestre, 1), 1)) = %s
                   AND COALESCE(d.ativo, true) AND NOT COALESCE(d.eh_extra_grade, false)
                 ORDER BY cu.nome, modulo, d.ordem, d.nome, d.id
                """,
                (str(calendario_id),),
            )
            return [_limpar(r) for r in cur.fetchall()]

    def calendarios_dos_modulos(self, curso_id: str) -> Dict[int, str]:
        with get_db_cursor() as cur:
            cur.execute("SELECT modulo, calendario_id::text AS calendario_id FROM curso_modulos WHERE curso_id = %s",
                        (str(curso_id),))
            return {int(r["modulo"]): r["calendario_id"] for r in cur.fetchall()}

    def salvar_calendarios_modulos(self, curso_id: str, mapa: Dict[int, Optional[str]]) -> None:
        with get_db_cursor() as cur:
            cur.execute("DELETE FROM curso_modulos WHERE curso_id = %s", (str(curso_id),))
            for modulo, calendario_id in mapa.items():
                if calendario_id:
                    cur.execute("INSERT INTO curso_modulos (curso_id, modulo, calendario_id) VALUES (%s, %s, %s)",
                                (str(curso_id), modulo, str(calendario_id)))

    def semestres_do_curso(self, curso_id: str) -> Optional[int]:
        with get_db_cursor() as cur:
            cur.execute("SELECT semestres FROM cursos WHERE id = %s", (str(curso_id),))
            row = cur.fetchone()
            return int(row["semestres"]) if row and row["semestres"] else None

>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
    def excluir_calendario(self, calendario_id: str) -> None:
        with get_db_cursor() as cur:
            cur.execute("DELETE FROM calendarios_academicos WHERE id = %s", (str(calendario_id),))

    # ---------- Turma ----------

    def contexto_turma(self, turma_id: str) -> Optional[Dict[str, Any]]:
        with get_db_cursor() as cur:
            cur.execute(
                """
                SELECT t.id::text AS id, t.nome, t.curso_id::text AS curso_id, t.polo_id::text AS polo_id,
                       t.escola_id::text AS escola_id, t.data_inicio, t.data_fim, t.concluida_em,
<<<<<<< HEAD
                       t.cancelada_em, t.modalidade, cu.calendario_id::text AS calendario_id
=======
                       t.cancelada_em, t.modalidade, t.modulo_atual,
                       public.calendario_do_modulo(t.curso_id, t.modulo_atual)::text AS calendario_id
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
                  FROM turmas t
                  LEFT JOIN cursos cu ON cu.id = t.curso_id
                 WHERE t.id = %s
                """,
                (str(turma_id),),
            )
            turma = _limpar(cur.fetchone())
        if not turma:
            return None
        turma["calendario"] = self.obter_calendario(turma["calendario_id"]) if turma.get("calendario_id") else None
        return turma

    def disciplinas_do_curso(self, curso_id: str) -> List[Dict[str, Any]]:
        with get_db_cursor() as cur:
            cur.execute(
                """
                SELECT id::text AS id, nome, COALESCE(carga_horaria, 0) AS carga_horaria,
                       COALESCE(qtd_aulas_prevista, 0) AS qtd_aulas_prevista, semestre, ordem, ead_prazo_dias
                  FROM disciplinas
                 WHERE curso_id = %s AND COALESCE(ativo, true) AND NOT COALESCE(eh_extra_grade, false)
                 ORDER BY semestre NULLS LAST, ordem, nome, id
                """,
                (str(curso_id),),
            )
            return [_limpar(r) for r in cur.fetchall()]

    def listar_aulas_previstas(self, turma_id: str) -> List[Dict[str, Any]]:
        with get_db_cursor() as cur:
            cur.execute(
                _SELECT_AULA_PREVISTA + " WHERE ap.turma_id = %s ORDER BY d.nome, ap.disciplina_id, ap.numero",
                (str(turma_id),),
            )
            return [_com_status(r) for r in cur.fetchall()]

    def obter_aula_prevista(self, aula_prevista_id: str) -> Optional[Dict[str, Any]]:
        with get_db_cursor() as cur:
            cur.execute(_SELECT_AULA_PREVISTA + " WHERE ap.id = %s", (str(aula_prevista_id),))
            row = cur.fetchone()
            return _com_status(row) if row else None

<<<<<<< HEAD
    def substituir_pendentes(self, turma_id: str, novas: Sequence[AulaPlanejada]) -> None:
        """Remove as aulas pendentes (sem ata que as cumpra) e grava as novas, numa transação."""
=======
    def substituir_pendentes(self, turma_id: str, novas: Sequence[AulaPlanejada],
                             disciplina_ids: Optional[Sequence[str]] = None) -> None:
        """Remove as aulas pendentes (sem ata que as cumpra) e grava as novas, numa transação.
        Com `disciplina_ids`, só as pendentes dessas disciplinas saem (as de outros módulos ficam)."""
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
        with get_db_cursor() as cur:
            cur.execute(
                """
                DELETE FROM aulas_previstas ap
                 WHERE ap.turma_id = %s
<<<<<<< HEAD
=======
                   AND (%s::uuid[] IS NULL OR ap.disciplina_id = ANY(%s::uuid[]))
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
                   AND NOT EXISTS (
                       SELECT 1 FROM aulas_ministradas ata
                        WHERE ata.aula_prevista_id = ap.id AND ata.tipo IN ('prevista', 'reposicao'))
                """,
<<<<<<< HEAD
                (str(turma_id),),
=======
                (str(turma_id), list(disciplina_ids) if disciplina_ids is not None else None,
                 list(disciplina_ids) if disciplina_ids is not None else None),
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
            )
            for a in novas:
                cur.execute(
                    """
                    INSERT INTO aulas_previstas (id, turma_id, disciplina_id, numero, data_prevista, horas_previstas)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (str(uuid.uuid4()), str(turma_id), a.disciplina_id, a.numero, a.data, a.horas),
                )

    def listar_atas_turma(self, turma_id: str) -> List[Dict[str, Any]]:
        with get_db_cursor() as cur:
            cur.execute(
                """
                SELECT ata.id::text AS id, v.disciplina_id::text AS disciplina_id, ata.tipo, ata.horas,
                       ata.aula_prevista_id::text AS aula_prevista_id,
                       ata.professor_disciplina_id::text AS professor_disciplina_id,
                       ata.data_aula, ata.numero_aula
                  FROM aulas_ministradas ata
                  JOIN professor_disciplinas v ON v.id = ata.professor_disciplina_id
                 WHERE v.turma_id = %s
                """,
                (str(turma_id),),
            )
            return [_limpar(r) for r in cur.fetchall()]

    def listar_presencas_turma(self, turma_id: str) -> List[Dict[str, Any]]:
        with get_db_cursor() as cur:
            cur.execute(
                """
                SELECT p.aluno_id::text AS aluno_id, p.professor_disciplina_id::text AS professor_disciplina_id,
                       p.data_aula, p.numero_aula, p.presente
                  FROM presencas p
                  JOIN professor_disciplinas v ON v.id = p.professor_disciplina_id
                 WHERE v.turma_id = %s
                """,
                (str(turma_id),),
            )
            return [_limpar(r) for r in cur.fetchall()]

    def alunos_turma(self, turma_id: str) -> List[Dict[str, Any]]:
        with get_db_cursor() as cur:
            cur.execute(
                """
                SELECT a.id::text AS aluno_id, a.numero_matricula, ta.data_matricula,
                       a.usuario_id::text AS usuario_id,
                       COALESCE(NULLIF(TRIM(CONCAT_WS(' ', u.nome, u.sobrenome)), ''), a.numero_matricula) AS nome
                  FROM turma_alunos ta
                  JOIN alunos a ON a.id = ta.aluno_id
                  LEFT JOIN usuarios u ON u.id = a.usuario_id
                 WHERE ta.turma_id = %s AND COALESCE(ta.status, 'ativo') = 'ativo'
                 ORDER BY nome
                """,
                (str(turma_id),),
            )
            return [_limpar(r) for r in cur.fetchall()]

    def notas_turma(self, aluno_ids: Sequence[str], disciplina_ids: Sequence[str]) -> List[Dict[str, Any]]:
        """Notas lançadas dos alunos nas disciplinas do curso: {aluno_id, disciplina_id, valor, lancado_em}."""
        if not aluno_ids or not disciplina_ids:
            return []
        with get_db_cursor() as cur:
            cur.execute(
                """
                SELECT n.aluno_id::text AS aluno_id, n.disciplina_id::text AS disciplina_id, n.valor,
                       COALESCE(n.lancado_em, n.criado_em) AS lancado_em
                  FROM notas n
                 WHERE n.aluno_id = ANY(%s::uuid[]) AND n.disciplina_id = ANY(%s::uuid[]) AND n.valor IS NOT NULL
                """,
                (list(aluno_ids), list(disciplina_ids)),
            )
            return [_limpar(r) for r in cur.fetchall()]

    def concluir_turma(self, turma_id: str, usuario_id: str) -> datetime:
        with get_db_cursor() as cur:
            cur.execute(
                "UPDATE turmas SET concluida_em = now(), concluida_por = %s, atualizado_em = now() "
                "WHERE id = %s RETURNING concluida_em",
                (str(usuario_id), str(turma_id)),
            )
            return cur.fetchone()["concluida_em"]

    # ---------- Auditoria ----------

    def auditar(self, usuario_id, acao, entidade, entidade_id, antes=None, depois=None, ip=None) -> None:
        with get_db_cursor() as cur:
            cur.execute(
                """
                INSERT INTO logs_auditoria (
                    usuario_id, acao, entidade, entidade_id, dados_antes, dados_depois, ip, criado_em, atualizado_em
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, now(), now())
                """,
                (
                    str(usuario_id) if usuario_id else None, acao, entidade,
                    str(entidade_id) if entidade_id else None,
                    json.dumps(antes, default=str) if antes is not None else None,
                    json.dumps(depois, default=str) if depois is not None else None,
                    ip,
                ),
            )

    # ---------- Vigência e turmas EAD ----------

<<<<<<< HEAD
    def vigencia_do_curso(self, curso_id: str) -> Optional[Dict[str, Any]]:
=======
    def vigencia_do_curso(self, curso_id: str, modulo: int = 1) -> Optional[Dict[str, Any]]:
        """Vigência do calendário do módulo (ou do curso, se o módulo não tem o seu)."""
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
        with get_db_cursor() as cur:
            cur.execute(
                """
                SELECT ca.id::text AS calendario_id, ca.nome, ca.data_inicio, ca.data_fim, c.nome AS curso_nome
<<<<<<< HEAD
                  FROM cursos c JOIN calendarios_academicos ca ON ca.id = c.calendario_id
                 WHERE c.id = %s
                """,
                (str(curso_id),),
=======
                  FROM cursos c JOIN calendarios_academicos ca ON ca.id = public.calendario_do_modulo(c.id, %s)
                 WHERE c.id = %s
                """,
                (modulo, str(curso_id)),
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
            )
            return _limpar(cur.fetchone())

    def sincronizar_datas_turmas(
        self, calendario_id: Optional[str] = None, curso_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Início/fim das turmas abertas = vigência do calendário do curso. Devolve as alteradas."""
        filtro, valor = ("ca.id = %s", calendario_id) if calendario_id else ("c.id = %s", curso_id)
        with get_db_cursor() as cur:
            cur.execute(
                f"""
                WITH alvo AS (
                    SELECT t.id, t.data_inicio AS inicio_antes, t.data_fim AS fim_antes,
                           ca.data_inicio, ca.data_fim
                      FROM turmas t
                      JOIN cursos c ON c.id = t.curso_id
<<<<<<< HEAD
                      JOIN calendarios_academicos ca ON ca.id = c.calendario_id
=======
                      JOIN calendarios_academicos ca ON ca.id = public.calendario_do_modulo(t.curso_id, t.modulo_atual)
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
                     WHERE {filtro} AND t.concluida_em IS NULL AND t.cancelada_em IS NULL
                       AND (t.data_inicio IS DISTINCT FROM ca.data_inicio OR t.data_fim IS DISTINCT FROM ca.data_fim)
                     FOR UPDATE OF t
                )
                UPDATE turmas t
                   SET data_inicio = alvo.data_inicio, data_fim = alvo.data_fim, atualizado_em = now()
                  FROM alvo
                 WHERE t.id = alvo.id
                RETURNING t.id::text AS id, t.nome, alvo.inicio_antes, alvo.fim_antes,
                          t.data_inicio, t.data_fim
                """,
                (str(valor),),
            )
            return [_limpar(r) for r in cur.fetchall()]

    def contar_turmas_abertas_do_calendario(self, calendario_id: str) -> int:
        with get_db_cursor() as cur:
            cur.execute(
                """
<<<<<<< HEAD
                SELECT COUNT(*) AS total FROM turmas t JOIN cursos c ON c.id = t.curso_id
                 WHERE c.calendario_id = %s AND t.concluida_em IS NULL AND t.cancelada_em IS NULL
=======
                SELECT COUNT(*) AS total FROM turmas t
                 WHERE public.calendario_do_modulo(t.curso_id, t.modulo_atual) = %s
                   AND t.concluida_em IS NULL AND t.cancelada_em IS NULL
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
                """,
                (str(calendario_id),),
            )
            return int(cur.fetchone()["total"] or 0)

    def turmas_ead_do_aluno(self, aluno_id: str) -> List[Dict[str, Any]]:
        """Turmas EAD abertas em que o aluno está ativo (para os prazos do AVA)."""
        with get_db_cursor() as cur:
            cur.execute(
                """
                SELECT t.id::text AS turma_id, t.curso_id::text AS curso_id, t.data_inicio, ta.data_matricula
                  FROM turma_alunos ta
                  JOIN turmas t ON t.id = ta.turma_id
                 WHERE ta.aluno_id = %s AND COALESCE(ta.status, 'ativo') = 'ativo'
                   AND t.modalidade = 'ead' AND t.cancelada_em IS NULL AND t.concluida_em IS NULL
                 ORDER BY t.data_inicio NULLS LAST
                """,
                (str(aluno_id),),
            )
            return [_limpar(r) for r in cur.fetchall()]

    def conclusoes_ava(self, aluno_ids: Sequence[str], disciplina_ids: Sequence[str]) -> Dict[tuple, date]:
        """{(aluno_id, disciplina_id): data} das disciplinas concluídas no AVA (obrigatórias, ou todas)."""
        if not aluno_ids or not disciplina_ids:
            return {}
        with get_db_cursor() as cur:
            cur.execute("SELECT to_regclass('ava_progresso') IS NOT NULL AND to_regclass('ava_aulas') IS NOT NULL AS ok")
            if not cur.fetchone()["ok"]:
                return {}
            cur.execute(
                """
                WITH aulas AS (
                    SELECT cap.disciplina_id, a.id, COALESCE(a.obrigatoria, false) AS obrigatoria
                      FROM ava_aulas a JOIN ava_capitulos cap ON cap.id = a.capitulo_id
                     WHERE cap.disciplina_id = ANY(%s::uuid[]) AND cap.publicado AND a.publicado
                ), totais AS (
                    SELECT disciplina_id, COUNT(*) AS total, COUNT(*) FILTER (WHERE obrigatoria) AS obrigatorias
                      FROM aulas GROUP BY disciplina_id
                ), feitas AS (
                    SELECT al.id AS aluno_id, au.disciplina_id, MAX(p.concluido_em) AS ultima,
                           COUNT(*) AS feitas, COUNT(*) FILTER (WHERE au.obrigatoria) AS obrigatorias_feitas
                      FROM alunos al
                      JOIN ava_progresso p ON p.usuario_id = al.usuario_id AND p.status = 'concluida'
                      JOIN aulas au ON au.id = p.aula_id
                     WHERE al.id = ANY(%s::uuid[])
                     GROUP BY al.id, au.disciplina_id
                )
                SELECT f.aluno_id::text AS aluno_id, f.disciplina_id::text AS disciplina_id, f.ultima
                  FROM feitas f JOIN totais t ON t.disciplina_id = f.disciplina_id
                 WHERE (t.obrigatorias > 0 AND f.obrigatorias_feitas >= t.obrigatorias)
                    OR (t.obrigatorias = 0 AND f.feitas >= t.total)
                """,
                (list(disciplina_ids), list(aluno_ids)),
            )
            return {
                (r["aluno_id"], r["disciplina_id"]): (r["ultima"].date() if r["ultima"] else date.today())
                for r in cur.fetchall()
            }


class InMemoryCargaHorariaRepository:
    """Usado nos testes. As atas e presenças são lidas do repositório de aulas em memória
    (`aulas_repo`), para que o fluxo Diário → andamento seja testado de ponta a ponta."""

    def __init__(self, aulas_repo: Any = None) -> None:
        self.calendarios: Dict[str, Dict[str, Any]] = {}
        self.cursos: Dict[str, Dict[str, Any]] = {}  # id -> {calendario_id}
<<<<<<< HEAD
=======
        self.modulos: Dict[str, Dict[int, str]] = {}  # curso_id -> {modulo: calendario_id}
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
        self.turmas: Dict[str, Dict[str, Any]] = {}
        self.disciplinas: Dict[str, Dict[str, Any]] = {}  # id -> {nome, carga_horaria, qtd_aulas_prevista, curso_id}
        self.aulas_previstas: Dict[str, Dict[str, Any]] = {}
        self.alunos: Dict[str, List[Dict[str, Any]]] = {}  # turma_id -> alunos
        self.auditoria: List[Dict[str, Any]] = []
        self.aulas_repo = aulas_repo

    # ---------- Calendários ----------

    def _calendario(self, cal: Dict[str, Any]) -> Dict[str, Any]:
<<<<<<< HEAD
        total = sum(1 for c in self.cursos.values() if c.get("calendario_id") == cal["id"])
=======
        total = len(self._cursos_do_calendario(cal["id"]))
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
        return {**cal, "total_cursos": total}

    def listar_calendarios(self) -> List[Dict[str, Any]]:
        return [self._calendario(c) for c in sorted(self.calendarios.values(), key=lambda c: c["nome"])]

    def obter_calendario(self, calendario_id: str) -> Optional[Dict[str, Any]]:
        cal = self.calendarios.get(str(calendario_id))
        return self._calendario(cal) if cal else None

    def criar_calendario(self, dados: Dict[str, Any]) -> str:
        novo_id = str(uuid.uuid4())
        self.calendarios[novo_id] = {"id": novo_id, **dados, "criado_em": datetime.now(timezone.utc)}
        return novo_id

    def atualizar_calendario(self, calendario_id: str, dados: Dict[str, Any]) -> None:
        self.calendarios[str(calendario_id)].update(dados)

<<<<<<< HEAD
    def contar_cursos_do_calendario(self, calendario_id: str) -> int:
        return sum(1 for c in self.cursos.values() if c.get("calendario_id") == str(calendario_id))
=======
    def _cursos_do_calendario(self, calendario_id: str) -> set:
        return {k for k, c in self.cursos.items() if c.get("calendario_id") == str(calendario_id)} | {
            k for k, mapa in self.modulos.items() if str(calendario_id) in mapa.values()}

    def contar_cursos_do_calendario(self, calendario_id: str) -> int:
        return len(self._cursos_do_calendario(calendario_id))

    def calendarios_dos_modulos(self, curso_id: str) -> Dict[int, str]:
        return dict(self.modulos.get(str(curso_id), {}))

    def salvar_calendarios_modulos(self, curso_id: str, mapa: Dict[int, Optional[str]]) -> None:
        self.modulos[str(curso_id)] = {m: str(c) for m, c in mapa.items() if c}

    def semestres_do_curso(self, curso_id: str) -> Optional[int]:
        return (self.cursos.get(str(curso_id)) or {}).get("semestres")

    def disciplinas_do_calendario(self, calendario_id: str) -> List[Dict[str, Any]]:
        return [{"id": k, "nome": v.get("nome"), "curso_nome": (self.cursos.get(str(v.get("curso_id"))) or {}).get("nome"),
                 "carga_horaria": v.get("carga_horaria") or 0, "modulo": max(int(v.get("semestre") or 1), 1)}
                for k, v in self.disciplinas.items()
                if self._calendario_do_modulo(v.get("curso_id"), max(int(v.get("semestre") or 1), 1)) == str(calendario_id)]
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8

    def excluir_calendario(self, calendario_id: str) -> None:
        self.calendarios.pop(str(calendario_id), None)

    # ---------- Turma ----------

    def contexto_turma(self, turma_id: str) -> Optional[Dict[str, Any]]:
        turma = self.turmas.get(str(turma_id))
        if not turma:
            return None
<<<<<<< HEAD
        cal_id = (self.cursos.get(str(turma.get("curso_id"))) or {}).get("calendario_id")
=======
        cal_id = self._calendario_do_modulo(turma.get("curso_id"), int(turma.get("modulo_atual") or 1))
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
        return {**turma, "calendario_id": cal_id, "calendario": self.obter_calendario(cal_id) if cal_id else None}

    def disciplinas_do_curso(self, curso_id: str) -> List[Dict[str, Any]]:
        return [{"id": k, **v} for k, v in self.disciplinas.items() if v.get("curso_id") == str(curso_id)]

    def _atas(self) -> List[Dict[str, Any]]:
        return list(self.aulas_repo.aulas.values()) if self.aulas_repo else []

    def _montar_prevista(self, ap: Dict[str, Any]) -> Dict[str, Any]:
        ata = next((a for a in self._atas() if a.get("aula_prevista_id") == ap["id"]
                    and a.get("tipo") in TIPOS_QUE_ABATEM), None)
        return {
            **ap,
            "disciplina_nome": (self.disciplinas.get(ap["disciplina_id"]) or {}).get("nome"),
            "ata_id": ata["id"] if ata else None,
            "ata_tipo": ata.get("tipo") if ata else None,
            "ata_data": ata.get("data_aula") if ata else None,
            "status": status_aula_prevista(ata.get("tipo") if ata else None),
        }

    def listar_aulas_previstas(self, turma_id: str) -> List[Dict[str, Any]]:
        itens = [self._montar_prevista(a) for a in self.aulas_previstas.values() if a["turma_id"] == str(turma_id)]
        return sorted(itens, key=lambda a: (a["disciplina_id"], a["numero"]))

    def obter_aula_prevista(self, aula_prevista_id: str) -> Optional[Dict[str, Any]]:
        ap = self.aulas_previstas.get(str(aula_prevista_id))
        return self._montar_prevista(ap) if ap else None

<<<<<<< HEAD
    def substituir_pendentes(self, turma_id: str, novas: Sequence[AulaPlanejada]) -> None:
        for ap_id in [k for k, a in self.aulas_previstas.items() if a["turma_id"] == str(turma_id)]:
=======
    def substituir_pendentes(self, turma_id: str, novas: Sequence[AulaPlanejada],
                             disciplina_ids: Optional[Sequence[str]] = None) -> None:
        for ap_id in [k for k, a in self.aulas_previstas.items() if a["turma_id"] == str(turma_id)
                      and (disciplina_ids is None or a["disciplina_id"] in {str(x) for x in disciplina_ids})]:
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
            if self._montar_prevista(self.aulas_previstas[ap_id])["status"] == "pendente":
                del self.aulas_previstas[ap_id]
        for a in novas:
            novo_id = str(uuid.uuid4())
            self.aulas_previstas[novo_id] = {
                "id": novo_id, "turma_id": str(turma_id), "disciplina_id": a.disciplina_id,
                "numero": a.numero, "data_prevista": a.data, "horas_previstas": a.horas,
            }

    def listar_atas_turma(self, turma_id: str) -> List[Dict[str, Any]]:
        if not self.aulas_repo:
            return []
        saida = []
        for ata in self._atas():
            vinculo = self.aulas_repo.vinculos.get(ata["professor_disciplina_id"]) or {}
            if vinculo.get("turma_id") == str(turma_id):
                saida.append({**ata, "disciplina_id": vinculo.get("disciplina_id")})
        return saida

    def listar_presencas_turma(self, turma_id: str) -> List[Dict[str, Any]]:
        if not self.aulas_repo:
            return []
        vinculos = {k for k, v in self.aulas_repo.vinculos.items() if v.get("turma_id") == str(turma_id)}
        return [p for p in self.aulas_repo.presencas if p["professor_disciplina_id"] in vinculos]

    def notas_turma(self, aluno_ids: Sequence[str], disciplina_ids: Sequence[str]) -> List[Dict[str, Any]]:
        return [n for n in getattr(self, "notas", []) if n["aluno_id"] in aluno_ids and n["disciplina_id"] in disciplina_ids]

    def alunos_turma(self, turma_id: str) -> List[Dict[str, Any]]:
        if self.aulas_repo and str(turma_id) in self.aulas_repo.alunos_turma:
            return list(self.aulas_repo.alunos_turma[str(turma_id)])
        return list(self.alunos.get(str(turma_id), []))

    def concluir_turma(self, turma_id: str, usuario_id: str) -> datetime:
        agora = datetime.now(timezone.utc)
        self.turmas[str(turma_id)].update({"concluida_em": agora, "concluida_por": usuario_id})
        return agora

    def auditar(self, usuario_id, acao, entidade, entidade_id, antes=None, depois=None, ip=None) -> None:
        self.auditoria.append({"usuario_id": usuario_id, "acao": acao, "entidade": entidade,
                               "entidade_id": entidade_id, "antes": antes, "depois": depois})

    # ---------- Vigência e turmas EAD ----------

    def _calendario_do_curso(self, curso_id: str) -> Optional[str]:
        cal_id = (self.cursos.get(str(curso_id)) or {}).get("calendario_id")
        if not cal_id:
            from app.modules.cursos_disciplinas import _cursos_db

            cal_id = (_cursos_db.get(str(curso_id)) or {}).get("calendario_id")
        return str(cal_id) if cal_id else None

<<<<<<< HEAD
    def vigencia_do_curso(self, curso_id: str) -> Optional[Dict[str, Any]]:
        cal_id = self._calendario_do_curso(curso_id)
=======
    def _calendario_do_modulo(self, curso_id: Any, modulo: int) -> Optional[str]:
        return self.modulos.get(str(curso_id), {}).get(modulo) or self._calendario_do_curso(str(curso_id))

    def vigencia_do_curso(self, curso_id: str, modulo: int = 1) -> Optional[Dict[str, Any]]:
        cal_id = self._calendario_do_modulo(curso_id, modulo)
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
        cal = self.calendarios.get(cal_id) if cal_id else None
        if not cal:
            return None
        return {"calendario_id": cal_id, "nome": cal.get("nome"),
                "data_inicio": cal.get("data_inicio"), "data_fim": cal.get("data_fim")}

    def sincronizar_datas_turmas(
        self, calendario_id: Optional[str] = None, curso_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        from app.modules import turmas as turmas_module

        alteradas = []
        for loja in (self.turmas, turmas_module._turmas_db):
            for t in loja.values():
                cid = t.get("curso_id")
                if not cid or t.get("concluida_em") or t.get("cancelada_em"):
                    continue
                if curso_id and str(cid) != str(curso_id):
                    continue
<<<<<<< HEAD
                vig = self.vigencia_do_curso(str(cid))
=======
                vig = self.vigencia_do_curso(str(cid), int(t.get("modulo_atual") or 1))
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
                if not vig or (calendario_id and vig["calendario_id"] != str(calendario_id)):
                    continue
                if (t.get("data_inicio"), t.get("data_fim")) != (vig["data_inicio"], vig["data_fim"]):
                    alteradas.append({"id": t["id"], "nome": t.get("nome"), "inicio_antes": t.get("data_inicio"),
                                      "fim_antes": t.get("data_fim"), "data_inicio": vig["data_inicio"],
                                      "data_fim": vig["data_fim"]})
                    t.update(data_inicio=vig["data_inicio"], data_fim=vig["data_fim"])
        return alteradas

    def contar_turmas_abertas_do_calendario(self, calendario_id: str) -> int:
        from app.modules import turmas as turmas_module

        ids = {t["id"]: t for loja in (self.turmas, turmas_module._turmas_db) for t in loja.values()}
        return sum(1 for t in ids.values() if t.get("curso_id") and not t.get("concluida_em")
<<<<<<< HEAD
                   and not t.get("cancelada_em") and self._calendario_do_curso(t["curso_id"]) == str(calendario_id))
=======
                   and not t.get("cancelada_em")
                   and self._calendario_do_modulo(t["curso_id"], int(t.get("modulo_atual") or 1)) == str(calendario_id))
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8

    def turmas_ead_do_aluno(self, aluno_id: str) -> List[Dict[str, Any]]:
        saida = []
        for turma_id, alunos in self.alunos.items():
            t = self.turmas.get(turma_id) or {}
            if t.get("modalidade") != "ead" or t.get("cancelada_em") or t.get("concluida_em"):
                continue
            for a in alunos:
                if str(a.get("aluno_id")) == str(aluno_id):
                    saida.append({"turma_id": turma_id, "curso_id": t.get("curso_id"),
                                  "data_inicio": t.get("data_inicio"), "data_matricula": a.get("data_matricula")})
        return saida

    def conclusoes_ava(self, aluno_ids: Sequence[str], disciplina_ids: Sequence[str]) -> Dict[tuple, date]:
        return dict(getattr(self, "conclusoes", {}))


_repo_padrao: Optional[CargaHorariaRepositoryInterface] = None


def get_carga_horaria_repository() -> CargaHorariaRepositoryInterface:
    global _repo_padrao
    if _repo_padrao is None:
        _repo_padrao = PostgresCargaHorariaRepository()
    return _repo_padrao


def set_carga_horaria_repository(repo: Optional[CargaHorariaRepositoryInterface]) -> None:
    global _repo_padrao
    _repo_padrao = repo
