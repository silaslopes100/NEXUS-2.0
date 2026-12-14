"""Carga inicial de uma instalação nova a partir da base atual do NEXUS (rollout por polo).

O operador escolhe, por cliente, o que vem da base atual (``CONSOLE_NEXUS_ORIGEM_DSN``, só leitura) para o
banco novo do cliente, no passo "carga" do provisionamento:

- **Polo** (um polo): leva junto, obrigatoriamente, as tabelas relacionadas: escolas do polo, usuários do
  polo e das escolas (com o coordenador e os secretários), os perfis que esses usuários usam e os cadastros
  de aluno e de professor desses usuários. As matrículas dos alunos são **renumeradas** no padrão do cliente
  (``<prefixo da marca>-<ano>-<7 dígitos>``, a mesma sequência que a instalação usa para matrículas novas).
- **Cursos** (um ou mais): leva junto as disciplinas vinculadas, as avaliações delas (com questões e
  alternativas; as tentativas dos alunos não), o conteúdo delas (materiais, configuração e estrutura do AVA:
  capítulos, aulas e itens; produto/kit) e o calendário acadêmico do curso.

- **Notas do legado**: a maior nota de cada aluno por disciplina (carregada na base atual pelo ETL do
  nexus-backend) vai junto quando o aluno e a disciplina estão no destino, e o histórico é recalculado lá.
  Notas de provas feitas na base atual não vêm, como as tentativas.

  Os **arquivos** dos materiais e anexos são copiados depois, no passo "arquivos" (``console.arquivos_carga``),
  quando os stores do Blob da instalação já existem.

As tabelas relacionadas não são opcionais: o servidor sempre as inclui (:func:`normalizar`), mesmo que a
tela mande outra coisa. Os registros mantêm o mesmo ``id`` (UUID) da origem, então as ligações entre eles
continuam valendo; a cópia é idempotente (``ON CONFLICT DO NOTHING``) e pode ser repetida numa nova tentativa.
"""
from __future__ import annotations

import re
from contextlib import closing
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence

import psycopg2
from psycopg2.extras import Json, RealDictCursor, execute_values

# Catálogo mostrado na tela. "relacionadas" = tabelas que vão junto, sempre (não dá para desmarcar).
GRUPOS: List[Dict[str, Any]] = [
    {
        "chave": "polo",
        "tabela": "polos",
        "titulo": "Polo",
        "descricao": "Escolha um polo da base atual. Vão junto as escolas e os usuários dele.",
        "selecao": "um",
        "relacionadas": [
            {"tabela": "escolas", "motivo": "Escolas vinculadas ao polo."},
            {"tabela": "usuarios", "motivo": "Usuários do polo e das escolas dele, com o coordenador e os secretários."},
            {"tabela": "perfis", "motivo": "Perfis usados por esses usuários (casados pelo nome)."},
            {"tabela": "alunos", "motivo": "Cadastro de aluno desses usuários. A matrícula é renumerada com o prefixo do cliente."},
            {"tabela": "professores", "motivo": "Cadastro de professor desses usuários."},
            {"tabela": "notas", "motivo": "Notas do legado (a maior por disciplina), para as disciplinas que estão no destino."},
            {"tabela": "historico_unificado", "motivo": "Histórico dos alunos, recalculado pelas notas."},
        ],
    },
    {
        "chave": "cursos",
        "tabela": "cursos",
        "titulo": "Cursos",
        "descricao": "Escolha um ou mais cursos da base atual. Vão junto as disciplinas vinculadas.",
        "selecao": "varios",
        "relacionadas": [
            {"tabela": "disciplinas", "motivo": "Disciplinas (matriz) vinculadas aos cursos."},
            {"tabela": "avaliacoes", "motivo": "Avaliações das disciplinas (sem as tentativas dos alunos)."},
            {"tabela": "avaliacao_questoes", "motivo": "Questões das avaliações."},
            {"tabela": "avaliacao_alternativas", "motivo": "Alternativas das questões."},
            {"tabela": "disciplina_conteudos", "motivo": "Materiais das disciplinas (os arquivos são copiados em seguida)."},
            {"tabela": "ava_disciplina_config", "motivo": "Configuração das disciplinas no AVA (capa, valores, sequencial)."},
            {"tabela": "ava_capitulos", "motivo": "Capítulos do AVA das disciplinas."},
            {"tabela": "ava_aulas", "motivo": "Aulas dos capítulos (ligadas às avaliações copiadas)."},
            {"tabela": "ava_aula_itens", "motivo": "Itens das aulas: vídeos, textos e anexos (os arquivos são copiados em seguida)."},
            {"tabela": "produtos", "motivo": "Produto/kit de cada disciplina (mesmo SKU)."},
            {"tabela": "calendarios_academicos", "motivo": "Calendário acadêmico ligado ao curso, se houver."},
        ],
    },
]
_GRUPO = {g["chave"]: g for g in GRUPOS}

