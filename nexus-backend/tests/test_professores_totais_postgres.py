"""Totais do professor e turmas/alunos do professor num PostgreSQL real, sobre o esquema de uma escola
nova (db/base.sql), com as funções e triggers que valem hoje.

Modelo: em ``professor_disciplinas``, ``turma_id IS NULL`` é a disciplina do cadastro do professor
(entra em horas_totais/quantidade_aulas); com turma é a alocação numa turma (não entra nos totais).

Usa a fixture ``escola_postgres`` (tests/conftest.py), que pula sem NEXUS_TEST_POSTGRES_DSN.
"""
from __future__ import annotations

import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date
from threading import Event

import psycopg2

from app.modules.professores.repository import PostgresProfessoresRepository


def _novo_id() -> str:
    return str(uuid.uuid4())


def _professor(cur, nome: str) -> str:
    usuario, professor = _novo_id(), _novo_id()
    cur.execute("INSERT INTO usuarios (id, nome, email) VALUES (%s, %s, %s)", (usuario, nome, f"{usuario}@example.test"))
    cur.execute("INSERT INTO professores (id, usuario_id) VALUES (%s, %s)", (professor, usuario))
    return professor


def _disciplina(cur, carga, aulas) -> str:
    did = _novo_id()
    cur.execute(
        "INSERT INTO disciplinas (id, nome, sku, carga_horaria, qtd_aulas_prevista) VALUES (%s, %s, %s, %s, %s)",
        (did, f"Disciplina {did[:6]}", f"SKU-{did[:8]}", carga, aulas),
    )
    return did


def _vincular(cur, professor, disciplina, turma=None, ativo=True) -> str:
    vid = _novo_id()
    cur.execute(
        "INSERT INTO professor_disciplinas (id, professor_id, disciplina_id, turma_id, ativo) VALUES (%s, %s, %s, %s, %s)",
        (vid, professor, disciplina, turma, ativo),
    )
    return vid


def _totais(cur, professor):
    cur.execute("SELECT horas_totais, quantidade_aulas FROM professores WHERE id = %s", (professor,))
    return cur.fetchone()


def test_totais_do_professor_acompanham_o_cadastro(escola_postgres):
    dsn, _ = escola_postgres
    with closing(psycopg2.connect(dsn)) as conn:
        conn.autocommit = True
        cur = conn.cursor()
        professor, outro = _professor(cur, "Ana"), _professor(cur, "Bruno")
        primeira, segunda = _disciplina(cur, 40, 10), _disciplina(cur, None, 5)

        _vincular(cur, professor, primeira)
        assert _totais(cur, professor) == (40, 10)
        assert _totais(cur, outro) == (0, 0)

        _vincular(cur, professor, segunda)  # carga nula soma só as aulas
        assert _totais(cur, professor) == (40, 15)

        cur.execute("UPDATE disciplinas SET carga_horaria = 60, qtd_aulas_prevista = 12 WHERE id = %s", (primeira,))
        assert _totais(cur, professor) == (60, 17)

        # Totais são sempre calculados: gravar à mão não tem efeito.
        cur.execute("UPDATE professores SET horas_totais = 999, quantidade_aulas = 999 WHERE id = %s", (professor,))
        assert _totais(cur, professor) == (60, 17)

        cur.execute(
            "UPDATE professor_disciplinas SET professor_id = %s "
            "WHERE professor_id = %s AND disciplina_id = %s AND turma_id IS NULL",
            (outro, professor, primeira),
        )
        assert _totais(cur, professor) == (0, 5)
        assert _totais(cur, outro) == (60, 12)

        # Alocação numa turma não entra nos totais.
        cur.execute("INSERT INTO turmas (id, nome) VALUES (%s, 'Turma X') RETURNING id", (_novo_id(),))
        _vincular(cur, outro, primeira, turma=cur.fetchone()[0])
        assert _totais(cur, outro) == (60, 12)

        cur.execute("DELETE FROM professor_disciplinas WHERE professor_id = %s AND turma_id IS NULL", (outro,))
        assert _totais(cur, outro) == (0, 0)


