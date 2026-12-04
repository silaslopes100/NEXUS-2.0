"""Acesso ao banco do Console (SQL num lugar só)."""
from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from console.db import cursor


def _um(sql: str, params: tuple = ()) -> Optional[Dict[str, Any]]:
    with cursor() as cur:
        cur.execute(sql, params)
        linha = cur.fetchone()
    return dict(linha) if linha else None


def _varios(sql: str, params: tuple = ()) -> List[Dict[str, Any]]:
    with cursor() as cur:
        cur.execute(sql, params)
        return [dict(r) for r in cur.fetchall()]


def _exec(sql: str, params: tuple = ()) -> None:
    with cursor() as cur:
        cur.execute(sql, params)


# ------------------------------------------------------------------ operadores


def criar_operador(nome: str, email: str, senha_hash: str, totp_cripto: str) -> str:
    linha = _um(
        "INSERT INTO operadores (nome, email, senha_hash, totp_segredo_cripto) VALUES (%s, %s, %s, %s) RETURNING id",
        (nome.strip(), email.strip().lower(), senha_hash, totp_cripto),
    )
    return str(linha["id"])


def operador_por_email(email: str) -> Optional[Dict[str, Any]]:
    return _um("SELECT * FROM operadores WHERE email = %s", (email.strip().lower(),))


def operador(operador_id: str) -> Optional[Dict[str, Any]]:
    return _um("SELECT id, nome, email, ativo, sessao_versao, ultimo_login_em FROM operadores WHERE id = %s",
               (operador_id,))


def registrar_tentativa(email: str, ip: Optional[str], sucesso: bool) -> None:
    _exec("INSERT INTO tentativas_login (email, ip, sucesso) VALUES (%s, %s, %s)",
          (email.strip().lower()[:255], ip, sucesso))


def falhas_recentes(email: str, minutos: int) -> int:
    linha = _um(
        "SELECT count(*) AS n FROM tentativas_login WHERE email = %s AND NOT sucesso "
        "AND criado_em > now() - make_interval(mins => %s) "
        "AND criado_em > coalesce((SELECT max(criado_em) FROM tentativas_login WHERE email = %s AND sucesso), '-infinity')",
        (email.strip().lower(), minutos, email.strip().lower()),
    )
    return int(linha["n"])


def confirmar_login(operador_id: str, passo_totp: int) -> bool:
    """Grava o login e o passo TOTP usado; False se o passo já foi usado (corrida/reuso)."""
    linha = _um(
        "UPDATE operadores SET ultimo_login_em = now(), totp_ultimo_passo = %s "
        "WHERE id = %s AND totp_ultimo_passo < %s RETURNING id",
        (passo_totp, operador_id, passo_totp),
    )
    return linha is not None


def encerrar_sessoes(operador_id: str) -> None:
    _exec("UPDATE operadores SET sessao_versao = sessao_versao + 1 WHERE id = %s", (operador_id,))


# ------------------------------------------------------------------ clientes e instalações

_SELECT_CLIENTE = """
    SELECT c.id, c.nome, c.slug, c.status, c.observacoes, c.criado_em, c.atualizado_em,
           i.instalacao_id, i.api_url, i.front_url, (i.deploy_hook_cripto IS NOT NULL) AS tem_deploy_hook,
           i.ultimo_status, i.ultimo_status_em,
           pub.versao AS versao_publicada, pub.publicada_em, pub.dados->>'edicao' AS edicao,
           pub.dados->'marca'->>'nome' AS nome_plataforma,
           ult.versao AS ultima_versao, ult.status AS ultima_status,
           lic.valida_ate AS licenca_valida_ate, lic.numero AS licenca_numero,
           ct.carencia_dias AS contrato_carencia_dias, ct.aviso_dias AS contrato_aviso_dias
      FROM clientes c
      LEFT JOIN instalacoes i ON i.cliente_id = c.id
      LEFT JOIN LATERAL (SELECT versao, publicada_em, dados FROM configuracoes
                          WHERE cliente_id = c.id AND status = 'publicada'
                          ORDER BY versao DESC LIMIT 1) pub ON true
      LEFT JOIN LATERAL (SELECT versao, status FROM configuracoes
                          WHERE cliente_id = c.id ORDER BY versao DESC LIMIT 1) ult ON true
      LEFT JOIN LATERAL (SELECT valida_ate, numero FROM licencas
                          WHERE cliente_id = c.id ORDER BY numero DESC LIMIT 1) lic ON true
      LEFT JOIN contratos ct ON ct.cliente_id = c.id
"""


