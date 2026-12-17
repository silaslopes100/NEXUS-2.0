"""Migração 053 (usuario_perfis) num PostgreSQL real: preenchimento a partir dos dados atuais,
reexecução sem duplicar e a regra de perfis exclusivos (aluno, financeiro, logistica).

Requer NEXUS_TEST_POSTGRES_DSN (ver postgres_util.py); sem ele os testes são pulados.
"""
from __future__ import annotations

import uuid
from contextlib import closing

import psycopg2
import pytest
from psycopg2 import errors
from psycopg2.extras import RealDictCursor

from postgres_util import migrar

MIGRACAO = migrar.MIGRACOES / "053_usuario_perfis.sql"


def _id() -> str:
    return str(uuid.uuid4())


@pytest.fixture
def banco(escola_postgres):
    """Conexão com autocommit para um banco já migrado até a 053; a tabela começa vazia."""
    dsn, _ = escola_postgres
    with closing(psycopg2.connect(dsn, cursor_factory=RealDictCursor)) as conn:
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute("DELETE FROM usuario_perfis")
        yield conn


def _perfil(conn, nome: str) -> str:
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM perfis WHERE nome = %s", (nome,))
        return str(cur.fetchone()["id"])


def _usuario(conn, perfil: str, polo=None, escola=None) -> str:
    uid = _id()
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO usuarios (id, nome, email, perfil_id, polo_id, escola_id) VALUES (%s, %s, %s, %s, %s, %s)",
            (uid, perfil, f"{uid}@example.test", _perfil(conn, perfil), polo, escola),
        )
    return uid


def _linhas(conn, usuario: str):
    with conn.cursor() as cur:
        cur.execute(
            "SELECT p.nome AS perfil, up.polo_id::text AS polo, up.escola_id::text AS escola, up.principal "
            "FROM usuario_perfis up JOIN perfis p ON p.id = up.perfil_id WHERE up.usuario_id = %s", (usuario,))
        return {(r["perfil"], r["polo"], r["escola"], r["principal"]) for r in cur.fetchall()}


def _executar_migracao(conn) -> None:
    with conn.cursor() as cur:
        cur.execute(MIGRACAO.read_text(encoding="utf-8"))


def _adicionar(conn, usuario: str, perfil: str, polo=None, escola=None, principal=False) -> None:
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO usuario_perfis (usuario_id, perfil_id, polo_id, escola_id, principal) VALUES (%s, %s, %s, %s, %s)",
            (usuario, _perfil(conn, perfil), polo, escola, principal),
        )


def test_preenche_a_partir_dos_dados_atuais_e_pode_rodar_de_novo(banco):
    polo_a, polo_b, escola_a, escola_b = _id(), _id(), _id(), _id()
    with banco.cursor() as cur:
        cur.execute("INSERT INTO polos (id, nome) VALUES (%s, 'Polo A'), (%s, 'Polo B')", (polo_a, polo_b))
        cur.execute("INSERT INTO escolas (id, nome, polo_id) VALUES (%s, 'Escola A', %s), (%s, 'Escola B', %s)",
                    (escola_a, polo_a, escola_b, polo_b))
    coord = _usuario(banco, "polo", polo=polo_a)
    sec = _usuario(banco, "escola", polo=polo_a, escola=escola_a)
    sec_inativa = _usuario(banco, "escola", polo=polo_a, escola=escola_a)
    aluno = _usuario(banco, "aluno")
    with banco.cursor() as cur:
        cur.execute("INSERT INTO usuario_escolas (usuario_id, escola_id) VALUES (%s, %s)", (coord, escola_b))
        cur.execute("INSERT INTO professores (usuario_id, status) VALUES (%s, 'ativo'), (%s, 'inativo')", (coord, sec_inativa))

    _executar_migracao(banco)
    _executar_migracao(banco)  # idempotente: a segunda execução não duplica nem acusa falsa combinação

    assert _linhas(banco, coord) == {
        ("polo", polo_a, None, True),
        ("escola", polo_b, escola_b, False),  # a escola extra vira papel de escola, com o polo dela
        ("professor", None, None, False),
    }
    assert _linhas(banco, sec) == {("escola", polo_a, escola_a, True)}
    assert _linhas(banco, sec_inativa) == {("escola", polo_a, escola_a, True)}  # cadastro docente inativo não conta
    assert _linhas(banco, aluno) == {("aluno", None, None, True)}


@pytest.mark.parametrize("exclusivo", ["aluno", "financeiro", "logistica"])
def test_perfil_exclusivo_nao_entra_em_quem_ja_tem_outro_perfil(banco, exclusivo):
    usuario = _usuario(banco, "polo")
    _adicionar(banco, usuario, "polo", principal=True)
    with pytest.raises(errors.CheckViolation):
        _adicionar(banco, usuario, exclusivo)


@pytest.mark.parametrize("exclusivo", ["aluno", "financeiro", "logistica"])
def test_quem_tem_perfil_exclusivo_nao_recebe_outro(banco, exclusivo):
    usuario = _usuario(banco, exclusivo)
    _adicionar(banco, usuario, exclusivo, principal=True)
    with pytest.raises(errors.CheckViolation):
        _adicionar(banco, usuario, "professor")


def test_admin_polo_escola_e_professor_se_combinam(banco):
    usuario = _usuario(banco, "admin")
    for perfil, principal in [("admin", True), ("polo", False), ("escola", False), ("professor", False)]:
        _adicionar(banco, usuario, perfil, principal=principal)
    assert {p for p, *_ in _linhas(banco, usuario)} == {"admin", "polo", "escola", "professor"}


def test_so_um_principal_por_usuario(banco):
    usuario = _usuario(banco, "polo")
    _adicionar(banco, usuario, "polo", principal=True)
    with pytest.raises(errors.UniqueViolation):
        _adicionar(banco, usuario, "professor", principal=True)


def test_mesmo_papel_com_o_mesmo_escopo_nao_se_repete_nem_com_escopo_nulo(banco):
    usuario = _usuario(banco, "polo")
    _adicionar(banco, usuario, "professor")
    with pytest.raises(errors.UniqueViolation):
        _adicionar(banco, usuario, "professor")


def test_repositorio_de_auth_devolve_os_papeis_com_o_principal_primeiro(banco):
    from app.modules.auth.repository import PostgresAuthRepository

    usuario = _usuario(banco, "polo")
    _adicionar(banco, usuario, "professor")
    _adicionar(banco, usuario, "polo", principal=True)

    linhas = PostgresAuthRepository().get_usuario_perfis(usuario)
    assert [(l["perfil_nome"], l["principal"]) for l in linhas] == [("polo", True), ("professor", False)]
    assert all(isinstance(l["perfil_id"], str) for l in linhas)


def test_repositorio_de_auth_sem_a_tabela_devolve_vazio(banco):
    """Código publicado antes da migração 053: a API segue de pé, sem papéis."""
    from app.modules.auth.repository import PostgresAuthRepository

    with banco.cursor() as cur:
        cur.execute("DROP TABLE usuario_perfis CASCADE")
    assert PostgresAuthRepository().get_usuario_perfis(_id()) == []