# Ordem de gravação (pai antes de filho).
ORDEM = ["perfis", "polos", "escolas", "usuarios", "alunos", "professores", "calendarios_academicos", "cursos",
         "disciplinas", "avaliacoes", "avaliacao_questoes", "avaliacao_alternativas", "disciplina_conteudos",
         "ava_disciplina_config", "ava_capitulos", "ava_aulas", "ava_aula_itens", "produtos", "notas", "historico_unificado"]

TIMEOUT_CONEXAO_S = 10
PREFIXO_PADRAO = "NX"
_RE_PREFIXO = re.compile(r"[A-Z]{2,4}")


class ErroCarga(Exception):
    pass


# ------------------------------------------------------------------ parâmetros


def vazio() -> Dict[str, Any]:
    return {"polo": {"ativo": False, "polo_id": None, "tabelas": []},
            "cursos": {"ativo": False, "curso_ids": [], "tabelas": []}}


def obrigatorias(chave: str) -> List[str]:
    g = _GRUPO[chave]
    return [g["tabela"], *(r["tabela"] for r in g["relacionadas"])]


def normalizar(parametros: Dict[str, Any]) -> Dict[str, Any]:
    """Aplica as regras: grupo marcado leva a tabela principal e todas as relacionadas."""
    p = vazio()
    polo = parametros.get("polo") or {}
    if polo.get("ativo"):
        p["polo"] = {"ativo": True, "polo_id": polo.get("polo_id"), "tabelas": obrigatorias("polo")}
    cursos = parametros.get("cursos") or {}
    if cursos.get("ativo"):
        ids = list(dict.fromkeys(cursos.get("curso_ids") or []))
        p["cursos"] = {"ativo": True, "curso_ids": ids, "tabelas": obrigatorias("cursos")}
    return p


def tem_carga(parametros: Optional[Dict[str, Any]]) -> bool:
    return bool(parametros) and any((parametros.get(k) or {}).get("ativo") for k in _GRUPO)


# ------------------------------------------------------------------ origem (base atual, só leitura)


def _conectar_origem(dsn: str):
    if not dsn:
        raise ErroCarga("Base atual do NEXUS não configurada no Console (CONSOLE_NEXUS_ORIGEM_DSN).")
    try:
        conn = psycopg2.connect(dsn, connect_timeout=TIMEOUT_CONEXAO_S)
    except psycopg2.OperationalError as exc:
        raise ErroCarga(f"Não foi possível conectar à base atual do NEXUS: {str(exc).strip()}") from exc
    conn.set_session(readonly=True)
    return conn