def listar_clientes() -> List[Dict[str, Any]]:
    return _varios(_SELECT_CLIENTE + " ORDER BY c.nome")


def cliente(cliente_id: str) -> Optional[Dict[str, Any]]:
    return _um(_SELECT_CLIENTE + " WHERE c.id = %s", (cliente_id,))


def criar_cliente(nome: str, slug: str, observacoes: Optional[str]) -> str:
    linha = _um("INSERT INTO clientes (nome, slug, observacoes) VALUES (%s, %s, %s) RETURNING id",
                (nome.strip(), slug, observacoes))
    return str(linha["id"])


def atualizar_cliente(cliente_id: str, nome: str, status: str, observacoes: Optional[str]) -> None:
    _exec("UPDATE clientes SET nome = %s, status = %s, observacoes = %s, atualizado_em = now() WHERE id = %s",
          (nome.strip(), status, observacoes, cliente_id))


# Tarefas que impedem excluir o cliente: qualquer uma rodando ou esperando, e provisionamento que não
# terminou (os recursos já criados na Neon/Vercel precisam ser desfeitos antes, senão ficam órfãos).
_JOB_IMPEDE_EXCLUSAO = """
    j.cliente_id = c.id AND (j.status IN ('pendente', 'em_andamento', 'aguardando_acao')
                             OR (j.tipo = 'provisionamento' AND j.status NOT IN ('concluido', 'cancelado')))
"""


def impedimento_exclusao(cliente_id: str) -> Optional[Dict[str, Any]]:
    return _um(f"SELECT j.tipo, j.status FROM jobs j JOIN clientes c ON c.id = j.cliente_id "
               f"WHERE c.id = %s AND {_JOB_IMPEDE_EXCLUSAO} LIMIT 1", (cliente_id,))


def excluir_cliente(cliente_id: str) -> bool:
    """Apaga o cliente e tudo dele no Console (instalação, versões, logos, tarefas).

    A auditoria fica (cliente_id vira NULL). Não exclui se surgiu uma tarefa que impede (checagem atômica).
    """
    linha = _um(f"DELETE FROM clientes c WHERE c.id = %s AND NOT EXISTS (SELECT 1 FROM jobs j WHERE {_JOB_IMPEDE_EXCLUSAO}) "
                "RETURNING c.id", (cliente_id,))
    return linha is not None


def slug_em_uso(slug: str) -> bool:
    return _um("SELECT 1 AS x FROM clientes WHERE slug = %s", (slug,)) is not None


def instalacao_id_em_uso(instalacao_id: str, exceto_cliente: Optional[str] = None) -> bool:
    return _um("SELECT 1 AS x FROM instalacoes WHERE instalacao_id = %s AND cliente_id IS DISTINCT FROM %s",
               (instalacao_id, exceto_cliente)) is not None


def instalacao(cliente_id: str) -> Optional[Dict[str, Any]]:
    return _um("SELECT * FROM instalacoes WHERE cliente_id = %s", (cliente_id,))


def salvar_instalacao(cliente_id: str, instalacao_id: str, api_url: str, front_url: Optional[str],
                      deploy_hook_cripto: Optional[str], trocar_hook: bool) -> None:
    _exec(
        """
        INSERT INTO instalacoes (cliente_id, instalacao_id, api_url, front_url, deploy_hook_cripto)
        VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT (cliente_id) DO UPDATE
           SET instalacao_id = EXCLUDED.instalacao_id, api_url = EXCLUDED.api_url, front_url = EXCLUDED.front_url,
               deploy_hook_cripto = CASE WHEN %s THEN EXCLUDED.deploy_hook_cripto ELSE instalacoes.deploy_hook_cripto END,
               atualizado_em = now()
        """,
        (cliente_id, instalacao_id, api_url, front_url, deploy_hook_cripto, trocar_hook),
    )


def gravar_status(cliente_id: str, status: Dict[str, Any]) -> None:
    _exec("UPDATE instalacoes SET ultimo_status = %s::jsonb, ultimo_status_em = now() WHERE cliente_id = %s",
          (json.dumps(status, default=str), cliente_id))


# ------------------------------------------------------------------ arquivos de marca


