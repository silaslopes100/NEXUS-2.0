"""Carga inicial (rollout por polo): regras dos parâmetros e cópia entre dois bancos NEXUS.

A cópia real requer NEXUS_TEST_POSTGRES_DSN (cria dois bancos temporários: origem e destino); pula sem ele.
"""
from __future__ import annotations

import uuid
from contextlib import closing

import psycopg2
import pytest

from console import carga, nexus_db
from conftest import DSN_ADMIN


# ------------------------------------------------------------------ regras (sem banco)


def test_grupo_marcado_leva_todas_as_tabelas_relacionadas():
    p = carga.normalizar({"polo": {"ativo": True, "polo_id": "x", "tabelas": ["polos"]},
                          "cursos": {"ativo": True, "curso_ids": ["a", "a", "b"], "tabelas": []}})
    assert p["polo"]["tabelas"] == ["polos", "escolas", "usuarios", "perfis", "alunos", "professores",
                                    "notas", "historico_unificado"]
    assert p["cursos"]["tabelas"] == ["cursos", "disciplinas", "avaliacoes", "avaliacao_questoes", "avaliacao_alternativas",
                                      "disciplina_conteudos", "ava_disciplina_config", "ava_capitulos", "ava_aulas",
                                      "ava_aula_itens", "produtos", "calendarios_academicos"]
    assert p["cursos"]["curso_ids"] == ["a", "b"]


def test_grupo_desmarcado_nao_leva_nada():
    p = carga.normalizar({"polo": {"ativo": False, "polo_id": "x"}, "cursos": {"ativo": False, "curso_ids": ["a"]}})
    assert p == carga.vazio()
    assert not carga.tem_carga(p)


def test_selecao_incompleta_e_recusada():
    with pytest.raises(carga.ErroCarga, match="polo"):
        carga.validar_selecao("", carga.normalizar({"polo": {"ativo": True}}))
    with pytest.raises(carga.ErroCarga, match="curso"):
        carga.validar_selecao("", carga.normalizar({"cursos": {"ativo": True, "curso_ids": []}}))


def test_sem_origem_configurada():
    with pytest.raises(carga.ErroCarga, match="CONSOLE_NEXUS_ORIGEM_DSN"):
        carga.listar_polos("")


# ------------------------------------------------------------------ cópia (dois bancos reais)


@pytest.fixture
def bancos():
    if not DSN_ADMIN:
        pytest.skip("NEXUS_TEST_POSTGRES_DSN não configurado para banco de teste isolado")
    base, _, _ = DSN_ADMIN.rpartition("/")
    nomes = [f"carga_{q}_{uuid.uuid4().hex[:8]}" for q in ("origem", "destino")]
    with closing(psycopg2.connect(DSN_ADMIN)) as adm:
        adm.autocommit = True
        with adm.cursor() as cur:
            for n in nomes:
                cur.execute(f"CREATE DATABASE {n}")
    dsns = [f"{base}/{n}" for n in nomes]
    migrar = nexus_db.migrar()
    for dsn, email in zip(dsns, ("adm@origem.dev", "adm@destino.dev")):
        migrar.criar_banco_novo(dsn, "Admin", email, "", lambda _m: None)
    yield dsns
    with closing(psycopg2.connect(DSN_ADMIN)) as adm:
        adm.autocommit = True
        with adm.cursor() as cur:
            for n in nomes:
                cur.execute(f"DROP DATABASE IF EXISTS {n} WITH (FORCE)")


def _exec(dsn, sql, params=None, um=False):
    with closing(psycopg2.connect(dsn)) as conn, conn.cursor() as cur:
        cur.execute(sql, params)
        linhas = cur.fetchall() if cur.description else None
        conn.commit()
    return (linhas[0][0] if linhas else None) if um else linhas