def test_disciplinas_e_turmas_do_professor(escola_postgres):
    dsn, _ = escola_postgres
    with closing(psycopg2.connect(dsn)) as conn:
        conn.autocommit = True
        cur = conn.cursor()
        professor = _professor(cur, "Carla")
        d1, d2, sem_cadastro = _disciplina(cur, 40, 10), _disciplina(cur, 20, 4), _disciplina(cur, 10, 2)
        _vincular(cur, professor, d1)
        _vincular(cur, professor, d2)

        polo, outro_polo, escola = _novo_id(), _novo_id(), _novo_id()
        cur.execute("INSERT INTO polos (id, nome) VALUES (%s, 'Polo Centro'), (%s, 'Polo Norte')", (polo, outro_polo))
        cur.execute("INSERT INTO escolas (id, nome, polo_id) VALUES (%s, 'Escola Sol', %s)", (escola, polo))
        turma, turma_fora, turma_inativa, turma_sem_cadastro = (_novo_id() for _ in range(4))
        cur.execute(
            "INSERT INTO turmas (id, nome, polo_id, escola_id) VALUES "
            "(%s, 'Turma A', %s, %s), (%s, 'Turma B', %s, NULL), (%s, 'Turma C', %s, NULL), (%s, 'Turma D', %s, NULL)",
            (turma, polo, escola, turma_fora, outro_polo, turma_inativa, polo, turma_sem_cadastro, polo),
        )
        usuario, aluno = _novo_id(), _novo_id()
        cur.execute("INSERT INTO usuarios (id, nome, sobrenome, email) VALUES (%s, 'Maria', 'Silva', 'maria@example.test')", (usuario,))
        cur.execute("INSERT INTO alunos (id, usuario_id, numero_matricula) VALUES (%s, %s, 'NX-2026-0000001')", (aluno, usuario))
        cur.execute("INSERT INTO turma_alunos (turma_id, aluno_id, status) VALUES (%s, %s, 'ativo')", (turma, aluno))

        alocacao = _vincular(cur, professor, d1, turma=turma)
        _vincular(cur, professor, d2, turma=turma)
        _vincular(cur, professor, d1, turma=turma_fora)
        _vincular(cur, professor, d1, turma=turma_inativa, ativo=False)  # alocação inativa: fora
        _vincular(cur, professor, sem_cadastro, turma=turma_sem_cadastro)  # sem a disciplina no cadastro: fora

        cur.execute(
            "INSERT INTO presencas (aluno_id, professor_disciplina_id, numero_aula, data_aula, presente) VALUES "
            "(%s, %s, 3, %s, true), (%s, %s, 4, %s, false)",
            (aluno, alocacao, date(2026, 3, 10), aluno, alocacao, date(2026, 3, 17)),
        )

    repo = PostgresProfessoresRepository()
    assert {d["id"] for d in repo.list_disciplinas_cadastro(professor)} == {d1, d2}

    do_polo = repo.list_turmas_alunos(professor, polo, None)
    assert len(do_polo) == 1
    linha = do_polo[0]
    assert (linha["turma_id"], linha["aluno_id"], linha["aluno_nome"]) == (turma, aluno, "Maria Silva")
    # Última aula em que o aluno esteve PRESENTE (a falta posterior não conta).
    assert (linha["ultima_presenca_data"], linha["ultima_presenca_numero"]) == (date(2026, 3, 10), 3)

    todas = repo.list_turmas_alunos(professor, None, None)
    assert {r["turma_id"] for r in todas} == {turma, turma_fora}


def test_vinculos_simultaneos_do_mesmo_professor_nao_perdem_totais(escola_postgres):
    dsn, _ = escola_postgres
    with closing(psycopg2.connect(dsn)) as conn:
        conn.autocommit = True
        cur = conn.cursor()
        professor = _professor(cur, "Davi")
        d1, d2 = _disciplina(cur, 20, 2), _disciplina(cur, 30, 3)

        primeira, segunda = psycopg2.connect(dsn), psycopg2.connect(dsn)
        try:
            with primeira.cursor() as c:
                _vincular(c, professor, d1)  # transação aberta: segura a linha do professor
            iniciou = Event()

            def inserir_segundo():
                with segunda.cursor() as c:
                    iniciou.set()
                    _vincular(c, professor, d2)
                segunda.commit()

            with ThreadPoolExecutor(max_workers=1) as executor:
                futuro = executor.submit(inserir_segundo)
                assert iniciou.wait(5)
                bloqueado, limite = False, time.monotonic() + 5
                try:
                    while time.monotonic() < limite and not bloqueado:
                        cur.execute("SELECT cardinality(pg_blocking_pids(%s)) > 0", (segunda.get_backend_pid(),))
                        bloqueado = cur.fetchone()[0]
                        if not bloqueado:
                            time.sleep(0.02)
                finally:
                    primeira.commit()
                futuro.result(timeout=10)
            assert bloqueado, "o segundo vínculo deveria esperar o primeiro confirmar"
        finally:
            primeira.close()
            segunda.close()
        assert _totais(cur, professor) == (50, 5)