def inserir_asset(cliente_id: str, tipo: str, conteudo: bytes, mime: str, sha256: str,
                  nome_original: Optional[str], operador_id: str) -> str:
    linha = _um(
        "INSERT INTO assets (cliente_id, tipo, conteudo, mime, sha256, nome_original, criado_por) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id",
        (cliente_id, tipo, conteudo, mime, sha256, nome_original, operador_id),
    )
    return str(linha["id"])


def asset(cliente_id: str, asset_id: str) -> Optional[Dict[str, Any]]:
    linha = _um("SELECT id, tipo, conteudo, mime, sha256 FROM assets WHERE cliente_id = %s AND id = %s",
                (cliente_id, asset_id))
    if linha:
        linha["conteudo"] = bytes(linha["conteudo"])
    return linha


# ------------------------------------------------------------------ configurações


def inserir_config(cliente_id: str, dados: Dict[str, Any], operador_id: str) -> Dict[str, Any]:
    """Nova versão (rascunho). A trava de linha do cliente serializa versões concorrentes."""
    with cursor() as cur:
        cur.execute("SELECT id FROM clientes WHERE id = %s FOR UPDATE", (cliente_id,))
        cur.execute("SELECT coalesce(max(versao), 0) + 1 AS v FROM configuracoes WHERE cliente_id = %s", (cliente_id,))
        versao = cur.fetchone()["v"]
        cur.execute(
            "INSERT INTO configuracoes (cliente_id, versao, dados, criado_por) VALUES (%s, %s, %s::jsonb, %s) "
            "RETURNING id, versao, status, criado_em",
            (cliente_id, versao, json.dumps(dados, ensure_ascii=False), operador_id),
        )
        return dict(cur.fetchone())


def listar_configs(cliente_id: str) -> List[Dict[str, Any]]:
    return _varios(
        """
        SELECT c.id, c.versao, c.status, c.versao_instalacao, c.erro, c.redeploy_disparado, c.criado_em,
               c.publicada_em, oc.nome AS criado_por_nome, op.nome AS publicada_por_nome,
               c.dados->'marca'->>'nome' AS nome_plataforma, c.dados->>'edicao' AS edicao
          FROM configuracoes c
          LEFT JOIN operadores oc ON oc.id = c.criado_por
          LEFT JOIN operadores op ON op.id = c.publicada_por
         WHERE c.cliente_id = %s ORDER BY c.versao DESC
        """,
        (cliente_id,),
    )


def config(cliente_id: str, versao: Optional[int] = None) -> Optional[Dict[str, Any]]:
    if versao is None:
        return _um("SELECT * FROM configuracoes WHERE cliente_id = %s ORDER BY versao DESC LIMIT 1", (cliente_id,))
    return _um("SELECT * FROM configuracoes WHERE cliente_id = %s AND versao = %s", (cliente_id, versao))


def ultima_publicada(cliente_id: str) -> Optional[Dict[str, Any]]:
    return _um("SELECT * FROM configuracoes WHERE cliente_id = %s AND status = 'publicada' "
               "ORDER BY publicada_em DESC NULLS LAST LIMIT 1", (cliente_id,))


def maior_versao_instalacao(cliente_id: str) -> int:
    linha = _um("SELECT coalesce(max(versao_instalacao), 0) AS v FROM configuracoes WHERE cliente_id = %s",
                (cliente_id,))
    return int(linha["v"])


def marcar_publicada(config_id: str, versao_instalacao: int, operador_id: Optional[str], redeploy: bool) -> None:
    _exec(
        "UPDATE configuracoes SET status = 'publicada', versao_instalacao = %s, publicada_em = now(), "
        "publicada_por = %s, redeploy_disparado = %s, erro = NULL WHERE id = %s",
        (versao_instalacao, operador_id, redeploy, config_id),
    )


def marcar_falha(config_id: str, erro: str) -> None:
    _exec("UPDATE configuracoes SET status = 'falhou', erro = %s WHERE id = %s", (erro[:2000], config_id))


# ------------------------------------------------------------------ auditoria


def auditar(operador_id: Optional[str], acao: str, cliente_id: Optional[str] = None,
            detalhes: Optional[Dict[str, Any]] = None, ip: Optional[str] = None) -> None:
    _exec(
        "INSERT INTO auditoria (operador_id, acao, cliente_id, detalhes, ip) VALUES (%s, %s, %s, %s::jsonb, %s)",
        (operador_id, acao, cliente_id, json.dumps(detalhes or {}, ensure_ascii=False, default=str), ip),
    )