def _povoar_origem(dsn):
    perfil = lambda nome: _exec(dsn, "SELECT id FROM perfis WHERE nome = %s", (nome,), um=True)  # noqa: E731
    polo = _exec(dsn, "INSERT INTO polos (nome, cidade, uf) VALUES ('Polo Norte', 'Manaus', 'AM') RETURNING id", um=True)
    outro = _exec(dsn, "INSERT INTO polos (nome) VALUES ('Polo Sul') RETURNING id", um=True)
    esc1 = _exec(dsn, "INSERT INTO escolas (nome, polo_id) VALUES ('Escola A', %s) RETURNING id", (polo,), um=True)
    esc_outra = _exec(dsn, "INSERT INTO escolas (nome, polo_id) VALUES ('Escola Z', %s) RETURNING id", (outro,), um=True)
    coord = _exec(dsn, "INSERT INTO usuarios (nome, email, perfil_id, polo_id) VALUES ('Coord', 'coord@x.dev', %s, %s) RETURNING id",
                  (perfil("polo"), polo), um=True)
    sec = _exec(dsn, "INSERT INTO usuarios (nome, email, perfil_id, escola_id) VALUES ('Sec', 'sec@x.dev', %s, %s) RETURNING id",
                (perfil("escola"), esc1), um=True)
    aluno = _exec(dsn, "INSERT INTO usuarios (nome, email, perfil_id, polo_id, escola_id) "
                       "VALUES ('Aluno', 'aluno@x.dev', %s, %s, %s) RETURNING id", (perfil("aluno"), polo, esc1), um=True)
    aluno2 = _exec(dsn, "INSERT INTO usuarios (nome, email, perfil_id, polo_id) VALUES ('Aluna', 'aluna@x.dev', %s, %s) "
                        "RETURNING id", (perfil("aluno"), polo), um=True)
    _exec(dsn, "INSERT INTO alunos (usuario_id, polo_id, escola_id, numero_matricula) VALUES (%s, %s, %s, 'NX-2024-0000050')",
          (aluno, polo, esc1))
    _exec(dsn, "INSERT INTO alunos (usuario_id, polo_id, numero_matricula) VALUES (%s, %s, 'NX-2023-0000007')", (aluno2, polo))
    _exec(dsn, "INSERT INTO professores (usuario_id, polo_id, escola_id) VALUES (%s, %s, %s)", (coord, polo, esc1))
    # Mesmo e-mail do admin do destino: é ignorado (UNIQUE), sem derrubar a carga, e o cadastro dele também.
    repetido = _exec(dsn, "INSERT INTO usuarios (nome, email, polo_id) VALUES ('Repetido', 'adm@destino.dev', %s) RETURNING id",
                     (polo,), um=True)
    _exec(dsn, "INSERT INTO alunos (usuario_id, polo_id, numero_matricula) VALUES (%s, %s, 'NX-2024-0000099')", (repetido, polo))
    _exec(dsn, "INSERT INTO usuarios (nome, email, polo_id, escola_id) VALUES ('Fora', 'fora@x.dev', %s, %s)", (outro, esc_outra))
    _exec(dsn, "UPDATE polos SET coordenador_usuario_id = %s WHERE id = %s", (coord, polo))
    _exec(dsn, "UPDATE escolas SET secretario_usuario_id = %s WHERE id = %s", (sec, esc1))

    cal = _exec(dsn, "INSERT INTO calendarios_academicos (nome, data_inicio, data_fim, dias_semana) "
                     "VALUES ('2027', '2027-02-01', '2027-12-15', '{1,2,3,4,5}') RETURNING id", um=True)
    curso = _exec(dsn, "INSERT INTO cursos (nome, calendario_id) VALUES ('Teologia', %s) RETURNING id", (cal,), um=True)
    outro_curso = _exec(dsn, "INSERT INTO cursos (nome) VALUES ('Música') RETURNING id", um=True)
    for i in range(3):
        _exec(dsn, "INSERT INTO disciplinas (curso_id, nome, sku) VALUES (%s, %s, %s)", (curso, f"Disc {i}", f"SKU-T{i}"))
    harmonia = _exec(dsn, "INSERT INTO disciplinas (curso_id, nome, sku) VALUES (%s, 'Harmonia', 'SKU-M1') RETURNING id",
                     (outro_curso,), um=True)
    disc0 = _exec(dsn, "SELECT id FROM disciplinas WHERE sku = 'SKU-T0'", um=True)
    # Avaliação com 2 questões e 3 alternativas, criada pelo coordenador (que vai junto com o polo).
    aval = _exec(dsn, "INSERT INTO avaliacoes (disciplina_id, titulo, criado_por) VALUES (%s, 'Prova 1', %s) RETURNING id",
                 (disc0, coord), um=True)
    q1 = _exec(dsn, "INSERT INTO avaliacao_questoes (avaliacao_id, enunciado) VALUES (%s, 'Q1') RETURNING id", (aval,), um=True)
    _exec(dsn, "INSERT INTO avaliacao_questoes (avaliacao_id, enunciado, ordem) VALUES (%s, 'Q2', 1)", (aval,))
    _exec(dsn, "INSERT INTO avaliacao_alternativas (questao_id, texto, correta) VALUES (%s, 'A', true), (%s, 'B', false), "
               "(%s, 'C', false)", (q1, q1, q1))
    # Conteúdo da disciplina: material com arquivo, configuração e AVA (capítulo > aula ligada à prova > itens), kit.
    _exec(dsn, "INSERT INTO disciplina_conteudos (disciplina_id, titulo, arquivo_storage_key) "
               "VALUES (%s, 'Apostila', 'academic_materials/' || md5('a') || '.pdf')", (disc0,))
    _exec(dsn, "INSERT INTO ava_disciplina_config (disciplina_id, sequencial) VALUES (%s, true)", (disc0,))
    cap = _exec(dsn, "INSERT INTO ava_capitulos (disciplina_id, titulo) VALUES (%s, 'Cap 1') RETURNING id", (disc0,), um=True)
    aula = _exec(dsn, "INSERT INTO ava_aulas (capitulo_id, titulo, avaliacao_id) VALUES (%s, 'Aula 1', %s) RETURNING id",
                 (cap, aval), um=True)
    _exec(dsn, "INSERT INTO ava_aula_itens (aula_id, tipo, titulo) VALUES (%s, 'texto', 'Leitura')", (aula,))
    _exec(dsn, "INSERT INTO produtos (tipo, sku, nome, disciplina_id) VALUES ('kit', 'SKU-T0', 'Kit Disc 0', %s) "
               "ON CONFLICT DO NOTHING", (disc0,))
    # Avaliação de disciplina de outro curso: não vem.
    _exec(dsn, "INSERT INTO avaliacoes (disciplina_id, titulo) VALUES (%s, 'Prova M')", (harmonia,))
    # Notas: a do legado vem; a de disciplina fora da carga e a de prova feita na base atual, não.
    aluno_id = _exec(dsn, "SELECT id FROM alunos WHERE usuario_id = %s", (aluno,), um=True)
    _exec(dsn, "INSERT INTO notas (aluno_id, disciplina_id, valor, legacy_table, legacy_id) "
               "VALUES (%s, %s, 8, 'quiz', 1), (%s, %s, 9, 'quiz', 2), (%s, %s, 10, NULL, NULL)",
          (aluno_id, disc0, aluno_id, harmonia, aluno_id, disc0))
    return {"polo": str(polo), "curso": str(curso), "coord": str(coord), "sec": str(sec), "escola": str(esc1)}


