"""Consultas das dashboards de Finanças e Logística.

Filtros de período/unidade reaproveitam ``where_periodo`` do módulo financeiro (mesma regra das telas de
Vendas, Pagamentos e Pedidos). Vendas usam a data do pedido (``criado_em``); caixa usa a data do pagamento
(``pago_em``); logística usa as datas de envio/entrega.
"""
from __future__ import annotations

import calendar
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple

from app.core.database import get_db_cursor
from app.modules.financeiro.repository import Escopo, where_periodo
from app.modules.financeiro.schemas import FiltrosPeriodo

PAGO = "p.pago_em IS NOT NULL AND p.status <> 'cancelado'"
FILA_ENVIO = "p.status IN ('pago_aguardando_envio', 'troca_solicitada')"
COM_ENVIO = "p.tipo IN ('livro', 'kit', 'troca', 'ead_livro')"


def _norm(row: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    return {k: float(v) if isinstance(v, Decimal) else v for k, v in dict(row or {}).items()}


def _rows(cur) -> List[Dict[str, Any]]:
    return [_norm(r) for r in cur.fetchall()]


def _e(conds: List[str]) -> str:
    """Condições extras (já começam com AND)."""
    return "".join(f" AND {c}" for c in conds)


def resolver_periodo(f: FiltrosPeriodo) -> Tuple[FiltrosPeriodo, FiltrosPeriodo]:
    """Converte mês/semestre/ano em datas (padrão: últimos 30 dias) e devolve (atual, anterior de mesma duração)."""
    hoje = date.today()
    if f.data_inicio or f.data_fim:
        fim = f.data_fim or hoje
        ini = f.data_inicio or (fim - timedelta(days=29))
    elif f.ano or f.mes or f.semestre:
        ano = f.ano or hoje.year
        mi, mf = (f.mes, f.mes) if f.mes else ((7, 12) if f.semestre == 2 else (1, 6)) if f.semestre else (1, 12)
        ini, fim = date(ano, mi, 1), date(ano, mf, calendar.monthrange(ano, mf)[1])
    else:
        fim, ini = hoje, hoje - timedelta(days=29)
    dias = (fim - ini).days + 1
    base = {"mes": None, "semestre": None, "ano": None, "status": None, "tipo": None, "pedido_id": None,
            "gateway": None, "meio": None}
    atual = f.model_copy(update={**base, "data_inicio": ini, "data_fim": fim})
    anterior = f.model_copy(update={**base, "data_inicio": ini - timedelta(days=dias), "data_fim": ini - timedelta(days=1)})
    return atual, anterior


def _w(f: FiltrosPeriodo, escopo: Escopo, alias: str, coluna: Optional[str]) -> Tuple[str, List[Any]]:
    """WHERE de unidade (+ período na `coluna`, se informada)."""
    if coluna is None:
        f = f.model_copy(update={"data_inicio": None, "data_fim": None})
        coluna = f"{alias}.criado_em"
    conds, params = where_periodo(f, escopo, alias=alias, coluna_data=coluna)
    return ("WHERE " + " AND ".join(conds)) if conds else "WHERE TRUE", params


# ---------------------------------------------------------------------------
# Finanças
# ---------------------------------------------------------------------------


def caixa(f: FiltrosPeriodo, escopo: Escopo) -> Dict[str, Any]:
    """Recebimentos pela data do pagamento."""
    w, p = _w(f, escopo, "pg", "pg.pago_em")
    pago = "pg.status = 'pago' AND pg.pago_em IS NOT NULL"
    with get_db_cursor() as cur:
        cur.execute(f"""
            SELECT COUNT(*) AS pagamentos, COALESCE(SUM(pg.valor), 0) AS recebido,
                   COALESCE(SUM(pg.valor - pg.valor_liquido) FILTER (WHERE pg.valor_liquido IS NOT NULL), 0) AS taxas_gateway,
                   AVG(EXTRACT(EPOCH FROM (pg.pago_em - pg.criado_em)) / 86400) AS dias_medio_pagamento
              FROM pagamentos pg {w} AND {pago}""", tuple(p))
        tot = _norm(cur.fetchone())
        cur.execute(f"""
            SELECT COALESCE(pg.billing_type, 'OUTRO') AS chave, COUNT(*) AS qtd, COALESCE(SUM(pg.valor), 0) AS valor
              FROM pagamentos pg {w} AND {pago} GROUP BY 1 ORDER BY valor DESC""", tuple(p))
        por_meio = _rows(cur)
        cur.execute(f"""
            SELECT COALESCE(pg.gateway, 'outro') AS chave, COUNT(*) AS qtd, COALESCE(SUM(pg.valor), 0) AS valor
              FROM pagamentos pg {w} AND {pago} GROUP BY 1 ORDER BY valor DESC""", tuple(p))
        por_gateway = _rows(cur)
    dias = tot.get("dias_medio_pagamento")
    tot["dias_medio_pagamento"] = round(float(dias), 1) if dias is not None else None
    return {**tot, "por_meio": por_meio, "por_gateway": por_gateway}


def contas_a_receber(f: FiltrosPeriodo, escopo: Escopo) -> Dict[str, Any]:
    """Cobranças em aberto hoje, por faixa de vencimento (independe do período)."""
    w, p = _w(f, escopo, "pg", None)
    aberto = "pg.status IN ('pendente', 'vencido') AND p.status = 'aguardando_pagamento'"
    venc = "(CURRENT_DATE - pg.vencimento_em)"
    with get_db_cursor() as cur:
        cur.execute(f"""
            SELECT
              COALESCE(SUM(pg.valor) FILTER (WHERE pg.vencimento_em < CURRENT_DATE AND {venc} <= 30), 0) AS vencido_1_30,
              COALESCE(SUM(pg.valor) FILTER (WHERE {venc} BETWEEN 31 AND 60), 0) AS vencido_31_60,
              COALESCE(SUM(pg.valor) FILTER (WHERE {venc} > 60), 0) AS vencido_60_mais,
              COALESCE(SUM(pg.valor) FILTER (WHERE pg.vencimento_em BETWEEN CURRENT_DATE AND CURRENT_DATE + 7), 0) AS a_vencer_7,
              COALESCE(SUM(pg.valor) FILTER (WHERE pg.vencimento_em BETWEEN CURRENT_DATE + 8 AND CURRENT_DATE + 30), 0)
                AS a_vencer_8_30,
              COALESCE(SUM(pg.valor) FILTER (WHERE pg.vencimento_em > CURRENT_DATE + 30 OR pg.vencimento_em IS NULL), 0)
                AS a_vencer_30_mais,
              COUNT(*) FILTER (WHERE pg.vencimento_em < CURRENT_DATE) AS cobrancas_vencidas,
              COUNT(*) AS cobrancas_abertas,
              COALESCE(SUM(pg.valor), 0) AS total_aberto
              FROM pagamentos pg JOIN pedidos p ON p.id = pg.pedido_id {w} AND {aberto}""", tuple(p))
        faixas = _norm(cur.fetchone())
        cur.execute(f"""
            SELECT pg.polo_id, COALESCE(po.nome, CASE WHEN pg.aluno_id IS NOT NULL THEN 'Alunos EAD' ELSE 'Sem polo' END)
                     AS polo_nome,
                   COUNT(*) AS cobrancas, COALESCE(SUM(pg.valor), 0) AS valor, MIN(pg.vencimento_em) AS vencimento_mais_antigo
              FROM pagamentos pg JOIN pedidos p ON p.id = pg.pedido_id LEFT JOIN polos po ON po.id = pg.polo_id
              {w} AND {aberto} AND pg.vencimento_em < CURRENT_DATE
             GROUP BY pg.polo_id, 2 ORDER BY valor DESC LIMIT 10""", tuple(p))
        devedores = _rows(cur)
    return {**faixas, "devedores": devedores}


def ocorrencias(f: FiltrosPeriodo, escopo: Escopo) -> Dict[str, Any]:
    wp, pp = _w(f, escopo, "p", "p.cancelado_em")
    wg, pg_ = _w(f, escopo, "pg", "pg.cancelado_em")
    wc, pc = _w(f, escopo, "pg", "pg.criado_em")
    with get_db_cursor() as cur:
        cur.execute(f"""
            SELECT
              (SELECT COUNT(*) FROM pedidos p {wp} AND p.status = 'cancelado') AS pedidos_cancelados,
              (SELECT COALESCE(SUM(p.valor_total), 0) FROM pedidos p {wp} AND p.status = 'cancelado') AS valor_cancelado,
              (SELECT COUNT(*) FROM pagamentos pg {wg} AND pg.status = 'cancelado') AS cobrancas_canceladas,
              (SELECT COUNT(*) FROM pagamentos pg {wc} AND EXISTS (
                  SELECT 1 FROM pagamentos ant WHERE ant.pedido_id = pg.pedido_id AND ant.id <> pg.id
                     AND ant.status = 'cancelado' AND ant.criado_em < pg.criado_em)) AS segundas_vias,
              (SELECT COUNT(*) FROM pagamentos pg {wc} AND pg.status = 'estornado') AS estornos,
              (SELECT COALESCE(SUM(pg.valor), 0) FROM pagamentos pg {wc} AND pg.status = 'estornado') AS valor_estornado,
              (SELECT COUNT(*) FROM pagamentos pg {wc} AND pg.status = 'falhou') AS cobrancas_falhas,
              (SELECT COUNT(*) FROM webhook_eventos we
                WHERE we.status = 'erro' AND we.recebido_em >= %s AND we.recebido_em < %s::date + 1) AS webhooks_erro
        """, tuple(pp + pp + pg_ + pc + pc + pc + pc + [f.data_inicio, f.data_fim]))
        return _norm(cur.fetchone())


def receita_por_uf_e_disciplina(f: FiltrosPeriodo, escopo: Escopo) -> Dict[str, Any]:
    w, p = _w(f, escopo, "p", "p.criado_em")
    with get_db_cursor() as cur:
        cur.execute(f"""
            SELECT COALESCE(NULLIF(UPPER(TRIM(p.entrega_uf)), ''), COALESCE(NULLIF(UPPER(TRIM(po.uf)), ''), '—')) AS uf,
                   COUNT(*) AS pedidos, COALESCE(SUM(p.valor_total), 0) AS receita
              FROM pedidos p LEFT JOIN polos po ON po.id = p.polo_id
              {w} AND {PAGO} GROUP BY 1 ORDER BY receita DESC LIMIT 12""", tuple(p))
        por_uf = _rows(cur)
        cur.execute(f"""
            SELECT pi.disciplina_id, COALESCE(d.nome, MAX(pi.descricao)) AS nome,
                   COALESCE(SUM(pi.quantidade), 0) AS quantidade, COALESCE(SUM(pi.valor_total), 0) AS receita
              FROM pedidos p JOIN pedidos_itens pi ON pi.pedido_id = p.id LEFT JOIN disciplinas d ON d.id = pi.disciplina_id
              {w} AND {PAGO} GROUP BY pi.disciplina_id, d.nome ORDER BY receita DESC LIMIT 10""", tuple(p))
        por_disciplina = _rows(cur)
    return {"por_uf": por_uf, "por_disciplina": por_disciplina}


def serie_financeira(f: FiltrosPeriodo, escopo: Escopo, meses: int = 12) -> List[Dict[str, Any]]:
    """Por mês: vendido (data do pedido), recebido (data do pagamento) e vencido (data de vencimento)."""
    wp, pp = _w(f, escopo, "p", None)
    wg, pg_ = _w(f, escopo, "pg", None)
    sql = f"""
        WITH meses AS (
            SELECT generate_series(date_trunc('month', CURRENT_DATE) - make_interval(months => %s),
                                   date_trunc('month', CURRENT_DATE), interval '1 month')::date AS mes)
        SELECT to_char(m.mes, 'YYYY-MM') AS mes,
          (SELECT COALESCE(SUM(p.valor_total), 0) FROM pedidos p {wp} AND {PAGO}
              AND p.criado_em >= m.mes AND p.criado_em < m.mes + interval '1 month') AS vendido,
          (SELECT COALESCE(SUM(pg.valor), 0) FROM pagamentos pg {wg} AND pg.status = 'pago'
              AND pg.pago_em >= m.mes AND pg.pago_em < m.mes + interval '1 month') AS recebido,
          (SELECT COALESCE(SUM(pg.valor), 0) FROM pagamentos pg JOIN pedidos px ON px.id = pg.pedido_id {wg}
              AND pg.status IN ('pendente', 'vencido') AND px.status = 'aguardando_pagamento'
              AND pg.vencimento_em < LEAST(CURRENT_DATE, (m.mes + interval '1 month')::date)
              AND pg.vencimento_em >= m.mes) AS vencido
          FROM meses m ORDER BY m.mes"""
    with get_db_cursor() as cur:
        cur.execute(sql, (meses - 1, *pp, *pg_, *pg_))
        return _rows(cur)


# ---------------------------------------------------------------------------
# Logística
# ---------------------------------------------------------------------------


def logistica(f: FiltrosPeriodo, escopo: Escopo) -> Dict[str, Any]:
    wu, pu = _w(f, escopo, "p", None)  # só unidade (filas são "agora")
    we, pe = _w(f, escopo, "p", "p.enviado_em")
    wd, pd = _w(f, escopo, "p", "p.entregue_em")
    idade = "(CURRENT_DATE - COALESCE(p.pago_em, p.criado_em)::date)"
    with get_db_cursor() as cur:
        cur.execute(f"""
            SELECT COUNT(*) AS fila_total,
                   COUNT(*) FILTER (WHERE {idade} <= 2) AS fila_ate_2,
                   COUNT(*) FILTER (WHERE {idade} BETWEEN 3 AND 7) AS fila_3_7,
                   COUNT(*) FILTER (WHERE {idade} > 7) AS fila_mais_7,
                   MAX({idade}) AS fila_dias_mais_antigo,
                   COUNT(*) FILTER (WHERE p.tipo = 'kit') AS fila_kit,
                   COUNT(*) FILTER (WHERE p.tipo = 'livro') AS fila_livro,
                   COUNT(*) FILTER (WHERE p.tipo = 'ead_livro') AS fila_ead_livro,
                   COUNT(*) FILTER (WHERE p.tipo = 'troca' OR p.status = 'troca_solicitada') AS fila_troca
              FROM pedidos p {wu} AND {FILA_ENVIO}""", tuple(pu))
        fila = _norm(cur.fetchone())
        cur.execute(f"""
            SELECT COUNT(*) AS transito_total,
                   COUNT(*) FILTER (WHERE CURRENT_DATE - p.enviado_em::date > 15) AS transito_mais_15,
                   AVG(CURRENT_DATE - p.enviado_em::date) AS transito_dias_medio
              FROM pedidos p {wu} AND p.status = 'enviado'""", tuple(pu))
        transito = _norm(cur.fetchone())
        cur.execute(f"""
            SELECT p.id, p.numero, p.tipo, p.status, p.valor_total, p.pago_em, p.criado_em,
                   COALESCE(po.nome, e.nome, CASE WHEN p.aluno_id IS NOT NULL THEN 'Aluno EAD' END) AS destino,
                   p.entrega_cidade, p.entrega_uf, {idade} AS dias
              FROM pedidos p LEFT JOIN polos po ON po.id = p.polo_id LEFT JOIN escolas e ON e.id = p.escola_id
              {wu} AND {FILA_ENVIO} ORDER BY COALESCE(p.pago_em, p.criado_em) LIMIT 10""", tuple(pu))
        mais_antigos = _rows(cur)
        cur.execute(f"""
            SELECT p.id, p.numero, p.tipo, p.enviado_em, en.transportadora, en.codigo_rastreio,
                   COALESCE(po.nome, e.nome, CASE WHEN p.aluno_id IS NOT NULL THEN 'Aluno EAD' END) AS destino,
                   p.entrega_cidade, p.entrega_uf, (CURRENT_DATE - p.enviado_em::date) AS dias
              FROM pedidos p LEFT JOIN polos po ON po.id = p.polo_id LEFT JOIN escolas e ON e.id = p.escola_id
              LEFT JOIN LATERAL (SELECT transportadora, codigo_rastreio FROM envios WHERE pedido_id = p.id
                                  ORDER BY criado_em DESC LIMIT 1) en ON TRUE
              {wu} AND p.status = 'enviado' AND CURRENT_DATE - p.enviado_em::date > 15
             ORDER BY p.enviado_em LIMIT 10""", tuple(pu))
        transito_atrasado = _rows(cur)

        # No período, pelas datas certas.
        cur.execute(f"""
            SELECT
              (SELECT COUNT(*) FROM pedidos p {we} AND p.enviado_em IS NOT NULL) AS enviados,
              (SELECT COUNT(*) FROM pedidos p {wd} AND p.entregue_em IS NOT NULL AND p.status IN ('entregue', 'concluido'))
                AS entregues,
              (SELECT COUNT(*) FROM pedidos p {wd} AND p.status = 'troca') AS trocas_concluidas,
              (SELECT AVG(EXTRACT(EPOCH FROM (p.enviado_em - p.pago_em)) / 86400) FROM pedidos p {we}
                  AND p.enviado_em IS NOT NULL AND p.pago_em IS NOT NULL AND p.enviado_em >= p.pago_em) AS dias_pago_envio,
              (SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY EXTRACT(EPOCH FROM (p.enviado_em - p.pago_em)) / 86400)
                 FROM pedidos p {we} AND p.enviado_em IS NOT NULL AND p.pago_em IS NOT NULL AND p.enviado_em >= p.pago_em)
                AS mediana_pago_envio,
              (SELECT AVG(EXTRACT(EPOCH FROM (p.entregue_em - p.enviado_em)) / 86400) FROM pedidos p {wd}
                  AND p.entregue_em IS NOT NULL AND p.enviado_em IS NOT NULL AND p.entregue_em >= p.enviado_em)
                AS dias_envio_entrega,
              (SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY EXTRACT(EPOCH FROM (p.entregue_em - p.enviado_em)) / 86400)
                 FROM pedidos p {wd} AND p.entregue_em IS NOT NULL AND p.enviado_em IS NOT NULL
                  AND p.entregue_em >= p.enviado_em) AS mediana_envio_entrega
        """, tuple(pe + pd + pd + pe + pe + pd + pd))
        periodo = _norm(cur.fetchone())

        cur.execute(f"""
            SELECT COALESCE(NULLIF(INITCAP(LOWER(TRIM(en.transportadora))), ''), 'Não informada') AS transportadora,
                   COUNT(*) AS envios, COALESCE(SUM(en.volumes), 0) AS volumes,
                   COALESCE(SUM(en.peso_total_g), 0) AS peso_g
              FROM envios en JOIN pedidos p ON p.id = en.pedido_id {we}
             GROUP BY 1 ORDER BY envios DESC LIMIT 10""", tuple(pe))
        transportadoras = _rows(cur)
        cur.execute(f"""
            SELECT COUNT(*) AS etiquetas_pendentes FROM pedidos p {wu} AND {FILA_ENVIO} AND {COM_ENVIO}
               AND NOT EXISTS (SELECT 1 FROM envios en WHERE en.pedido_id = p.id AND en.etiqueta_gerada_em IS NOT NULL)""",
                    tuple(pu))
        etiquetas = int((cur.fetchone() or {}).get("etiquetas_pendentes") or 0)
        cur.execute(f"""
            SELECT COALESCE(NULLIF(UPPER(TRIM(p.entrega_uf)), ''), '—') AS uf,
                   COALESCE(NULLIF(INITCAP(LOWER(TRIM(p.entrega_cidade))), ''), '—') AS cidade, COUNT(*) AS envios
              FROM pedidos p {we} AND p.enviado_em IS NOT NULL GROUP BY 1, 2 ORDER BY envios DESC LIMIT 10""", tuple(pe))
        destinos = _rows(cur)
        cur.execute(f"""
            SELECT COALESCE(NULLIF(p.troca_motivo, ''), 'outro') AS motivo, COUNT(*) AS trocas,
                   COALESCE(SUM((SELECT SUM(ti.quantidade) FROM pedidos_troca_itens ti WHERE ti.pedido_id = p.id)), 0) AS livros
              FROM pedidos p {_w(f, escopo, 'p', 'p.criado_em')[0]} AND p.tipo = 'troca'
             GROUP BY 1 ORDER BY trocas DESC""", tuple(_w(f, escopo, "p", "p.criado_em")[1]))
        trocas = _rows(cur)
    for k in ("dias_pago_envio", "mediana_pago_envio", "dias_envio_entrega", "mediana_envio_entrega"):
        v = periodo.get(k)
        periodo[k] = round(float(v), 1) if v is not None else None
    if transito.get("transito_dias_medio") is not None:
        transito["transito_dias_medio"] = round(float(transito["transito_dias_medio"]), 1)
    return {
        **fila, **transito, **periodo, "etiquetas_pendentes": etiquetas,
        "mais_antigos": mais_antigos, "transito_atrasado": transito_atrasado,
        "transportadoras": transportadoras, "destinos": destinos, "trocas_por_motivo": trocas,
        "estoque": estoque(f),
    }


def estoque(f: FiltrosPeriodo) -> Dict[str, Any]:
    """Estoque central (global) + ruptura: demanda da fila de envio maior que o saldo."""
    with get_db_cursor() as cur:
        cur.execute("""
            SELECT COUNT(*) AS titulos, COALESCE(SUM(GREATEST(quantidade, 0)), 0) AS unidades,
                   COUNT(*) FILTER (WHERE quantidade = 0) AS zerados, COUNT(*) FILTER (WHERE quantidade < 0) AS negativos
              FROM estoque_livros""")
        resumo = _norm(cur.fetchone())
        cur.execute("""
            SELECT COALESCE(-SUM(m.quantidade), 0) AS baixas FROM estoque_movimentacoes m
             WHERE m.tipo IN ('baixa_envio', 'troca_saida') AND m.criado_em >= %s AND m.criado_em < %s::date + 1""",
                    (f.data_inicio, f.data_fim))
        resumo["baixas_periodo"] = int((cur.fetchone() or {}).get("baixas") or 0)
        cur.execute(f"""
            WITH demanda AS (
                SELECT pi.disciplina_id, SUM(pi.quantidade) AS qtd
                  FROM pedidos p JOIN pedidos_itens pi ON pi.pedido_id = p.id
                 WHERE p.status = 'pago_aguardando_envio' AND p.tipo IN ('livro', 'kit', 'ead_livro')
                   AND pi.disciplina_id IS NOT NULL
                 GROUP BY pi.disciplina_id
                UNION ALL
                SELECT ti.disciplina_receber_id, SUM(ti.quantidade)
                  FROM pedidos p JOIN pedidos_troca_itens ti ON ti.pedido_id = p.id
                 WHERE p.status = 'troca_solicitada' GROUP BY ti.disciplina_receber_id)
            SELECT d.id AS disciplina_id, d.nome, d.sku, SUM(dm.qtd)::int AS demanda,
                   COALESCE(MAX(el.quantidade), 0) AS saldo,
                   (SUM(dm.qtd) - GREATEST(COALESCE(MAX(el.quantidade), 0), 0))::int AS falta
              FROM demanda dm JOIN disciplinas d ON d.id = dm.disciplina_id
              LEFT JOIN estoque_livros el ON el.disciplina_id = d.id
             GROUP BY d.id, d.nome, d.sku
            HAVING SUM(dm.qtd) > GREATEST(COALESCE(MAX(el.quantidade), 0), 0)
             ORDER BY falta DESC LIMIT 20""")
        ruptura = _rows(cur)
        cur.execute("""
            SELECT d.id AS disciplina_id, d.nome, d.sku, el.quantidade AS saldo
              FROM estoque_livros el JOIN disciplinas d ON d.id = el.disciplina_id
             WHERE el.quantidade <= 0 AND COALESCE(d.ativo, TRUE)
             ORDER BY el.quantidade, d.nome LIMIT 20""")
        sem_saldo = _rows(cur)
    return {**resumo, "ruptura": ruptura, "sem_saldo": sem_saldo}


def serie_logistica(f: FiltrosPeriodo, escopo: Escopo, meses: int = 12) -> List[Dict[str, Any]]:
    wu, pu = _w(f, escopo, "p", None)
    sql = f"""
        WITH meses AS (
            SELECT generate_series(date_trunc('month', CURRENT_DATE) - make_interval(months => %s),
                                   date_trunc('month', CURRENT_DATE), interval '1 month')::date AS mes)
        SELECT to_char(m.mes, 'YYYY-MM') AS mes,
          (SELECT COUNT(*) FROM pedidos p {wu} AND p.enviado_em >= m.mes AND p.enviado_em < m.mes + interval '1 month')
            AS enviados,
          (SELECT COUNT(*) FROM pedidos p {wu} AND p.status IN ('entregue', 'concluido')
              AND p.entregue_em >= m.mes AND p.entregue_em < m.mes + interval '1 month') AS entregues,
          (SELECT ROUND(AVG(EXTRACT(EPOCH FROM (p.enviado_em - p.pago_em)) / 86400)::numeric, 1) FROM pedidos p {wu}
              AND p.enviado_em >= m.mes AND p.enviado_em < m.mes + interval '1 month'
              AND p.pago_em IS NOT NULL AND p.enviado_em >= p.pago_em) AS dias_pago_envio
          FROM meses m ORDER BY m.mes"""
    with get_db_cursor() as cur:
        cur.execute(sql, (meses - 1, *pu, *pu, *pu))
        rows = _rows(cur)
    for r in rows:
        r["dias_pago_envio"] = r["dias_pago_envio"] or 0
    return rows