def listar_auditoria(cliente_id: Optional[str], limite: int) -> List[Dict[str, Any]]:
    return _varios(
        """
        SELECT a.id, a.acao, a.detalhes, a.ip, a.criado_em, o.nome AS operador_nome, c.nome AS cliente_nome,
               a.cliente_id
          FROM auditoria a
          LEFT JOIN operadores o ON o.id = a.operador_id
          LEFT JOIN clientes c ON c.id = a.cliente_id
         WHERE (%s::uuid IS NULL OR a.cliente_id = %s::uuid)
         ORDER BY a.criado_em DESC LIMIT %s
        """,
        (cliente_id, cliente_id, limite),
    )


# ------------------------------------------------------------------ tarefas (provisionamento e atualização)

_CAMPOS_JOB = ("id, tipo, cliente_id, lote_id, ordem, status, passo, dados, erro, tentativas, criado_em, criado_por, "
               "atualizado_em, concluido_em, (segredos_cripto IS NOT NULL) AS tem_segredos")


def criar_job(tipo: str, cliente_id: str, dados: Dict[str, Any], operador_id: Optional[str], status: str,
              passo: Optional[str], lote_id: Optional[str] = None, ordem: int = 0) -> Dict[str, Any]:
    return _um(
        f"INSERT INTO jobs (tipo, cliente_id, dados, criado_por, status, passo, lote_id, ordem) "
        f"VALUES (%s, %s, %s::jsonb, %s, %s, %s, %s, %s) RETURNING {_CAMPOS_JOB}",
        (tipo, cliente_id, json.dumps(dados, default=str), operador_id, status, passo, lote_id, ordem),
    )


def job(job_id: str) -> Optional[Dict[str, Any]]:
    return _um(f"SELECT {_CAMPOS_JOB}, segredos_cripto FROM jobs WHERE id = %s", (job_id,))


def jobs_do_cliente(cliente_id: str) -> List[Dict[str, Any]]:
    return _varios(f"SELECT {_CAMPOS_JOB} FROM jobs WHERE cliente_id = %s ORDER BY criado_em DESC", (cliente_id,))


def provisionamento_ativo(cliente_id: str) -> Optional[Dict[str, Any]]:
    return _um(f"SELECT {_CAMPOS_JOB} FROM jobs WHERE cliente_id = %s AND tipo = 'provisionamento' "
               "AND status <> 'cancelado'", (cliente_id,))


def reservar_job(job_id: str, minutos: int = 10) -> Optional[Dict[str, Any]]:
    """Trava a tarefa para um único executor (tela, cron) por vez; None se não está executável."""
    return _um(
        f"UPDATE jobs SET bloqueado_ate = now() + make_interval(mins => %s) "
        f"WHERE id = %s AND status = 'em_andamento' AND (bloqueado_ate IS NULL OR bloqueado_ate < now()) "
        f"RETURNING {_CAMPOS_JOB}, segredos_cripto",
        (minutos, job_id),
    )


def salvar_job(job_id: str, *, status: str, passo: Optional[str], dados: Dict[str, Any],
               segredos_cripto: Optional[str], erro: Optional[str] = None, falhou: bool = False) -> None:
    _exec(
        """
        UPDATE jobs SET status = %s, passo = %s, dados = %s::jsonb, segredos_cripto = %s, erro = %s,
               tentativas = tentativas + %s, bloqueado_ate = NULL, atualizado_em = now(),
               concluido_em = CASE WHEN %s = 'concluido' THEN now() ELSE concluido_em END
         WHERE id = %s
        """,
        (status, passo, json.dumps(dados, default=str), segredos_cripto, erro, 1 if falhou else 0, status, job_id),
    )


def mudar_status_job(job_id: str, status: str, de: tuple) -> bool:
    linha = _um("UPDATE jobs SET status = %s, erro = NULL, bloqueado_ate = NULL, atualizado_em = now() "
                "WHERE id = %s AND status = ANY(%s) RETURNING id", (status, job_id, list(de)))
    return linha is not None


def evento_job(job_id: str, passo: Optional[str], mensagem: str, nivel: str = "info") -> None:
    _exec("INSERT INTO job_eventos (job_id, passo, nivel, mensagem) VALUES (%s, %s, %s, %s)",
          (job_id, passo, nivel, mensagem[:4000]))