def test_copia_polo_e_cursos_com_as_tabelas_relacionadas(bancos):
    origem, destino = bancos
    ids = _povoar_origem(origem)
    parametros = {"polo": {"ativo": True, "polo_id": ids["polo"]}, "cursos": {"ativo": True, "curso_ids": [ids["curso"]]}}

    mensagens = []
    resultado = carga.executar(origem, destino, parametros, prefixo_matricula="AU",
                               log=lambda m, nivel="info": mensagens.append(m))

    assert resultado["polos"]["inseridos"] == 1
    assert resultado["escolas"]["inseridos"] == 1
    assert resultado["usuarios"] == {"lidos": 5, "inseridos": 4}  # o e-mail repetido é ignorado
    assert resultado["alunos"]["inseridos"] == 2 and resultado["professores"]["inseridos"] == 1
    assert resultado["cursos"]["inseridos"] == 1 and resultado["disciplinas"]["inseridos"] == 3
    assert resultado["calendarios_academicos"]["inseridos"] == 1

    assert _exec(destino, "SELECT id::text, coordenador_usuario_id::text FROM polos") == [(ids["polo"], ids["coord"])]
    assert _exec(destino, "SELECT secretario_usuario_id::text FROM escolas", um=True) == ids["sec"]
    emails = {r[0] for r in _exec(destino, "SELECT email FROM usuarios")}
    assert emails == {"adm@destino.dev", "coord@x.dev", "sec@x.dev", "aluno@x.dev", "aluna@x.dev"}
    # Matrículas renumeradas no padrão do cliente, na ordem das antigas; o número antigo não fica.
    ano = _exec(destino, "SELECT to_char(now(), 'YYYY')", um=True)
    matriculas = _exec(destino, "SELECT u.email, a.numero_matricula FROM alunos a JOIN usuarios u ON u.id = a.usuario_id "
                                "ORDER BY a.numero_matricula")
    assert matriculas == [("aluna@x.dev", f"AU-{ano}-0000001"), ("aluno@x.dev", f"AU-{ano}-0000002")]
    # Perfil casado pelo nome com o perfil do banco novo.
    assert _exec(destino, "SELECT p.nome FROM usuarios u JOIN perfis p ON p.id = u.perfil_id WHERE u.email = 'aluno@x.dev'",
                 um=True) == "aluno"
    assert _exec(destino, "SELECT count(*) FROM disciplinas", um=True) == 3
    assert (resultado["avaliacoes"]["inseridos"], resultado["avaliacao_questoes"]["inseridos"],
            resultado["avaliacao_alternativas"]["inseridos"]) == (1, 2, 3)
    assert _exec(destino, "SELECT titulo, criado_por::text FROM avaliacoes") == [("Prova 1", ids["coord"])]
    for tabela in ("disciplina_conteudos", "ava_disciplina_config", "ava_capitulos", "ava_aulas", "ava_aula_itens"):
        assert resultado[tabela]["inseridos"] == 1, tabela
    assert _exec(destino, "SELECT count(*) FROM produtos WHERE sku = 'SKU-T0'", um=True) == 1
    assert _exec(destino, "SELECT a.titulo FROM ava_aulas au JOIN avaliacoes a ON a.id = au.avaliacao_id", um=True) == "Prova 1"
    assert any("1 material" in m for m in mensagens)  # o arquivo da apostila vai no passo de arquivos

    assert resultado["notas"] == {"lidos": 1, "inseridos": 1}
    assert _exec(destino, "SELECT d.sku, h.nota_final::int, h.status FROM historico_unificado h "
                          "JOIN disciplinas d ON d.id = h.disciplina_id") == [("SKU-T0", 8, "aprovado")]

    # Repetir não duplica nada.
    de_novo = carga.executar(origem, destino, parametros, prefixo_matricula="AU")
    assert sum(r["inseridos"] for r in de_novo.values()) == 0
    # ... nem gasta números da sequência: a próxima matrícula da instalação continua de onde parou.
    assert _exec(destino, "SELECT nextval('seq_matricula_aluno')", um=True) == 3