def listar_polos(dsn: str) -> List[Dict[str, Any]]:
    with closing(_conectar_origem(dsn)) as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            "WITH esc AS (SELECT polo_id, count(*) AS n FROM escolas WHERE polo_id IS NOT NULL GROUP BY polo_id), "
            "usu AS (SELECT COALESCE(u.polo_id, e.polo_id) AS polo_id, count(u.id) AS n, count(a.id) AS alunos, "
            "        count(pr.id) AS professores FROM usuarios u LEFT JOIN escolas e ON e.id = u.escola_id "
            "        LEFT JOIN alunos a ON a.usuario_id = u.id LEFT JOIN professores pr ON pr.usuario_id = u.id GROUP BY 1) "
            "SELECT p.id::text AS id, p.nome, p.cidade, p.uf, p.status, "
            "       COALESCE(esc.n, 0) AS escolas, COALESCE(usu.n, 0) AS usuarios, "
            "       COALESCE(usu.alunos, 0) AS alunos, COALESCE(usu.professores, 0) AS professores "
            "FROM polos p LEFT JOIN esc ON esc.polo_id = p.id LEFT JOIN usu ON usu.polo_id = p.id "
            "ORDER BY p.nome"
        )
        return [dict(r) for r in cur.fetchall()]


def listar_cursos(dsn: str) -> List[Dict[str, Any]]:
    with closing(_conectar_origem(dsn)) as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(
            "SELECT c.id::text AS id, c.nome, c.modalidade, c.status, c.nivel_academico, ca.nome AS calendario, "
            "       (SELECT count(*) FROM disciplinas d WHERE d.curso_id = c.id) AS disciplinas, "
            "       (SELECT count(*) FROM avaliacoes a JOIN disciplinas d ON d.id = a.disciplina_id "
            "         WHERE d.curso_id = c.id) AS avaliacoes, "
            "       (SELECT count(*) FROM disciplina_conteudos m JOIN disciplinas d ON d.id = m.disciplina_id "
            "         WHERE d.curso_id = c.id) AS materiais, "
            "       (SELECT count(*) FROM ava_aulas a JOIN ava_capitulos cap ON cap.id = a.capitulo_id "
            "         JOIN disciplinas d ON d.id = cap.disciplina_id WHERE d.curso_id = c.id) AS aulas_ava "
            "FROM cursos c LEFT JOIN calendarios_academicos ca ON ca.id = c.calendario_id ORDER BY c.nome"
        )
        return [dict(r) for r in cur.fetchall()]


def validar_selecao(dsn: str, parametros: Dict[str, Any]) -> None:
    """Confere na base atual se o polo e os cursos escolhidos existem."""
    polo, cursos = parametros["polo"], parametros["cursos"]
    if polo["ativo"] and not polo["polo_id"]:
        raise ErroCarga("Escolha o polo que será carregado.")
    if cursos["ativo"] and not cursos["curso_ids"]:
        raise ErroCarga("Escolha pelo menos um curso.")
    if not tem_carga(parametros):
        return
    with closing(_conectar_origem(dsn)) as conn, conn.cursor() as cur:
        if polo["ativo"]:
            cur.execute("SELECT 1 FROM polos WHERE id::text = %s", (polo["polo_id"],))
            if not cur.fetchone():
                raise ErroCarga("O polo escolhido não existe na base atual do NEXUS.")
        if cursos["ativo"]:
            cur.execute("SELECT id::text FROM cursos WHERE id::text = ANY(%s)", (cursos["curso_ids"],))
            faltando = set(cursos["curso_ids"]) - {r[0] for r in cur.fetchall()}
            if faltando:
                raise ErroCarga(f"{len(faltando)} curso(s) escolhido(s) não existem na base atual do NEXUS.")


# ------------------------------------------------------------------ cópia


def _colunas(cur, tabela: str) -> Dict[str, str]:
    cur.execute(
        "SELECT column_name, data_type FROM information_schema.columns "
        "WHERE table_schema = 'public' AND table_name = %s ORDER BY ordinal_position",
        (tabela,),
    )
    return {r[0]: r[1] for r in cur.fetchall()}