def eventos_job(job_id: str) -> List[Dict[str, Any]]:
    return _varios("SELECT id, passo, nivel, mensagem, criado_em FROM job_eventos WHERE job_id = %s ORDER BY id",
                   (job_id,))


def jobs_do_lote(lote_id: str) -> List[Dict[str, Any]]:
    return _varios(f"SELECT {_CAMPOS_JOB} FROM jobs WHERE lote_id = %s ORDER BY ordem", (lote_id,))


def jobs_em_andamento_sem_lote() -> List[str]:
    return [str(r["id"]) for r in _varios("SELECT id FROM jobs WHERE status = 'em_andamento' AND lote_id IS NULL")]


def lotes_ativos() -> List[str]:
    return [str(r["lote_id"]) for r in _varios(
        "SELECT DISTINCT lote_id FROM jobs WHERE lote_id IS NOT NULL AND status IN ('pendente', 'em_andamento')")]


def lotes_recentes(limite: int = 20) -> List[Dict[str, Any]]:
    return _varios(
        """
        SELECT j.lote_id, min(j.criado_em) AS criado_em, count(*) AS total,
               count(*) FILTER (WHERE j.status = 'concluido') AS concluidos,
               count(*) FILTER (WHERE j.status = 'falhou') AS falhas,
               count(*) FILTER (WHERE j.status IN ('pendente', 'em_andamento')) AS restantes,
               max(j.dados->>'versao') AS versao
          FROM jobs j WHERE j.lote_id IS NOT NULL
         GROUP BY j.lote_id ORDER BY min(j.criado_em) DESC LIMIT %s
        """,
        (limite,),
    )


def atualizar_instalacao(cliente_id: str, campos: Dict[str, Any]) -> None:
    """Grava/atualiza a instalação com os campos informados (usado pelo provisionamento)."""
    permitidos = {"instalacao_id", "api_url", "front_url", "neon_projeto_id", "vercel_api_projeto_id",
                  "vercel_front_projeto_id", "vercel_api_nome", "vercel_front_nome", "dsn_cripto", "versao_publicada"}
    campos = {k: v for k, v in campos.items() if k in permitidos}
    atribuicoes = ", ".join(f"{c} = %s" for c in campos)
    with cursor() as cur:
        # UPDATE primeiro: um INSERT parcial falharia nas colunas obrigatórias antes do ON CONFLICT.
        cur.execute(f"UPDATE instalacoes SET {atribuicoes}, atualizado_em = now() WHERE cliente_id = %s",
                    (*campos.values(), cliente_id))
        if cur.rowcount == 0:
            colunas = ", ".join(campos)
            marcadores = ", ".join(["%s"] * len(campos))
            cur.execute(f"INSERT INTO instalacoes (cliente_id, {colunas}) VALUES (%s, {marcadores})",
                        (cliente_id, *campos.values()))


def remover_instalacao(cliente_id: str) -> None:
    _exec("DELETE FROM instalacoes WHERE cliente_id = %s", (cliente_id,))


def instalacoes_provisionadas() -> List[Dict[str, Any]]:
    return _varios(
        """
        SELECT c.id AS cliente_id, c.nome, c.slug, c.status, i.api_url, i.front_url, i.versao_publicada,
               i.ultimo_status, i.ultimo_status_em, (i.dsn_cripto IS NOT NULL) AS tem_banco,
               (i.vercel_api_projeto_id IS NOT NULL AND i.vercel_front_projeto_id IS NOT NULL) AS tem_projetos
          FROM instalacoes i JOIN clientes c ON c.id = i.cliente_id
         ORDER BY c.nome
        """
    )


# ------------------------------------------------------------------ licença de uso e cobrança

_CAMPOS_CONTRATO = ("plano", "valor", "meio", "carencia_dias", "aviso_dias", "antecedencia_cobranca_dias",
                    "pagador_nome", "pagador_documento", "pagador_email", "pagador_telefone", "ativo")


def contrato(cliente_id: str) -> Optional[Dict[str, Any]]:
    return _um("SELECT * FROM contratos WHERE cliente_id = %s", (cliente_id,))