def test_prefixo_invalido_e_recusado():
    with pytest.raises(carga.ErroCarga, match="Prefixo"):
        carga.executar("x", "y", {"polo": {"ativo": True, "polo_id": "p"}}, prefixo_matricula="a'--")


def test_passos_da_carga_e_dos_arquivos():
    from console import jobs

    assert jobs.PASSOS["carga"] == ["carga", "arquivos"]
    assert set(jobs._PASSOS_FN["carga"]) == {"carga", "arquivos"}
    prov = jobs.PASSOS["provisionamento"]
    # Carga logo após o esquema; arquivos só depois que o operador criou os stores do Blob.
    assert prov.index("carga") == prov.index("esquema") + 1
    assert prov.index("arquivos") == prov.index("blob") + 1


def test_fila_de_arquivos(bancos):
    from console import arquivos_carga

    origem, destino = bancos
    ids = _povoar_origem(origem)
    carga.executar(origem, destino, {"cursos": {"ativo": True, "curso_ids": [ids["curso"]]}}, prefixo_matricula="AU")
    host_dest = "destino.public.blob.vercel-storage.com"
    aula = _exec(destino, "SELECT id FROM ava_aulas", um=True)
    _exec(destino, "INSERT INTO ava_aula_itens (aula_id, tipo, arquivo_pathname, url) VALUES "
                   "(%s, 'arquivo', 'ava/' || md5('x') || '.pdf', 'https://antigo.public.blob.vercel-storage.com/ava/' || md5('x') || '.pdf'), "
                   "(%s, 'arquivo', 'ava/' || md5('y') || '.pdf', 'https://' || %s || '/ava/' || md5('y') || '.pdf')",
          (aula, aula, host_dest))
    # Material enviado direto na instalação nova (não existe na origem): não entra.
    disc = _exec(destino, "SELECT disciplina_id FROM disciplina_conteudos", um=True)
    _exec(destino, "INSERT INTO disciplina_conteudos (disciplina_id, titulo, arquivo_storage_key) "
                   "VALUES (%s, 'Novo', 'academic_materials/' || md5('n') || '.pdf')", (disc,))

    fila = arquivos_carga.montar_fila(origem, destino, host_dest)
    assert [(f["tipo"], f["pathname"].split("/")[0]) for f in fila] == [("material", "academic_materials"), ("anexo", "ava")]
    assert fila[1]["url"].startswith("https://antigo.")  # o que já aponta para o destino não entra
