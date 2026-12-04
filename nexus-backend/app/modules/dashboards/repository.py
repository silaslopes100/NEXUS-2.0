"""Consultas das dashboards por perfil (Polo, Escola, Professor e Aluno).

Usa só as tabelas do fluxo atual: ``aulas_previstas``/``aulas_ministradas`` (cronograma e atas),
``presencas`` (chamada, com a regra RN07), ``turma_alunos``/``alunos`` e ``licencas_estoque``.
As tabelas antigas (``aulas``, ``atas``, ``anexos_aula``) não são lidas aqui.

"Formação" da turma = conclusão: aulas restantes = previstas ainda sem ata; prazo = ``turmas.data_fim``.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from app.core.database import get_db_cursor
from app.modules.admin.dashboard_repository import PRESENCA_CONTA
from app.modules.carga_horaria.schemas import RegrasCalendario
from app.modules.turmas.regras import SQL_SITUACAO

FREQ_MINIMA = RegrasCalendario().frequencia_minima_pct

# Turma aberta (planejada ou em andamento) e turma em andamento (ativa).
TURMA_ABERTA = "t.cancelada_em IS NULL AND t.concluida_em IS NULL"
TURMA_ATIVA = f"{TURMA_ABERTA} AND (t.data_inicio IS NULL OR t.data_inicio <= CURRENT_DATE)"
# Aula prevista cumprida: tem ata do tipo prevista/reposição apontando para ela (mesma regra de _ANDAMENTO_SQL).
CUMPRIDA = """EXISTS (SELECT 1 FROM aulas_ministradas amc
                       WHERE amc.aula_prevista_id = ap.id AND amc.tipo IN ('prevista', 'reposicao'))"""
# Horas de uma aula ministrada: as lançadas, senão as da aula prevista, senão carga da disciplina ÷ nº de aulas.
HORAS_AULA = """COALESCE(am.horas,
                (SELECT aph.horas_previstas FROM aulas_previstas aph WHERE aph.id = am.aula_prevista_id),
                (SELECT dh.carga_horaria::numeric / NULLIF(dh.qtd_aulas_prevista, 0)
                   FROM professor_disciplinas pdh JOIN disciplinas dh ON dh.id = pdh.disciplina_id
                  WHERE pdh.id = am.professor_disciplina_id), 0)"""
NOME_USUARIO = "NULLIF(TRIM(CONCAT_WS(' ', u.nome, u.sobrenome)), '')"

Params = List[Any]


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------


def _norm(row: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    return {k: float(v) if isinstance(v, Decimal) else v for k, v in dict(row or {}).items()}


def _rows(cur) -> List[Dict[str, Any]]:
    return [_norm(r) for r in cur.fetchall()]


def _pct(num: Any, den: Any) -> Optional[float]:
    num, den = float(num or 0), float(den or 0)
    return round(100.0 * num / den, 1) if den else None


def _unid(alias: str, polo_id: Optional[str], escola_id: Optional[str]) -> Tuple[str, Params]:
    """Filtro de unidade para tabelas com polo_id/escola_id (turmas, alunos)."""
    sql, params = "", []
    if polo_id:
        sql += f" AND ({alias}.polo_id = %s OR {alias}.escola_id IN (SELECT id FROM escolas WHERE polo_id = %s))"
        params += [polo_id, polo_id]
    if escola_id:
        sql += f" AND {alias}.escola_id = %s"
        params.append(escola_id)
    return sql, params


def _unid_aluno(polo_id: Optional[str], escola_id: Optional[str]) -> Tuple[str, Params]:
    """Aluno da unidade (alias ``a``): pela lotação do cadastro OU por estar matriculado em turma da unidade."""
    if not polo_id and not escola_id:
        return "", []
    ua, ua_p = _unid("a", polo_id, escola_id)
    ut, ut_p = _unid("tu", polo_id, escola_id)
    return (f""" AND ((TRUE{ua}) OR EXISTS (SELECT 1 FROM turma_alunos tau JOIN turmas tu ON tu.id = tau.turma_id
                                     WHERE tau.aluno_id = a.id{ut}))""", ua_p + ut_p)


def _unid_estoque(polo_id: Optional[str], escola_id: Optional[str]) -> Tuple[str, Params]:
    """Estoque de licenças: no polo conta o do polo + o das escolas; com escola, só o da escola."""
    if escola_id:
        return " AND le.escola_id = %s", [escola_id]
    if polo_id:
        return " AND (le.polo_id = %s OR le.escola_id IN (SELECT id FROM escolas WHERE polo_id = %s))", [
            polo_id, polo_id]
    return "", []


def _escopo_professor(polo_id: Optional[str], escola_id: Optional[str]) -> Tuple[str, Params]:
    """Professor pertence à unidade pelo cadastro principal, por lotação ou por dar aula em turma dela."""
    if escola_id:
        return """ AND (p.escola_id = %s
                    OR EXISTS (SELECT 1 FROM professor_lotacoes pl WHERE pl.professor_id = p.id AND pl.escola_id = %s)
                    OR EXISTS (SELECT 1 FROM professor_disciplinas pdx JOIN turmas tx ON tx.id = pdx.turma_id
                                WHERE pdx.professor_id = p.id AND pdx.ativo AND tx.escola_id = %s))""", [
            escola_id, escola_id, escola_id]
    if polo_id:
        return """ AND (p.polo_id = %s
                    OR p.escola_id IN (SELECT id FROM escolas WHERE polo_id = %s)
                    OR EXISTS (SELECT 1 FROM professor_lotacoes pl WHERE pl.professor_id = p.id AND pl.polo_id = %s)
                    OR EXISTS (SELECT 1 FROM professor_disciplinas pdx JOIN turmas tx ON tx.id = pdx.turma_id
                                WHERE pdx.professor_id = p.id AND pdx.ativo AND tx.polo_id = %s))""", [
            polo_id, polo_id, polo_id, polo_id]
    return "", []


# ---------------------------------------------------------------------------
# Polo / Escola
# ---------------------------------------------------------------------------


def resumo_unidade(polo_id: Optional[str], escola_id: Optional[str], inicio: date, fim: date) -> Dict[str, Any]:
    ua, ua_p = _unid_aluno(polo_id, escola_id)
    ut, ut_p = _unid("t", polo_id, escola_id)
    ue, ue_p = _unid_estoque(polo_id, escola_id)
    up, up_p = _escopo_professor(polo_id, escola_id)
    presenca_periodo = f"""FROM presencas pr JOIN alunos a ON a.id = pr.aluno_id
                           WHERE COALESCE(pr.data_aula, pr.criado_em::date) BETWEEN %s AND %s{ua} AND {PRESENCA_CONTA}"""
    sql = f"""
        SELECT
          (SELECT COUNT(*) FROM alunos a WHERE TRUE{ua}) AS alunos_matriculados,
          (SELECT COUNT(*) FROM alunos a JOIN usuarios u ON u.id = a.usuario_id
            WHERE a.status = 'ativo' AND u.status = 'ativo'{ua}) AS alunos_ativos,
          (SELECT COUNT(DISTINCT ta.aluno_id) FROM turma_alunos ta JOIN turmas t ON t.id = ta.turma_id
            WHERE COALESCE(ta.status, 'ativo') = 'ativo' AND {TURMA_ABERTA}{ut}) AS alunos_em_turma,
          (SELECT COUNT(*) FROM alunos a WHERE a.criado_em >= %s AND a.criado_em < %s::date + 1{ua}) AS novos_alunos,
          (SELECT COUNT(*) FROM alunos_desistentes d JOIN alunos a ON a.id = d.aluno_id
            WHERE d.data_marcacao >= %s AND d.data_marcacao < %s::date + 1{ua}) AS desistencias,
          (SELECT COUNT(*) {presenca_periodo}) AS chamadas,
          (SELECT COUNT(*) FILTER (WHERE pr.presente) {presenca_periodo}) AS presencas,
          (SELECT COUNT(*) FROM (
              SELECT pr.aluno_id {presenca_periodo} GROUP BY pr.aluno_id
              HAVING 100.0 * COUNT(*) FILTER (WHERE pr.presente) / COUNT(*) < %s) r) AS alunos_em_risco,
          (SELECT COUNT(*) FROM turmas t WHERE {TURMA_ATIVA}{ut}) AS turmas_ativas,
          (SELECT COUNT(*) FROM turmas t WHERE {TURMA_ABERTA} AND t.data_inicio > CURRENT_DATE{ut}) AS turmas_planejadas,
          (SELECT COUNT(*) FROM turmas t WHERE {TURMA_ATIVA} AND t.data_fim BETWEEN CURRENT_DATE AND CURRENT_DATE + 60{ut})
            AS formaturas_60d,
          (SELECT COUNT(*) FROM turmas t WHERE {TURMA_ATIVA} AND t.data_fim < CURRENT_DATE{ut}) AS turmas_prazo_vencido,
          (SELECT COUNT(*) FROM turmas t WHERE {TURMA_ATIVA}{ut} AND EXISTS (
              SELECT 1 FROM aulas_previstas ap WHERE ap.turma_id = t.id AND ap.data_prevista < CURRENT_DATE
                 AND NOT {CUMPRIDA})) AS turmas_atrasadas,
          (SELECT COUNT(*) FROM aulas_previstas ap JOIN turmas t ON t.id = ap.turma_id
            WHERE {TURMA_ABERTA} AND NOT {CUMPRIDA}{ut}) AS aulas_restantes_formacao,
          (SELECT COUNT(*) FROM aulas_previstas ap JOIN turmas t ON t.id = ap.turma_id
            WHERE ap.data_prevista BETWEEN %s AND LEAST(%s, CURRENT_DATE){ut}) AS aulas_previstas_periodo,
          (SELECT COUNT(*) FROM aulas_previstas ap JOIN turmas t ON t.id = ap.turma_id
            WHERE ap.data_prevista BETWEEN %s AND LEAST(%s, CURRENT_DATE) AND {CUMPRIDA}{ut}) AS aulas_cumpridas_periodo,
          (SELECT COUNT(*) FROM aulas_ministradas am JOIN professor_disciplinas pd ON pd.id = am.professor_disciplina_id
             JOIN turmas t ON t.id = pd.turma_id WHERE am.data_aula BETWEEN %s AND %s{ut}) AS aulas_ministradas_periodo,
          (SELECT COALESCE(SUM({HORAS_AULA}), 0) FROM aulas_ministradas am
             JOIN professor_disciplinas pd ON pd.id = am.professor_disciplina_id
             JOIN turmas t ON t.id = pd.turma_id WHERE am.data_aula BETWEEN %s AND %s{ut}) AS horas_ministradas_periodo,
          (SELECT COALESCE(SUM(le.quantidade_disponivel), 0) FROM licencas_estoque le WHERE TRUE{ue})
            AS licencas_disponiveis,
          (SELECT COALESCE(SUM(le.quantidade_vendida), 0) FROM licencas_estoque le WHERE TRUE{ue}) AS licencas_vendidas,
          (SELECT COUNT(*) FROM professores p WHERE p.status = 'ativo'{up}) AS professores_ativos,
          (SELECT COUNT(*) FROM escolas e WHERE e.status = 'ativo'
              AND (%s::uuid IS NULL OR e.polo_id = %s::uuid) AND (%s::uuid IS NULL OR e.id = %s::uuid)) AS escolas_ativas
    """
    pp = [inicio, fim, *ua_p]
    params: Params = [
        *ua_p, *ua_p, *ut_p, inicio, fim, *ua_p, inicio, fim, *ua_p,
        *pp, *pp, *pp, FREQ_MINIMA,
        *ut_p, *ut_p, *ut_p, *ut_p, *ut_p, *ut_p,
        inicio, fim, *ut_p, inicio, fim, *ut_p, inicio, fim, *ut_p, inicio, fim, *ut_p,
        *ue_p, *ue_p, *up_p,
        polo_id, polo_id, escola_id, escola_id,
    ]
    with get_db_cursor() as cur:
        cur.execute(sql, tuple(params))
        r = _norm(cur.fetchone())
    ativos = int(r.get("alunos_ativos") or 0)
    desist = int(r.get("desistencias") or 0)
    r["frequencia_pct"] = _pct(r.get("presencas"), r.get("chamadas"))
    r["taxa_evasao_pct"] = _pct(desist, ativos + desist)
    r["cumprimento_aulas_pct"] = _pct(r.get("aulas_cumpridas_periodo"), r.get("aulas_previstas_periodo"))
    total_lic = float(r.get("licencas_disponiveis") or 0) + float(r.get("licencas_vendidas") or 0)
    r["taxa_distribuicao_licencas_pct"] = _pct(r.get("licencas_vendidas"), total_lic)
    r["frequencia_minima_pct"] = FREQ_MINIMA
    return r


def escolas_do_polo(polo_id: str, inicio: date, fim: date) -> List[Dict[str, Any]]:
    sql = f"""
        SELECT e.id, e.nome, e.status, e.cidade,
          (SELECT COUNT(*) FROM alunos a WHERE (a.escola_id = e.id OR EXISTS (SELECT 1 FROM turma_alunos tau JOIN turmas tu ON tu.id = tau.turma_id WHERE tau.aluno_id = a.id AND tu.escola_id = e.id))) AS alunos_matriculados,
          (SELECT COUNT(*) FROM alunos a JOIN usuarios u ON u.id = a.usuario_id
            WHERE (a.escola_id = e.id OR EXISTS (SELECT 1 FROM turma_alunos tau JOIN turmas tu ON tu.id = tau.turma_id WHERE tau.aluno_id = a.id AND tu.escola_id = e.id)) AND a.status = 'ativo' AND u.status = 'ativo') AS alunos_ativos,
          (SELECT COUNT(*) FROM turmas t WHERE t.escola_id = e.id AND {TURMA_ATIVA}) AS turmas_ativas,
          (SELECT COUNT(*) FROM aulas_previstas ap JOIN turmas t ON t.id = ap.turma_id
            WHERE t.escola_id = e.id AND {TURMA_ABERTA} AND NOT {CUMPRIDA}) AS aulas_restantes_formacao,
          (SELECT MIN(t.data_fim) FROM turmas t WHERE t.escola_id = e.id AND {TURMA_ATIVA}
              AND t.data_fim >= CURRENT_DATE) AS proxima_formatura,
          (SELECT COALESCE(SUM(le.quantidade_disponivel), 0) FROM licencas_estoque le WHERE le.escola_id = e.id)
            AS licencas_disponiveis,
          f.chamadas, f.presencas
        FROM escolas e
        LEFT JOIN LATERAL (
            SELECT COUNT(*) AS chamadas, COUNT(*) FILTER (WHERE pr.presente) AS presencas
              FROM presencas pr JOIN alunos a ON a.id = pr.aluno_id
             WHERE (a.escola_id = e.id OR EXISTS (SELECT 1 FROM turma_alunos tau JOIN turmas tu ON tu.id = tau.turma_id WHERE tau.aluno_id = a.id AND tu.escola_id = e.id)) AND COALESCE(pr.data_aula, pr.criado_em::date) BETWEEN %s AND %s AND {PRESENCA_CONTA}) f ON TRUE
        WHERE e.polo_id = %s
        ORDER BY e.status <> 'ativo', e.nome
    """
    with get_db_cursor() as cur:
        cur.execute(sql, (inicio, fim, polo_id))
        rows = _rows(cur)
    for r in rows:
        r["frequencia_pct"] = _pct(r.pop("presencas"), r.pop("chamadas"))
    return rows


def turmas_formacao(polo_id: Optional[str], escola_id: Optional[str], incluir_planejadas: bool = True,
                    professor_id: Optional[str] = None, aluno_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """Turmas abertas com andamento rumo à formação (conclusão)."""
    ut, ut_p = _unid("t", polo_id, escola_id)
    extra, extra_p = "", []
    if professor_id:
        extra += " AND EXISTS (SELECT 1 FROM professor_disciplinas pdp WHERE pdp.turma_id = t.id AND pdp.professor_id = %s)"
        extra_p.append(professor_id)
    if aluno_id:
        extra += " AND EXISTS (SELECT 1 FROM turma_alunos tap WHERE tap.turma_id = t.id AND tap.aluno_id = %s)"
        extra_p.append(aluno_id)
    filtro_sit = TURMA_ABERTA if incluir_planejadas else TURMA_ATIVA
    if aluno_id:
        filtro_sit = "t.cancelada_em IS NULL"
    sql = f"""
        SELECT t.id, t.codigo, t.nome, t.modalidade, t.turno, t.data_inicio, t.data_fim,
               {SQL_SITUACAO} AS situacao,
               c.nome AS curso_nome, e.nome AS escola_nome, po.nome AS polo_nome,
               (SELECT COUNT(*) FROM turma_alunos ta WHERE ta.turma_id = t.id
                  AND COALESCE(ta.status, 'ativo') = 'ativo') AS total_alunos,
               ap.previstas AS aulas_previstas, ap.cumpridas AS aulas_cumpridas, ap.atrasadas AS aulas_atrasadas,
               ap.horas_previstas, ap.horas_cumpridas, ap.proxima_aula,
               f.chamadas, f.presencas,
               (t.data_fim - CURRENT_DATE) AS dias_para_formacao
          FROM turmas t
          LEFT JOIN cursos c ON c.id = t.curso_id
          LEFT JOIN escolas e ON e.id = t.escola_id
          LEFT JOIN polos po ON po.id = t.polo_id
          LEFT JOIN LATERAL (
              SELECT COUNT(*) AS previstas,
                     COUNT(*) FILTER (WHERE {CUMPRIDA}) AS cumpridas,
                     COUNT(*) FILTER (WHERE ap.data_prevista < CURRENT_DATE AND NOT {CUMPRIDA}) AS atrasadas,
                     COALESCE(SUM(ap.horas_previstas), 0) AS horas_previstas,
                     COALESCE(SUM(ap.horas_previstas) FILTER (WHERE {CUMPRIDA}), 0) AS horas_cumpridas,
                     MIN(ap.data_prevista) FILTER (WHERE ap.data_prevista >= CURRENT_DATE AND NOT {CUMPRIDA})
                       AS proxima_aula
                FROM aulas_previstas ap WHERE ap.turma_id = t.id) ap ON TRUE
          LEFT JOIN LATERAL (
              SELECT COUNT(*) AS chamadas, COUNT(*) FILTER (WHERE pr.presente) AS presencas
                FROM presencas pr JOIN professor_disciplinas pd ON pd.id = pr.professor_disciplina_id
               WHERE pd.turma_id = t.id AND {PRESENCA_CONTA}) f ON TRUE
         WHERE {filtro_sit}{ut}{extra}
         ORDER BY t.data_fim NULLS LAST, t.nome
         LIMIT 300
    """
    with get_db_cursor() as cur:
        cur.execute(sql, tuple(ut_p + extra_p))
        rows = _rows(cur)
    hoje = date.today()
    for r in rows:
        prev, cumpr = int(r.get("aulas_previstas") or 0), int(r.get("aulas_cumpridas") or 0)
        r["aulas_restantes"] = max(prev - cumpr, 0)
        r["andamento_pct"] = _pct(r.get("horas_cumpridas"), r.get("horas_previstas"))
        r["frequencia_pct"] = _pct(r.pop("presencas"), r.pop("chamadas"))
        fim_t = r.get("data_fim")
        r["prazo_vencido"] = r["situacao"] == "em_andamento" and bool(fim_t) and fim_t < hoje
    return rows


def alunos_unidade(polo_id: Optional[str], escola_id: Optional[str], inicio: date, fim: date,
                   busca: Optional[str], status: Optional[str], so_risco: bool,
                   limite: int, offset: int) -> Dict[str, Any]:
    ua, ua_p = _unid_aluno(polo_id, escola_id)
    conds, cp = "", []
    if busca:
        conds += f" AND ({NOME_USUARIO} ILIKE %s OR a.numero_matricula ILIKE %s OR u.email ILIKE %s)"
        cp += [f"%{busca}%"] * 3
    if status:
        conds += " AND a.status = %s"
        cp.append(status)
    risco = f" AND f.chamadas > 0 AND 100.0 * f.presencas / f.chamadas < {float(FREQ_MINIMA)}" if so_risco else ""
    base = f"""
        FROM alunos a
        JOIN usuarios u ON u.id = a.usuario_id
        LEFT JOIN escolas e ON e.id = a.escola_id
        LEFT JOIN LATERAL (
            SELECT COUNT(*) AS chamadas, COUNT(*) FILTER (WHERE pr.presente) AS presencas, MAX(pr.data_aula)
                     FILTER (WHERE pr.presente) AS ultima_presenca
              FROM presencas pr WHERE pr.aluno_id = a.id AND COALESCE(pr.data_aula, pr.criado_em::date) BETWEEN %s AND %s AND {PRESENCA_CONTA}) f ON TRUE
        WHERE TRUE{ua}{conds}{risco}
    """
    params = [inicio, fim, *ua_p, *cp]
    sql = f"""
        SELECT a.id, {NOME_USUARIO} AS nome, u.email, a.numero_matricula, a.status, a.modalidade,
               e.nome AS escola_nome, f.chamadas, f.presencas, f.ultima_presenca,
               (SELECT STRING_AGG(COALESCE(t.codigo, t.nome), ', ' ORDER BY t.nome)
                  FROM turma_alunos ta JOIN turmas t ON t.id = ta.turma_id
                 WHERE ta.aluno_id = a.id AND COALESCE(ta.status, 'ativo') = 'ativo' AND {TURMA_ABERTA}) AS turmas
        {base}
        ORDER BY nome NULLS LAST
        LIMIT %s OFFSET %s
    """
    with get_db_cursor() as cur:
        cur.execute(f"SELECT COUNT(*) AS total {base}", tuple(params))
        total = int((cur.fetchone() or {}).get("total") or 0)
        cur.execute(sql, tuple(params + [limite, offset]))
        rows = _rows(cur)
    for r in rows:
        ch, pr = int(r.get("chamadas") or 0), int(r.get("presencas") or 0)
        r["faltas"] = ch - pr
        r["frequencia_pct"] = _pct(pr, ch)
        r["em_risco"] = r["frequencia_pct"] is not None and r["frequencia_pct"] < FREQ_MINIMA
    return {"items": rows, "total": total}


def professores_unidade(polo_id: Optional[str], escola_id: Optional[str], inicio: date, fim: date) -> List[Dict[str, Any]]:
    up, up_p = _escopo_professor(polo_id, escola_id)
    ut, ut_p = _unid("t", polo_id, escola_id)
    sql = f"""
        SELECT p.id, {NOME_USUARIO} AS nome, u.email, u.foto_url, p.status,
               (SELECT COUNT(DISTINCT pd.disciplina_id) FROM professor_disciplinas pd JOIN turmas t ON t.id = pd.turma_id
                 WHERE pd.professor_id = p.id AND pd.ativo AND {TURMA_ABERTA}{ut}) AS disciplinas,
               (SELECT COUNT(DISTINCT pd.turma_id) FROM professor_disciplinas pd JOIN turmas t ON t.id = pd.turma_id
                 WHERE pd.professor_id = p.id AND pd.ativo AND {TURMA_ABERTA}{ut}) AS turmas,
               au.aulas, au.horas, f.chamadas, f.presencas,
               (SELECT COUNT(*) FROM aulas_previstas ap
                  JOIN professor_disciplinas pd ON pd.turma_id = ap.turma_id AND pd.disciplina_id = ap.disciplina_id
                  JOIN turmas t ON t.id = ap.turma_id
                 WHERE pd.professor_id = p.id AND pd.ativo AND {TURMA_ABERTA}{ut}
                   AND ap.data_prevista < CURRENT_DATE AND NOT {CUMPRIDA}) AS atas_pendentes
          FROM professores p
          JOIN usuarios u ON u.id = p.usuario_id
          LEFT JOIN LATERAL (
              SELECT COUNT(*) AS aulas, COALESCE(SUM({HORAS_AULA}), 0) AS horas
                FROM aulas_ministradas am JOIN professor_disciplinas pd ON pd.id = am.professor_disciplina_id
                JOIN turmas t ON t.id = pd.turma_id
               WHERE pd.professor_id = p.id AND am.data_aula BETWEEN %s AND %s{ut}) au ON TRUE
          LEFT JOIN LATERAL (
              SELECT COUNT(*) AS chamadas, COUNT(*) FILTER (WHERE pr.presente) AS presencas
                FROM presencas pr JOIN professor_disciplinas pd ON pd.id = pr.professor_disciplina_id
                JOIN turmas t ON t.id = pd.turma_id
               WHERE pd.professor_id = p.id AND COALESCE(pr.data_aula, pr.criado_em::date) BETWEEN %s AND %s{ut} AND {PRESENCA_CONTA}) f ON TRUE
         WHERE TRUE{up}
         ORDER BY p.status <> 'ativo', nome
    """
    params = [*ut_p, *ut_p, *ut_p, inicio, fim, *ut_p, inicio, fim, *ut_p, *up_p]
    with get_db_cursor() as cur:
        cur.execute(sql, tuple(params))
        rows = _rows(cur)
    for r in rows:
        r["frequencia_media_pct"] = _pct(r.pop("presencas"), r.pop("chamadas"))
    return rows


# ---------------------------------------------------------------------------
# Professor
# ---------------------------------------------------------------------------


def professor_por_usuario(usuario_id: str) -> Optional[str]:
    with get_db_cursor() as cur:
        cur.execute("SELECT id FROM professores WHERE usuario_id = %s", (usuario_id,))
        row = cur.fetchone()
    return str(row["id"]) if row else None


def professor_na_unidade(professor_id: str, polo_id: Optional[str], escola_id: Optional[str]) -> bool:
    up, up_p = _escopo_professor(polo_id, escola_id)
    with get_db_cursor() as cur:
        cur.execute(f"SELECT 1 FROM professores p WHERE p.id = %s{up}", (professor_id, *up_p))
        return cur.fetchone() is not None


def professor_detalhe(professor_id: str, inicio: date, fim: date) -> Optional[Dict[str, Any]]:
    with get_db_cursor() as cur:
        cur.execute(f"""
            SELECT p.id, {NOME_USUARIO} AS nome, u.email, u.telefone, u.celular, u.foto_url, p.status,
                   COALESCE(p.data_inicio, p.data_inicio_aulas::date) AS data_inicio,
                   po.nome AS polo_nome, e.nome AS escola_nome,
                   (SELECT STRING_AGG(DISTINCT pol.nome, ', ') FROM professor_lotacoes pl
                      JOIN polos pol ON pol.id = pl.polo_id WHERE pl.professor_id = p.id) AS lotacoes
              FROM professores p JOIN usuarios u ON u.id = p.usuario_id
              LEFT JOIN polos po ON po.id = p.polo_id LEFT JOIN escolas e ON e.id = p.escola_id
             WHERE p.id = %s""", (professor_id,))
        perfil = cur.fetchone()
        if not perfil:
            return None

        cur.execute(f"""
            SELECT COUNT(*) AS aulas, COALESCE(SUM({HORAS_AULA}), 0) AS horas,
                   COUNT(*) FILTER (WHERE NULLIF(TRIM(am.conteudo_ministrado), '') IS NOT NULL) AS atas_registradas
              FROM aulas_ministradas am JOIN professor_disciplinas pd ON pd.id = am.professor_disciplina_id
             WHERE pd.professor_id = %s AND am.data_aula BETWEEN %s AND %s""", (professor_id, inicio, fim))
        kpis = _norm(cur.fetchone())

        # Atas pendentes: aulas previstas já passadas, sem ata, nas turmas/disciplinas do professor.
        cur.execute(f"""
            SELECT ap.id, ap.data_prevista, ap.numero, ap.horas_previstas, d.nome AS disciplina_nome,
                   COALESCE(t.codigo, t.nome) AS turma_nome, t.id AS turma_id
              FROM aulas_previstas ap
              JOIN professor_disciplinas pd ON pd.turma_id = ap.turma_id AND pd.disciplina_id = ap.disciplina_id
              JOIN turmas t ON t.id = ap.turma_id JOIN disciplinas d ON d.id = ap.disciplina_id
             WHERE pd.professor_id = %s AND pd.ativo AND {TURMA_ABERTA}
               AND ap.data_prevista < CURRENT_DATE AND NOT {CUMPRIDA}
             ORDER BY ap.data_prevista LIMIT 50""", (professor_id,))
        atas_pendentes = _rows(cur)

        cur.execute(f"""
            SELECT ap.id, ap.data_prevista, ap.numero, ap.horas_previstas, d.nome AS disciplina_nome,
                   COALESCE(t.codigo, t.nome) AS turma_nome, t.id AS turma_id, t.horario_inicio, t.local_aulas
              FROM aulas_previstas ap
              JOIN professor_disciplinas pd ON pd.turma_id = ap.turma_id AND pd.disciplina_id = ap.disciplina_id
              JOIN turmas t ON t.id = ap.turma_id JOIN disciplinas d ON d.id = ap.disciplina_id
             WHERE pd.professor_id = %s AND pd.ativo AND {TURMA_ABERTA}
               AND ap.data_prevista BETWEEN CURRENT_DATE AND CURRENT_DATE + 7 AND NOT {CUMPRIDA}
             ORDER BY ap.data_prevista, t.horario_inicio NULLS LAST LIMIT 30""", (professor_id,))
        proximas = _rows(cur)

        # Presença por matéria (no período), uma linha por vínculo turma × disciplina.
        cur.execute(f"""
            SELECT pd.id AS professor_disciplina_id, d.nome AS disciplina_nome, COALESCE(t.codigo, t.nome) AS turma_nome,
                   COUNT(DISTINCT (pr.data_aula, pr.numero_aula)) AS aulas_com_chamada,
                   COUNT(*) AS chamadas, COUNT(*) FILTER (WHERE pr.presente) AS presencas
              FROM presencas pr JOIN professor_disciplinas pd ON pd.id = pr.professor_disciplina_id
              JOIN disciplinas d ON d.id = pd.disciplina_id LEFT JOIN turmas t ON t.id = pd.turma_id
             WHERE pd.professor_id = %s AND COALESCE(pr.data_aula, pr.criado_em::date) BETWEEN %s AND %s AND {PRESENCA_CONTA}
             GROUP BY pd.id, d.nome, t.codigo, t.nome ORDER BY d.nome""", (professor_id, inicio, fim))
        por_materia = _rows(cur)

        # Aulas ministradas (ata + chamada) no período.
        cur.execute(f"""
            SELECT am.id, am.data_aula, am.numero_aula, am.tipo, {HORAS_AULA} AS horas,
                   am.conteudo_ministrado AS ata, am.observacoes,
                   d.nome AS disciplina_nome, COALESCE(t.codigo, t.nome) AS turma_nome,
                   (SELECT COUNT(*) FROM presencas pr WHERE pr.professor_disciplina_id = am.professor_disciplina_id
                       AND pr.data_aula = am.data_aula AND pr.numero_aula = am.numero_aula) AS chamada_total,
                   (SELECT COUNT(*) FROM presencas pr WHERE pr.professor_disciplina_id = am.professor_disciplina_id
                       AND pr.data_aula = am.data_aula AND pr.numero_aula = am.numero_aula AND pr.presente)
                       AS chamada_presentes,
                   (SELECT COUNT(*) FROM professor_materiais m WHERE m.aula_id = am.id) AS materiais
              FROM aulas_ministradas am JOIN professor_disciplinas pd ON pd.id = am.professor_disciplina_id
              JOIN disciplinas d ON d.id = pd.disciplina_id LEFT JOIN turmas t ON t.id = pd.turma_id
             WHERE pd.professor_id = %s AND am.data_aula BETWEEN %s AND %s
             ORDER BY am.data_aula DESC, am.numero_aula DESC LIMIT 300""", (professor_id, inicio, fim))
        aulas = _rows(cur)

        cur.execute("""
            SELECT m.id, m.data_aula, m.descricao, m.arquivo_nome, m.arquivo_url, m.arquivo_mime_type,
                   (m.arquivo_storage_key IS NOT NULL) AS tem_arquivo, m.criado_em,
                   d.nome AS disciplina_nome, COALESCE(t.codigo, t.nome) AS turma_nome
              FROM professor_materiais m JOIN professor_disciplinas pd ON pd.id = m.professor_disciplina_id
              JOIN disciplinas d ON d.id = pd.disciplina_id LEFT JOIN turmas t ON t.id = pd.turma_id
             WHERE pd.professor_id = %s
               AND COALESCE(m.data_aula, m.criado_em::date) BETWEEN %s AND %s
             ORDER BY COALESCE(m.data_aula, m.criado_em::date) DESC LIMIT 300""", (professor_id, inicio, fim))
        materiais = _rows(cur)

        cur.execute(f"""
            SELECT a.id, {NOME_USUARIO} AS nome, COALESCE(t.codigo, t.nome) AS turma_nome,
                   COUNT(*) AS chamadas, COUNT(*) FILTER (WHERE pr.presente) AS presencas
              FROM presencas pr JOIN professor_disciplinas pd ON pd.id = pr.professor_disciplina_id
              JOIN turmas t ON t.id = pd.turma_id
              JOIN alunos a ON a.id = pr.aluno_id JOIN usuarios u ON u.id = a.usuario_id
             WHERE pd.professor_id = %s AND {TURMA_ABERTA} AND a.status = 'ativo' AND {PRESENCA_CONTA}
             GROUP BY a.id, u.nome, u.sobrenome, t.codigo, t.nome
            HAVING 100.0 * COUNT(*) FILTER (WHERE pr.presente) / COUNT(*) < %s
             ORDER BY 100.0 * COUNT(*) FILTER (WHERE pr.presente) / COUNT(*) LIMIT 30""",
                    (professor_id, FREQ_MINIMA))
        em_risco = _rows(cur)

    for r in por_materia:
        r["faltas"] = int(r["chamadas"]) - int(r["presencas"])
        r["frequencia_pct"] = _pct(r["presencas"], r["chamadas"])
    for r in em_risco:
        r["frequencia_pct"] = _pct(r["presencas"], r["chamadas"])
    tot_ch = sum(int(r["chamadas"]) for r in por_materia)
    tot_pr = sum(int(r["presencas"]) for r in por_materia)
    kpis.update({
        "atas_pendentes": len(atas_pendentes),
        "frequencia_media_pct": _pct(tot_pr, tot_ch),
        "presencas": tot_pr,
        "faltas": tot_ch - tot_pr,
        "alunos_em_risco": len(em_risco),
        "materiais": len(materiais),
    })
    return {
        "perfil": _norm(perfil),
        "kpis": kpis,
        "turmas": turmas_formacao(None, None, professor_id=professor_id),
        "presenca_por_materia": por_materia,
        "aulas": aulas,
        "materiais": materiais,
        "atas_pendentes": atas_pendentes,
        "proximas_aulas": proximas,
        "alunos_em_risco": em_risco,
        "frequencia_minima_pct": FREQ_MINIMA,
    }


def chamada_da_aula(professor_id: str, aula_id: str) -> Optional[Dict[str, Any]]:
    with get_db_cursor() as cur:
        cur.execute("""
            SELECT am.id, am.data_aula, am.numero_aula, am.professor_disciplina_id, am.conteudo_ministrado AS ata,
                   d.nome AS disciplina_nome, COALESCE(t.codigo, t.nome) AS turma_nome
              FROM aulas_ministradas am JOIN professor_disciplinas pd ON pd.id = am.professor_disciplina_id
              JOIN disciplinas d ON d.id = pd.disciplina_id LEFT JOIN turmas t ON t.id = pd.turma_id
             WHERE am.id = %s AND pd.professor_id = %s""", (aula_id, professor_id))
        aula = cur.fetchone()
        if not aula:
            return None
        cur.execute(f"""
            SELECT a.id AS aluno_id, {NOME_USUARIO} AS nome, a.numero_matricula, pr.presente
              FROM presencas pr JOIN alunos a ON a.id = pr.aluno_id JOIN usuarios u ON u.id = a.usuario_id
             WHERE pr.professor_disciplina_id = %s AND pr.data_aula = %s AND pr.numero_aula = %s
             ORDER BY nome""", (aula["professor_disciplina_id"], aula["data_aula"], aula["numero_aula"]))
        alunos = _rows(cur)
    out = _norm(aula)
    out.pop("professor_disciplina_id", None)
    out["alunos"] = alunos
    out["presentes"] = sum(1 for a in alunos if a["presente"])
    out["total"] = len(alunos)
    return out


def material_do_professor(professor_id: str, material_id: str) -> Optional[Dict[str, Any]]:
    with get_db_cursor() as cur:
        cur.execute("""
            SELECT m.* FROM professor_materiais m JOIN professor_disciplinas pd ON pd.id = m.professor_disciplina_id
             WHERE m.id = %s AND pd.professor_id = %s""", (material_id, professor_id))
        row = cur.fetchone()
    return dict(row) if row else None


# ---------------------------------------------------------------------------
# Aluno
# ---------------------------------------------------------------------------


def aluno_resumo(usuario_id: str) -> Optional[Dict[str, Any]]:
    with get_db_cursor() as cur:
        cur.execute(f"""
            SELECT a.id, {NOME_USUARIO} AS nome, u.foto_url, a.numero_matricula, a.status, a.modalidade,
                   po.nome AS polo_nome, e.nome AS escola_nome
              FROM alunos a JOIN usuarios u ON u.id = a.usuario_id
              LEFT JOIN polos po ON po.id = a.polo_id LEFT JOIN escolas e ON e.id = a.escola_id
             WHERE a.usuario_id = %s""", (usuario_id,))
        aluno = cur.fetchone()
        if not aluno:
            return None
        aluno_id = str(aluno["id"])

        # Frequência por disciplina (todas as chamadas, RN07) + total de aulas previstas na turma.
        cur.execute(f"""
            SELECT d.id AS disciplina_id, d.nome AS disciplina_nome, t.id AS turma_id,
                   COALESCE(t.codigo, t.nome) AS turma_nome,
                   COUNT(*) AS chamadas, COUNT(*) FILTER (WHERE pr.presente) AS presencas,
                   COALESCE(NULLIF((SELECT COUNT(*) FROM aulas_previstas ap
                              WHERE ap.turma_id = t.id AND ap.disciplina_id = d.id), 0),
                            MAX(d.qtd_aulas_prevista), 0) AS aulas_previstas_total
              FROM presencas pr
              JOIN professor_disciplinas pd ON pd.id = pr.professor_disciplina_id
              JOIN disciplinas d ON d.id = pd.disciplina_id
              LEFT JOIN turmas t ON t.id = pd.turma_id
             WHERE pr.aluno_id = %s AND {PRESENCA_CONTA}
             GROUP BY d.id, d.nome, t.id, t.codigo, t.nome
             ORDER BY MAX(pr.data_aula) DESC NULLS LAST""", (aluno_id,))
        por_disciplina = _rows(cur)

        cur.execute(f"""
            SELECT ap.data_prevista, ap.numero, ap.horas_previstas, d.nome AS disciplina_nome,
                   COALESCE(t.codigo, t.nome) AS turma_nome, t.horario_inicio, t.horario_fim, t.local_aulas
              FROM aulas_previstas ap JOIN turmas t ON t.id = ap.turma_id
              JOIN disciplinas d ON d.id = ap.disciplina_id
              JOIN turma_alunos ta ON ta.turma_id = t.id AND ta.aluno_id = %s AND COALESCE(ta.status, 'ativo') = 'ativo'
             WHERE {TURMA_ABERTA} AND ap.data_prevista BETWEEN CURRENT_DATE AND CURRENT_DATE + 14 AND NOT {CUMPRIDA}
             ORDER BY ap.data_prevista, t.horario_inicio NULLS LAST LIMIT 20""", (aluno_id,))
        proximas = _rows(cur)

        cur.execute("""
            SELECT
              (SELECT ROUND(AVG(h.nota_final)::numeric, 2) FROM historico_unificado h
                WHERE h.aluno_id = %s AND h.nota_final IS NOT NULL) AS media_historico,
              (SELECT ROUND(AVG(n.valor)::numeric, 2) FROM notas n WHERE n.aluno_id = %s AND n.valor IS NOT NULL)
                AS media_notas,
              (SELECT COUNT(*) FROM historico_unificado h WHERE h.aluno_id = %s AND h.status = 'aprovado')
                AS disciplinas_aprovadas,
              (SELECT COUNT(*) FROM historico_unificado h WHERE h.aluno_id = %s AND h.status = 'cursando')
                AS disciplinas_cursando,
              (SELECT COUNT(*) FROM certificados c WHERE c.aluno_id = %s) AS certificados""",
                    (aluno_id,) * 5)
        academico = _norm(cur.fetchone())

        cur.execute("""
            SELECT la.id, la.numero_licenca, la.ativada_em, la.expirada_em, d.nome AS disciplina_nome
              FROM licencas_alunos la LEFT JOIN disciplinas d ON d.id = la.materia_id
             WHERE la.aluno_id = %s AND la.status = 'ativa'
             ORDER BY la.ativada_em DESC NULLS LAST""", (aluno_id,))
        licencas = _rows(cur)

        cur.execute("""
            SELECT c.id, c.emitido_em, c.url_arquivo, cu.nome AS curso_nome
              FROM certificados c LEFT JOIN cursos cu ON cu.id = c.curso_id
             WHERE c.aluno_id = %s ORDER BY c.emitido_em DESC NULLS LAST""", (aluno_id,))
        certificados = _rows(cur)

    perc_max_faltas = (100.0 - FREQ_MINIMA) / 100.0
    for r in por_disciplina:
        ch, pr, tot = int(r["chamadas"]), int(r["presencas"]), int(r["aulas_previstas_total"] or 0)
        r["faltas"] = ch - pr
        r["frequencia_pct"] = _pct(pr, ch)
        r["em_risco"] = r["frequencia_pct"] is not None and r["frequencia_pct"] < FREQ_MINIMA
        base = max(tot, ch)
        r["faltas_restantes"] = max(int(base * perc_max_faltas) - r["faltas"], 0) if base else None
    tot_ch = sum(int(r["chamadas"]) for r in por_disciplina)
    tot_pr = sum(int(r["presencas"]) for r in por_disciplina)
    media = academico.get("media_historico") if academico.get("media_historico") is not None \
        else academico.get("media_notas")
    return {
        "aluno": _norm(aluno),
        "frequencia_pct": _pct(tot_pr, tot_ch),
        "presencas": tot_pr,
        "faltas": tot_ch - tot_pr,
        "frequencia_minima_pct": FREQ_MINIMA,
        "media_geral": media,
        "disciplinas_aprovadas": int(academico.get("disciplinas_aprovadas") or 0),
        "disciplinas_cursando": int(academico.get("disciplinas_cursando") or 0),
        "certificados_total": int(academico.get("certificados") or 0),
        "por_disciplina": por_disciplina,
        "turmas": turmas_formacao(None, None, aluno_id=aluno_id),
        "proximas_aulas": proximas,
        "licencas": licencas,
        "certificados": certificados,
    }


def aluno_por_usuario(usuario_id: str) -> Optional[str]:
    with get_db_cursor() as cur:
        cur.execute("SELECT id FROM alunos WHERE usuario_id = %s", (usuario_id,))
        row = cur.fetchone()
    return str(row["id"]) if row else None


# ---------------------------------------------------------------------------
# Calendário de aulas
# ---------------------------------------------------------------------------


def calendario_aulas(inicio: date, fim: date, polo_id: Optional[str] = None, escola_id: Optional[str] = None,
                     professor_id: Optional[str] = None, aluno_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """Aulas previstas (com status) + aulas extras ministradas + aulas ao vivo + formaturas no intervalo."""
    ut, ut_p = _unid("t", polo_id, escola_id)
    ext_prev, ext_prev_p = "", []
    ext_min, ext_min_p = "", []
    if professor_id:
        ext_prev = """ AND EXISTS (SELECT 1 FROM professor_disciplinas pdq WHERE pdq.professor_id = %s
                          AND pdq.turma_id = ap.turma_id AND pdq.disciplina_id = ap.disciplina_id)"""
        ext_prev_p = [professor_id]
        ext_min, ext_min_p = " AND pd.professor_id = %s", [professor_id]
    if aluno_id:
        cond = """ AND EXISTS (SELECT 1 FROM turma_alunos taq WHERE taq.turma_id = t.id AND taq.aluno_id = %s
                       AND COALESCE(taq.status, 'ativo') = 'ativo')"""
        ext_prev, ext_prev_p = cond, [aluno_id]
        ext_min, ext_min_p = cond, [aluno_id]
    # Aula ao vivo: a de turma segue o escopo; a aberta ("Todos os alunos") aparece para todos.
    ext_av, ext_av_p = "", []
    if professor_id:
        ext_av, ext_av_p = " AND av.professor_id = %s", [professor_id]
    if aluno_id:
        ext_av, ext_av_p = ext_min, [aluno_id]
    form_extra, form_p = "", []
    if professor_id:
        form_extra, form_p = (" AND EXISTS (SELECT 1 FROM professor_disciplinas pdq WHERE pdq.professor_id = %s"
                              " AND pdq.turma_id = t.id)"), [professor_id]
    if aluno_id:
        form_extra, form_p = ext_min, [aluno_id]
    sql = f"""
        SELECT ap.data_prevista AS data,
               CASE WHEN {CUMPRIDA} THEN 'realizada'
                    WHEN ap.data_prevista < CURRENT_DATE THEN 'pendente' ELSE 'prevista' END AS tipo,
               d.nome AS disciplina_nome, COALESCE(t.codigo, t.nome) AS turma_nome, ap.numero, ap.horas_previstas AS horas,
               t.horario_inicio
          FROM aulas_previstas ap JOIN turmas t ON t.id = ap.turma_id JOIN disciplinas d ON d.id = ap.disciplina_id
         WHERE ap.data_prevista BETWEEN %s AND %s AND t.cancelada_em IS NULL{ut}{ext_prev}
        UNION ALL
        SELECT am.data_aula, 'registrada', d.nome, COALESCE(t.codigo, t.nome), am.numero_aula, am.horas, t.horario_inicio
          FROM aulas_ministradas am JOIN professor_disciplinas pd ON pd.id = am.professor_disciplina_id
          JOIN disciplinas d ON d.id = pd.disciplina_id JOIN turmas t ON t.id = pd.turma_id
         WHERE am.data_aula BETWEEN %s AND %s AND am.aula_prevista_id IS NULL{ut}{ext_min}
        UNION ALL
        SELECT COALESCE(av.iniciada_em, av.criado_em)::date, 'ao_vivo', d.nome,
               COALESCE(t.codigo, t.nome, 'Todos os alunos'), NULL, NULL, t.horario_inicio
          FROM aulas_ao_vivo av JOIN disciplinas d ON d.id = av.disciplina_id
          LEFT JOIN turmas t ON t.id = av.turma_id
         WHERE COALESCE(av.iniciada_em, av.criado_em)::date BETWEEN %s AND %s
           AND (av.status <> 'preparando' OR av.criado_em::date = CURRENT_DATE)
           AND (av.publico = 'todos' OR (t.cancelada_em IS NULL{ut}{ext_av}))
        UNION ALL
        SELECT t.data_fim, 'formatura', NULL, COALESCE(t.codigo, t.nome), NULL, NULL, NULL
          FROM turmas t
         WHERE t.data_fim BETWEEN %s AND %s AND t.cancelada_em IS NULL{ut}{form_extra}
        ORDER BY 1, 7 NULLS LAST, 4
        LIMIT 2000
    """
    params = [inicio, fim, *ut_p, *ext_prev_p, inicio, fim, *ut_p, *ext_min_p, inicio, fim, *ut_p, *ext_av_p,
              inicio, fim, *ut_p, *form_p]
    with get_db_cursor() as cur:
        cur.execute(sql, tuple(params))
        rows = _rows(cur)
    dias: Dict[str, List[Dict[str, Any]]] = {}
    for r in rows:
        chave = r.pop("data").isoformat()
        r.pop("horario_inicio", None)
        dias.setdefault(chave, []).append(r)
    return [{"data": d, "itens": itens} for d, itens in dias.items()]


# ---------------------------------------------------------------------------
# Série mensal (Polo/Escola)
# ---------------------------------------------------------------------------


def serie_mensal(polo_id: Optional[str], escola_id: Optional[str], meses: int = 12) -> List[Dict[str, Any]]:
    """Novos alunos, desistências, aulas ministradas e frequência % por mês (últimos ``meses``)."""
    ua, ua_p = _unid_aluno(polo_id, escola_id)
    ut, ut_p = _unid("t", polo_id, escola_id)
    sql = f"""
        WITH meses AS (
            SELECT generate_series(date_trunc('month', CURRENT_DATE) - make_interval(months => %s),
                                   date_trunc('month', CURRENT_DATE), interval '1 month')::date AS mes)
        SELECT to_char(m.mes, 'YYYY-MM') AS mes,
          (SELECT COUNT(*) FROM alunos a
            WHERE a.criado_em >= m.mes AND a.criado_em < m.mes + interval '1 month'{ua}) AS novos_alunos,
          (SELECT COUNT(*) FROM alunos_desistentes d JOIN alunos a ON a.id = d.aluno_id
            WHERE d.data_marcacao >= m.mes AND d.data_marcacao < m.mes + interval '1 month'{ua}) AS desistencias,
          (SELECT COUNT(*) FROM aulas_ministradas am JOIN professor_disciplinas pd ON pd.id = am.professor_disciplina_id
             JOIN turmas t ON t.id = pd.turma_id
            WHERE am.data_aula >= m.mes AND am.data_aula < m.mes + interval '1 month'{ut}) AS aulas,
          f.chamadas, f.presencas
          FROM meses m
          LEFT JOIN LATERAL (
              SELECT COUNT(*) AS chamadas, COUNT(*) FILTER (WHERE pr.presente) AS presencas
                FROM presencas pr JOIN alunos a ON a.id = pr.aluno_id
               WHERE COALESCE(pr.data_aula, pr.criado_em::date) >= m.mes
                 AND COALESCE(pr.data_aula, pr.criado_em::date) < m.mes + interval '1 month'{ua}
                 AND {PRESENCA_CONTA}) f ON TRUE
         ORDER BY m.mes
    """
    with get_db_cursor() as cur:
        cur.execute(sql, (meses - 1, *ua_p, *ua_p, *ut_p, *ua_p))
        rows = _rows(cur)
    for r in rows:
        r["frequencia_pct"] = _pct(r.pop("presencas"), r.pop("chamadas")) or 0
    return rows