def salvar_contrato(cliente_id: str, dados: Dict[str, Any]) -> None:
    valores = [dados[c] for c in _CAMPOS_CONTRATO]
    colunas = ", ".join(_CAMPOS_CONTRATO)
    marcadores = ", ".join(["%s"] * len(_CAMPOS_CONTRATO))
    atualizacao = ", ".join(f"{c} = EXCLUDED.{c}" for c in _CAMPOS_CONTRATO)
    # Trocar o documento do pagador desfaz o vínculo com o cliente do Asaas (outro pagador).
    _exec(
        f"INSERT INTO contratos (cliente_id, {colunas}) VALUES (%s, {marcadores}) "
        f"ON CONFLICT (cliente_id) DO UPDATE SET {atualizacao}, atualizado_em = now(), "
        "asaas_cliente_id = CASE WHEN contratos.pagador_documento = EXCLUDED.pagador_documento "
        "THEN contratos.asaas_cliente_id END",
        (cliente_id, *valores),
    )


def gravar_asaas_cliente(cliente_id: str, asaas_cliente_id: str) -> None:
    _exec("UPDATE contratos SET asaas_cliente_id = %s WHERE cliente_id = %s", (asaas_cliente_id, cliente_id))


def contratos_ativos() -> List[Dict[str, Any]]:
    return _varios("SELECT ct.* FROM contratos ct JOIN instalacoes i ON i.cliente_id = ct.cliente_id "
                   "JOIN clientes c ON c.id = ct.cliente_id WHERE ct.ativo ORDER BY c.nome")


def ultima_licenca(cliente_id: str) -> Optional[Dict[str, Any]]:
    """A licença vigente é a de maior número (um ajuste pode encurtar a validade)."""
    return _um("SELECT * FROM licencas WHERE cliente_id = %s ORDER BY numero DESC LIMIT 1", (cliente_id,))


def listar_licencas(cliente_id: str, limite: int = 50) -> List[Dict[str, Any]]:
    return _varios(
        "SELECT l.id, l.numero, l.valida_ate, l.motivo, l.observacao, l.cobranca_id, l.emitida_em, "
        "l.enviada_em, l.erro_envio, o.nome AS emitida_por_nome "
        "FROM licencas l LEFT JOIN operadores o ON o.id = l.emitida_por "
        "WHERE l.cliente_id = %s ORDER BY l.numero DESC LIMIT %s",
        (cliente_id, limite),
    )


def inserir_licenca(cliente_id: str, valida_ate, motivo: str, observacao: Optional[str],
                    cobranca_id: Optional[str], operador_id: Optional[str], assinar) -> Dict[str, Any]:
    """Próximo número do cliente + token assinado, numa transação (trava o cliente contra corrida)."""
    with cursor() as cur:
        cur.execute("SELECT id FROM clientes WHERE id = %s FOR UPDATE", (cliente_id,))
        cur.execute("SELECT COALESCE(MAX(numero), 0) + 1 AS n FROM licencas WHERE cliente_id = %s", (cliente_id,))
        numero = int(cur.fetchone()["n"])
        token = assinar(numero)
        cur.execute(
            "INSERT INTO licencas (cliente_id, numero, valida_ate, motivo, observacao, cobranca_id, token, emitida_por) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING *",
            (cliente_id, numero, valida_ate, motivo, observacao, cobranca_id, token, operador_id),
        )
        return dict(cur.fetchone())


def marcar_licenca_enviada(licenca_id: str, erro: Optional[str]) -> None:
    if erro:
        _exec("UPDATE licencas SET erro_envio = %s WHERE id = %s", (erro[:500], licenca_id))
    else:
        _exec("UPDATE licencas SET enviada_em = now(), erro_envio = NULL WHERE id = %s", (licenca_id,))


def licencas_nao_enviadas() -> List[Dict[str, Any]]:
    """Última licença de cada cliente que ainda não chegou à instalação."""
    return _varios(
        "SELECT * FROM (SELECT DISTINCT ON (l.cliente_id) l.* FROM licencas l "
        "ORDER BY l.cliente_id, l.numero DESC) ultima WHERE ultima.enviada_em IS NULL"
    )


def cobranca(cobranca_id: str) -> Optional[Dict[str, Any]]:
    return _um("SELECT * FROM cobrancas WHERE id = %s", (cobranca_id,))


def cobranca_por_asaas(asaas_id: str) -> Optional[Dict[str, Any]]:
    return _um("SELECT * FROM cobrancas WHERE asaas_id = %s", (asaas_id,))