class _Copia:
    def __init__(self, origem, destino, log: Callable[..., None], prefixo: str = PREFIXO_PADRAO) -> None:
        self.prefixo = prefixo
        self.o = origem.cursor(cursor_factory=RealDictCursor)
        self.d = destino.cursor()
        self.log = log
        self.resultado: Dict[str, Dict[str, int]] = {}

    def ler(self, tabela: str, where: str, params: Sequence[Any]) -> List[Dict[str, Any]]:
        self.o.execute(f"SELECT * FROM {tabela} WHERE {where}", params)  # noqa: S608 - tabela vem de ORDEM
        return [dict(r) for r in self.o.fetchall()]

    def gravar(self, tabela: str, linhas: List[Dict[str, Any]], conflito: str = "") -> int:
        """Insere as colunas que existem nos dois lados; ignora o que já existe (ou viola uma UNIQUE)."""
        conta = self.resultado.setdefault(tabela, {"lidos": 0, "inseridos": 0})
        conta["lidos"] += len(linhas)
        if not linhas:
            return 0
        destino = _colunas(self.d, tabela)
        cols = [c for c in linhas[0] if c in destino]
        json_cols = {c for c in cols if destino[c] in ("json", "jsonb")}
        valores = [tuple(Json(l[c]) if c in json_cols and l[c] is not None else l[c] for c in cols) for l in linhas]
        lista = ", ".join(cols)
        inseridos = execute_values(
            self.d,
            f"INSERT INTO {tabela} ({lista}) VALUES %s ON CONFLICT {conflito} DO NOTHING RETURNING 1",  # noqa: S608
            valores, page_size=500, fetch=True,
        )
        conta["inseridos"] += len(inseridos)
        ignorados = len(linhas) - len(inseridos)
        self.log(f"{tabela}: {len(inseridos)} inserido(s)" + (f", {ignorados} já existiam ou conflitaram (ignorados)" if ignorados else "") + ".")
        return len(inseridos)

    # --- grupos

    def polo(self, polo_id: str) -> None:
        polos = self.ler("polos", "id::text = %s", (polo_id,))
        if not polos:
            raise ErroCarga("O polo escolhido não existe mais na base atual do NEXUS.")
        coordenador = polos[0].get("coordenador_usuario_id")
        escolas = self.ler("escolas", "polo_id::text = %s", (polo_id,))
        escola_ids = [e["id"] for e in escolas]
        secretarios = {e["id"]: e.get("secretario_usuario_id") for e in escolas if e.get("secretario_usuario_id")}
        extras = [u for u in [coordenador, *secretarios.values()] if u]
        usuarios = self.ler("usuarios", "polo_id::text = %s OR escola_id = ANY(%s::uuid[]) OR id = ANY(%s::uuid[])",
                            (polo_id, [str(i) for i in escola_ids], [str(i) for i in extras]))

        # Perfis: casados pelo nome (a instalação nova já tem os perfis padrão com outros ids).
        perfil_ids = sorted({str(u["perfil_id"]) for u in usuarios if u.get("perfil_id")})
        perfis = self.ler("perfis", "id = ANY(%s::uuid[])", (perfil_ids,)) if perfil_ids else []
        self.gravar("perfis", [{"nome": p["nome"], "descricao": p.get("descricao")} for p in perfis], "(nome)")
        self.d.execute("SELECT nome, id FROM perfis")
        destino_por_nome = dict(self.d.fetchall())
        perfil_destino = {p["id"]: destino_por_nome.get(p["nome"]) for p in perfis}

        # Ligações para usuários só depois que eles existirem.
        self.gravar("polos", [{**p, "coordenador_usuario_id": None} for p in polos])
        self.gravar("escolas", [{**e, "secretario_usuario_id": None} for e in escolas])
        # Referências para fora da carga (outro polo, escola de outro polo) ficam vazias: a FK não acharia o pai.
        copiados, escolas_copiadas = {u["id"] for u in usuarios}, set(escola_ids)
        self.gravar("usuarios", [
            {**u, "perfil_id": perfil_destino.get(u.get("perfil_id")),
             "polo_id": u["polo_id"] if str(u.get("polo_id")) == str(polos[0]["id"]) else None,
             "escola_id": u["escola_id"] if u.get("escola_id") in escolas_copiadas else None,
             "inativado_por": u.get("inativado_por") if u.get("inativado_por") in copiados else None}
            for u in usuarios
        ])
        self.cadastros(usuarios, str(polos[0]["id"]), escolas_copiadas)
        if coordenador:
            self.d.execute(
                "UPDATE polos SET coordenador_usuario_id = %s WHERE id = %s "
                "AND EXISTS (SELECT 1 FROM usuarios WHERE id = %s)", (coordenador, polos[0]["id"], coordenador))
        for escola_id, usuario_id in secretarios.items():
            self.d.execute(
                "UPDATE escolas SET secretario_usuario_id = %s WHERE id = %s "
                "AND EXISTS (SELECT 1 FROM usuarios WHERE id = %s)", (usuario_id, escola_id, usuario_id))

    def cadastros(self, usuarios: List[Dict[str, Any]], polo_id: str, escolas_copiadas: set) -> None:
        """Alunos e professores dos usuários que de fato entraram no destino (um usuário ignorado por
        conflito de e-mail/CPF não existe lá com o mesmo id, e a FK recusaria o cadastro)."""
        ids = [str(u["id"]) for u in usuarios]
        if not ids:
            self.gravar("alunos", [])
            self.gravar("professores", [])
            return
        self.d.execute("SELECT id::text FROM usuarios WHERE id = ANY(%s::uuid[])", (ids,))
        no_destino = [r[0] for r in self.d.fetchall()]

        def ajustar(linha: Dict[str, Any]) -> Dict[str, Any]:
            return {**linha,
                    "polo_id": linha["polo_id"] if str(linha.get("polo_id")) == polo_id else None,
                    "escola_id": linha["escola_id"] if linha.get("escola_id") in escolas_copiadas else None}

        alunos = [ajustar(a) for a in self.ler("alunos", "usuario_id = ANY(%s::uuid[])", (no_destino,))] if no_destino else []
        # Só os alunos que ainda não estão no destino recebem número (repetir a carga não gasta a sequência).
        if alunos:
            self.d.execute("SELECT id::text, usuario_id::text FROM alunos "
                           "WHERE id = ANY(%s::uuid[]) OR usuario_id = ANY(%s::uuid[])",
                           ([str(a["id"]) for a in alunos], no_destino))
            ja = {v for linha in self.d.fetchall() for v in linha}
            novos = [a for a in alunos if str(a["id"]) not in ja and str(a["usuario_id"]) not in ja]
            self.resultado.setdefault("alunos", {"lidos": 0, "inseridos": 0})["lidos"] += len(alunos) - len(novos)
            alunos = self.renumerar(novos)
        self.gravar("alunos", alunos)
        professores = self.ler("professores", "usuario_id = ANY(%s::uuid[])", (no_destino,)) if no_destino else []
        self.gravar("professores", [ajustar(p) for p in professores])

    def renumerar(self, alunos: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Matrícula no padrão do cliente, pela mesma sequência da instalação, na ordem da matrícula antiga."""
        if not alunos:
            return []
        alunos = sorted(alunos, key=lambda a: (a.get("numero_matricula") or "~", str(a.get("criado_em") or "")))
        self.d.execute("SELECT to_char(now(), 'YYYY'), nextval('seq_matricula_aluno') FROM generate_series(1, %s)",
                       (len(alunos),))
        numeros = [f"{self.prefixo}-{ano}-{int(n):07d}" for ano, n in self.d.fetchall()]
        self.log(f"alunos: {len(alunos)} matrícula(s) renumerada(s) ({numeros[0]} a {numeros[-1]}).")
        return [{**a, "numero_matricula": numero} for a, numero in zip(alunos, numeros)]

    def cursos(self, curso_ids: Iterable[str]) -> None:
        ids = list(curso_ids)
        cursos = self.ler("cursos", "id::text = ANY(%s)", (ids,))
        if len(cursos) != len(ids):
            self.log(f"{len(ids) - len(cursos)} curso(s) escolhido(s) não existem mais na base atual (ignorados).")
        calendario_ids = sorted({str(c["calendario_id"]) for c in cursos if c.get("calendario_id")})
        calendarios = self.ler("calendarios_academicos", "id = ANY(%s::uuid[])", (calendario_ids,)) if calendario_ids else []
        disciplinas = self.ler("disciplinas", "curso_id::text = ANY(%s)", ([str(c["id"]) for c in cursos],))
        self.gravar("calendarios_academicos", calendarios)
        self.gravar("cursos", cursos)
        self.gravar("disciplinas", disciplinas)
        # Só o que pertence a disciplinas que de fato estão no destino (uma ignorada por SKU repetido, não).
        presentes = sorted(self._existentes("disciplinas", [str(d["id"]) for d in disciplinas]))
        self.avaliacoes(presentes)
        self.conteudos(presentes)

    def _existentes(self, tabela: str, ids: List[str]) -> set:
        """Ids que existem no destino (o pai pode ter sido ignorado por conflito, e a FK recusaria o filho)."""
        if not ids:
            return set()
        self.d.execute(f"SELECT id::text FROM {tabela} WHERE id = ANY(%s::uuid[])", (ids,))  # noqa: S608
        return {r[0] for r in self.d.fetchall()}

    def _filhos(self, tabela: str, coluna: str, pais: List[str]) -> List[Dict[str, Any]]:
        return self.ler(tabela, f"{coluna} = ANY(%s::uuid[])", (pais,)) if pais else []

    def avaliacoes(self, presentes: List[str]) -> None:
        """Avaliações das disciplinas, com questões e alternativas. As tentativas dos alunos não vêm."""
        avaliacoes = self.ler("avaliacoes", "disciplina_id = ANY(%s::uuid[])", (presentes,)) if presentes else []
        autores = self._existentes("usuarios", sorted({str(a["criado_por"]) for a in avaliacoes if a.get("criado_por")}))
        self.gravar("avaliacoes", [{**a, "criado_por": a["criado_por"] if str(a.get("criado_por")) in autores else None}
                                   for a in avaliacoes])
        aval_ids = sorted(self._existentes("avaliacoes", [str(a["id"]) for a in avaliacoes]))
        questoes = self.ler("avaliacao_questoes", "avaliacao_id = ANY(%s::uuid[])", (aval_ids,)) if aval_ids else []
        self.gravar("avaliacao_questoes", questoes)
        questao_ids = sorted(self._existentes("avaliacao_questoes", [str(q["id"]) for q in questoes]))
        alternativas = (self.ler("avaliacao_alternativas", "questao_id = ANY(%s::uuid[])", (questao_ids,))
                        if questao_ids else [])
        self.gravar("avaliacao_alternativas", alternativas)

    def conteudos(self, presentes: List[str]) -> None:
        """Materiais, configuração e estrutura do AVA (capítulos > aulas > itens) e o produto/kit das disciplinas."""
        materiais = self._filhos("disciplina_conteudos", "disciplina_id", presentes)
        self.gravar("disciplina_conteudos", materiais)
        self.gravar("ava_disciplina_config", self._filhos("ava_disciplina_config", "disciplina_id", presentes))
        # Capítulo de disciplina não é de treinamento (treinamentos não vêm na carga).
        capitulos = [{**c, "treinamento_id": None} for c in self._filhos("ava_capitulos", "disciplina_id", presentes)]
        self.gravar("ava_capitulos", capitulos)
        caps = sorted(self._existentes("ava_capitulos", [str(c["id"]) for c in capitulos]))
        aulas = self._filhos("ava_aulas", "capitulo_id", caps)
        avals = self._existentes("avaliacoes", sorted({str(a["avaliacao_id"]) for a in aulas if a.get("avaliacao_id")}))
        self.gravar("ava_aulas", [{**a, "avaliacao_id": a["avaliacao_id"] if str(a.get("avaliacao_id")) in avals else None}
                                  for a in aulas])
        aula_ids = sorted(self._existentes("ava_aulas", [str(a["id"]) for a in aulas]))
        itens = self._filhos("ava_aula_itens", "aula_id", aula_ids)
        self.gravar("ava_aula_itens", itens)
        self.gravar("produtos", self._filhos("produtos", "disciplina_id", presentes))

        arquivos = (sum(1 for m in materiais if m.get("arquivo_storage_key"))
                    + sum(1 for i in itens if i.get("arquivo_pathname")))
        if arquivos:
            self.log(f"{arquivos} material(is)/anexo(s) com arquivo: serão copiados no passo de arquivos.")

    def notas(self) -> None:
        """Notas do legado dos alunos e disciplinas presentes no destino (inclusive de cargas anteriores)."""
        self.d.execute("SELECT id::text FROM alunos")
        alunos = [r[0] for r in self.d.fetchall()]
        self.d.execute("SELECT id::text FROM disciplinas")
        disciplinas = [r[0] for r in self.d.fetchall()]
        self.gravar("notas", self.ler(
            "notas", "legacy_table = 'quiz' AND aluno_id = ANY(%s::uuid[]) AND disciplina_id = ANY(%s::uuid[])",
            (alunos, disciplinas)))
        # Mesma regra da instalação: vale a maior nota, aprovado a partir de 6.
        self.d.execute(
            "INSERT INTO historico_unificado AS h (aluno_id, disciplina_id, nota_final, status, eh_extra_grade, atualizado_em) "
            "SELECT n.aluno_id, n.disciplina_id, MAX(n.valor), "
            "       CASE WHEN MAX(n.valor) >= 6 THEN 'aprovado' ELSE 'reprovado' END, "
            "       COALESCE(bool_or(d.eh_extra_grade), false), now() "
            "FROM notas n JOIN disciplinas d ON d.id = n.disciplina_id "
            "GROUP BY n.aluno_id, n.disciplina_id HAVING bool_or(n.legacy_table = 'quiz') "
            "ON CONFLICT (aluno_id, disciplina_id) DO UPDATE SET nota_final = EXCLUDED.nota_final, "
            "    status = EXCLUDED.status, atualizado_em = now() "
            "WHERE h.nota_final IS DISTINCT FROM EXCLUDED.nota_final")
        self.resultado["historico_unificado"] = {"lidos": self.d.rowcount, "inseridos": self.d.rowcount}
        self.log(f"historico_unificado: {self.d.rowcount} registro(s) recalculado(s).")


def executar(origem_dsn: str, destino_dsn: str, parametros: Dict[str, Any],
             log: Callable[..., None] = lambda _m, _nivel="info": None,
             prefixo_matricula: str = PREFIXO_PADRAO) -> Dict[str, Dict[str, int]]:
    """Copia o que os parâmetros pedem, numa transação no destino. Devolve {tabela: {lidos, inseridos}}.

    ``prefixo_matricula``: prefixo da marca do cliente (``marca.prefixo_codigos``) usado nas matrículas.
    """
    if not _RE_PREFIXO.fullmatch(prefixo_matricula or ""):
        raise ErroCarga(f"Prefixo de matrícula inválido: {prefixo_matricula!r} (2 a 4 letras maiúsculas).")
    p = normalizar(parametros)
    if not tem_carga(p):
        return {}
    with closing(_conectar_origem(origem_dsn)) as origem, closing(psycopg2.connect(destino_dsn)) as destino:
        copia = _Copia(origem, destino, log, prefixo_matricula)
        try:
            if p["polo"]["ativo"]:
                copia.polo(p["polo"]["polo_id"])
            if p["cursos"]["ativo"]:
                copia.cursos(p["cursos"]["curso_ids"])
            copia.notas()
            destino.commit()
        except psycopg2.Error as exc:
            destino.rollback()
            raise ErroCarga(f"Falha ao gravar a carga inicial: {str(exc).strip()}") from exc
        except Exception:
            destino.rollback()
            raise
    return {t: copia.resultado[t] for t in ORDEM if t in copia.resultado}