def cobranca_do_periodo(cliente_id: str, periodo_inicio) -> Optional[Dict[str, Any]]:
    return _um("SELECT * FROM cobrancas WHERE cliente_id = %s AND periodo_inicio = %s "
               "AND status IN ('pendente', 'vencido', 'pago')", (cliente_id, periodo_inicio))


def listar_cobrancas(cliente_id: str, limite: int = 50) -> List[Dict[str, Any]]:
    return _varios("SELECT * FROM cobrancas WHERE cliente_id = %s ORDER BY periodo_inicio DESC, criado_em DESC LIMIT %s",
                   (cliente_id, limite))


def cobrancas_em_aberto() -> List[Dict[str, Any]]:
    return _varios("SELECT * FROM cobrancas WHERE status IN ('pendente', 'vencido') AND asaas_id IS NOT NULL")


def inserir_cobranca(cliente_id: str, dados: Dict[str, Any], operador_id: Optional[str]) -> Dict[str, Any]:
    campos = ("asaas_id", "status", "valor", "vencimento", "periodo_inicio", "periodo_fim", "meio",
              "invoice_url", "boleto_url", "pix_copia_cola")
    linha = _um(
        f"INSERT INTO cobrancas (cliente_id, {', '.join(campos)}, criado_por) "
        f"VALUES (%s, {', '.join(['%s'] * len(campos))}, %s) RETURNING *",
        (cliente_id, *[dados.get(c) for c in campos], operador_id),
    )
    return linha  # type: ignore[return-value]


def atualizar_cobranca(cobranca_id: str, campos: Dict[str, Any], de: Optional[tuple] = None) -> Optional[Dict[str, Any]]:
    """Atualiza; com ``de``, só se o status atual estiver na lista (transição atômica). None se não mudou."""
    sets = ", ".join(f"{c} = %s" for c in campos)
    condicao = " AND status = ANY(%s)" if de else ""
    params = (*campos.values(), cobranca_id, *([list(de)] if de else []))
    return _um(f"UPDATE cobrancas SET {sets}, atualizado_em = now() WHERE id = %s{condicao} RETURNING *", params)


def registrar_evento_webhook(evento_id: str, tipo: str, asaas_id: Optional[str]) -> bool:
    """False se o evento já foi recebido antes."""
    return _um("INSERT INTO webhook_eventos (evento_id, tipo, asaas_id) VALUES (%s, %s, %s) "
               "ON CONFLICT (evento_id) DO NOTHING RETURNING evento_id", (evento_id, tipo, asaas_id)) is not None


def resultado_evento_webhook(evento_id: str, resultado: str) -> None:
    _exec("UPDATE webhook_eventos SET resultado = %s WHERE evento_id = %s", (resultado[:500], evento_id))


def esquecer_evento_webhook(evento_id: str) -> None:
    """Processamento falhou: apaga o registro para o reenvio do Asaas ser processado."""
    _exec("DELETE FROM webhook_eventos WHERE evento_id = %s", (evento_id,))


# ------------------------------------------------------------------ carga inicial (rollout por polo)


def carga_inicial(cliente_id: str) -> Optional[Dict[str, Any]]:
    return _um("SELECT c.parametros, c.atualizado_em, o.nome AS atualizado_por_nome FROM cargas_iniciais c "
               "LEFT JOIN operadores o ON o.id = c.atualizado_por WHERE c.cliente_id = %s", (cliente_id,))


def salvar_carga_inicial(cliente_id: str, parametros: Dict[str, Any], operador_id: Optional[str]) -> None:
    _exec(
        "INSERT INTO cargas_iniciais (cliente_id, parametros, atualizado_por) VALUES (%s, %s, %s) "
        "ON CONFLICT (cliente_id) DO UPDATE SET parametros = EXCLUDED.parametros, "
        "atualizado_por = EXCLUDED.atualizado_por, atualizado_em = now()",
        (cliente_id, json.dumps(parametros), operador_id),
    )


def cancelar_cargas_com_falha(cliente_id: str) -> None:
    """Uma execução nova substitui a que falhou (ela leria os mesmos parâmetros salvos)."""
    _exec("UPDATE jobs SET status = 'cancelado', atualizado_em = now() "
          "WHERE cliente_id = %s AND tipo = 'carga' AND status = 'falhou'", (cliente_id,))
