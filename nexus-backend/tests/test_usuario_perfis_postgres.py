"""Migrações 053 e 054 (usuario_perfis) num PostgreSQL real: regra dos exclusivos, índices, sincronia com o
legado por gatilhos (usuarios, usuario_escolas, professores) e o repositório de autenticação.

Requer NEXUS_TEST_POSTGRES_DSN (ver postgres_util.py); sem ele os testes são pulados.
"""
from __future__ import annotations

import uuid
from contextlib import closing, contextmanager

import psycopg2
import pytest
from psycopg2 import errors
from psycopg2.extras import RealDictCursor

from postgres_util import migrar

SINCRONIA = migrar.MIGRACOES / "054_usuario_perfis_sincronia.sql"


def _id() -> str:
    return str(uuid.uuid4())


@pytest.fixture
def banco(escola_postgres):
    """Conexão com autocommit para um banco já migrado; a tabela usuario_perfis começa vazia."""
    dsn, _ = escola_postgres
    with closing(psycopg2.connect(dsn, cursor_factory=RealDictCursor)) as conn:
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute("DELETE FROM usuario_perfis")
        yield conn


@contextmanager
def _sem_gatilhos(conn):
    """Insere dados como o legado fazia, antes dos gatilhos (para testar o preenchimento da migração)."""
    with conn.cursor() as cur:
        cur.execute("SET session_replication_role = replica")
    try:
        yield
    finally:
        with conn.cursor() as cur:
            cur.execute("SET session_replication_role = DEFAULT")


def _perfil(conn, nome: str) -> str:
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM perfis WHERE nome = %s", (nome,))
        return str(cur.fetchone()["id"])


def _unidades(conn):
    polo_a, polo_b, escola_a, escola_b = _id(), _id(), _id(), _id()
    with conn.cursor() as cur:
        cur.execute("INSERT INTO polos (id, nome) VALUES (%s, 'Polo A'), (%s, 'Polo B')", (polo_a, polo_b))
        cur.execute("INSERT INTO escolas (id, nome, polo_id) VALUES (%s, 'Escola A', %s), (%s, 'Escola B', %s)",
                    (escola_a, polo_a, escola_b, polo_b))
    return polo_a, polo_b, escola_a, escola_b


def _usuario(conn, perfil: str, polo=None, escola=None) -> str:
    uid = _id()
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO usuarios (id, nome, email, perfil_id, polo_id, escola_id) VALUES (%s, %s, %s, %s, %s, %s)",
            (uid, perfil, f"{uid}@example.test", _perfil(conn, perfil), polo, escola),
        )
    return uid


def _linhas(conn, usuario: str):
    """{(perfil, polo, escola, principal, origem)} do usuário."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT p.nome AS perfil, up.polo_id::text AS polo, up.escola_id::text AS escola, up.principal, up.origem "
            "FROM usuario_perfis up JOIN perfis p ON p.id = up.perfil_id WHERE up.usuario_id = %s", (usuario,))
        return {(r["perfil"], r["polo"], r["escola"], r["principal"], r["origem"]) for r in cur.fetchall()}


def _sql(conn, sql: str, params=()) -> None:
    with conn.cursor() as cur:
        cur.execute(sql, params)


def _adicionar(conn, usuario: str, perfil: str, polo=None, escola=None, principal=False) -> None:
    _sql(conn, "INSERT INTO usuario_perfis (usuario_id, perfil_id, polo_id, escola_id, principal) VALUES (%s, %s, %s, %s, %s)",
         (usuario, _perfil(conn, perfil), polo, escola, principal))


# --- 053: regra dos exclusivos e índices ------------------------------------------------------------

@pytest.mark.parametrize("exclusivo", ["aluno", "financeiro", "logistica"])
def test_perfil_exclusivo_nao_entra_em_quem_ja_tem_outro_perfil(banco, exclusivo):
    usuario = _usuario(banco, "polo")  # o gatilho da 054 já criou a linha principal
    with pytest.raises(errors.CheckViolation):
        _adicionar(banco, usuario, exclusivo)


@pytest.mark.parametrize("exclusivo", ["aluno", "financeiro", "logistica"])
def test_quem_tem_perfil_exclusivo_nao_recebe_outro(banco, exclusivo):
    usuario = _usuario(banco, exclusivo)
    with pytest.raises(errors.CheckViolation):
        _adicionar(banco, usuario, "professor")


def test_admin_polo_escola_e_professor_se_combinam(banco):
    usuario = _usuario(banco, "admin")
    for perfil in ("polo", "escola", "professor"):
        _adicionar(banco, usuario, perfil)
    assert {p for p, *_ in _linhas(banco, usuario)} == {"admin", "polo", "escola", "professor"}


def test_so_um_principal_por_usuario(banco):
    usuario = _usuario(banco, "polo")
    with pytest.raises(errors.UniqueViolation):
        _adicionar(banco, usuario, "professor", principal=True)


def test_mesmo_papel_com_o_mesmo_escopo_nao_se_repete_nem_com_escopo_nulo(banco):
    usuario = _usuario(banco, "polo")
    _adicionar(banco, usuario, "professor")
    with pytest.raises(errors.UniqueViolation):
        _adicionar(banco, usuario, "professor")


# --- 054: gatilhos acompanham o legado --------------------------------------------------------------

def test_perfil_polo_e_escola_do_usuario_viram_o_papel_principal(banco):
    polo_a, polo_b, escola_a, _ = _unidades(banco)
    usuario = _usuario(banco, "polo", polo=polo_a)
    assert _linhas(banco, usuario) == {("polo", polo_a, None, True, "legado")}

    _sql(banco, "UPDATE usuarios SET perfil_id = %s, escola_id = %s WHERE id = %s", (_perfil(banco, "escola"), escola_a, usuario))
    assert _linhas(banco, usuario) == {("escola", polo_a, escola_a, True, "legado")}

    _sql(banco, "UPDATE usuarios SET polo_id = %s WHERE id = %s", (polo_b, usuario))
    assert _linhas(banco, usuario) == {("escola", polo_b, escola_a, True, "legado")}


def test_escolas_extras_viram_papel_de_escola_e_saem_junto(banco):
    polo_a, polo_b, _, escola_b = _unidades(banco)
    usuario = _usuario(banco, "polo", polo=polo_a)

    _sql(banco, "INSERT INTO usuario_escolas (usuario_id, escola_id) VALUES (%s, %s)", (usuario, escola_b))
    assert _linhas(banco, usuario) == {("polo", polo_a, None, True, "legado"), ("escola", polo_b, escola_b, False, "legado")}

    _sql(banco, "DELETE FROM usuario_escolas WHERE usuario_id = %s", (usuario,))
    assert _linhas(banco, usuario) == {("polo", polo_a, None, True, "legado")}


@pytest.mark.parametrize("perfil", ["polo", "escola", "admin"])
def test_cadastro_docente_ativo_gera_o_papel_de_professor_e_inativar_remove(banco, perfil):
    usuario = _usuario(banco, perfil)
    _sql(banco, "INSERT INTO professores (usuario_id, status) VALUES (%s, 'ativo')", (usuario,))
    assert ("professor", None, None, False, "legado") in _linhas(banco, usuario)

    _sql(banco, "UPDATE professores SET status = 'inativo' WHERE usuario_id = %s", (usuario,))
    assert {p for p, *_ in _linhas(banco, usuario)} == {perfil}

    _sql(banco, "UPDATE professores SET status = 'ativo' WHERE usuario_id = %s", (usuario,))
    _sql(banco, "DELETE FROM professores WHERE usuario_id = %s", (usuario,))
    assert {p for p, *_ in _linhas(banco, usuario)} == {perfil}


def test_usuario_de_perfil_professor_nao_ganha_linha_duplicada(banco):
    usuario = _usuario(banco, "professor")
    _sql(banco, "INSERT INTO professores (usuario_id, status) VALUES (%s, 'ativo')", (usuario,))
    assert _linhas(banco, usuario) == {("professor", None, None, True, "legado")}


def test_papel_manual_sobrevive_a_troca_entre_perfis_combinaveis(banco):
    polo_a, polo_b, _, _ = _unidades(banco)
    usuario = _usuario(banco, "admin")
    _adicionar(banco, usuario, "polo", polo=polo_b)

    _sql(banco, "UPDATE usuarios SET perfil_id = %s, polo_id = %s WHERE id = %s", (_perfil(banco, "polo"), polo_a, usuario))
    assert _linhas(banco, usuario) == {("polo", polo_a, None, True, "legado"), ("polo", polo_b, None, False, "manual")}


def test_virar_aluno_limpa_papeis_manuais_e_derivados(banco):
    polo_a, _, _, escola_b = _unidades(banco)
    usuario = _usuario(banco, "polo", polo=polo_a)
    _sql(banco, "INSERT INTO usuario_escolas (usuario_id, escola_id) VALUES (%s, %s)", (usuario, escola_b))
    _sql(banco, "INSERT INTO professores (usuario_id, status) VALUES (%s, 'ativo')", (usuario,))
    _adicionar(banco, usuario, "admin")
    assert len(_linhas(banco, usuario)) == 4

    _sql(banco, "UPDATE usuarios SET perfil_id = %s, polo_id = NULL WHERE id = %s", (_perfil(banco, "aluno"), usuario))
    assert _linhas(banco, usuario) == {("aluno", None, None, True, "legado")}


def test_dado_atual_igual_a_papel_manual_assume_a_linha_e_perde_ao_sair(banco):
    polo_a, polo_b, _, escola_b = _unidades(banco)
    usuario = _usuario(banco, "polo", polo=polo_a)
    _adicionar(banco, usuario, "escola", polo=polo_b, escola=escola_b)  # manual

    _sql(banco, "INSERT INTO usuario_escolas (usuario_id, escola_id) VALUES (%s, %s)", (usuario, escola_b))
    assert ("escola", polo_b, escola_b, False, "legado") in _linhas(banco, usuario)

    _sql(banco, "DELETE FROM usuario_escolas WHERE usuario_id = %s", (usuario,))
    assert {p for p, *_ in _linhas(banco, usuario)} == {"polo"}


def test_excluir_usuario_com_extras_e_cadastro_docente_nao_falha(banco):
    polo_a, _, _, escola_b = _unidades(banco)
    usuario = _usuario(banco, "polo", polo=polo_a)
    _sql(banco, "INSERT INTO usuario_escolas (usuario_id, escola_id) VALUES (%s, %s)", (usuario, escola_b))
    _sql(banco, "INSERT INTO professores (usuario_id, status) VALUES (%s, 'ativo')", (usuario,))

    _sql(banco, "DELETE FROM usuarios WHERE id = %s", (usuario,))  # cascata sobre os filhos, cujos gatilhos disparam
    assert _linhas(banco, usuario) == set()


def test_preenchimento_da_migracao_e_a_reexecucao_nao_duplica(banco):
    """Dados gravados antes dos gatilhos (sem linhas em usuario_perfis) são alinhados pela migração."""
    polo_a, polo_b, escola_a, escola_b = _unidades(banco)
    with _sem_gatilhos(banco):
        coord = _usuario(banco, "polo", polo=polo_a)
        sec = _usuario(banco, "escola", polo=polo_a, escola=escola_a)
        sec_inativa = _usuario(banco, "escola", polo=polo_a, escola=escola_a)
        chefe = _usuario(banco, "admin")
        aluno = _usuario(banco, "aluno")
        _sql(banco, "INSERT INTO usuario_escolas (usuario_id, escola_id) VALUES (%s, %s)", (coord, escola_b))
        _sql(banco, "INSERT INTO professores (usuario_id, status) VALUES (%s, 'ativo'), (%s, 'inativo'), (%s, 'ativo')",
             (coord, sec_inativa, chefe))
    assert _linhas(banco, coord) == set()

    for _ in range(2):  # a segunda execução não duplica
        _sql(banco, SINCRONIA.read_text(encoding="utf-8"))

    assert _linhas(banco, coord) == {
        ("polo", polo_a, None, True, "legado"),
        ("escola", polo_b, escola_b, False, "legado"),
        ("professor", None, None, False, "legado"),
    }
    assert _linhas(banco, sec) == {("escola", polo_a, escola_a, True, "legado")}
    assert _linhas(banco, sec_inativa) == {("escola", polo_a, escola_a, True, "legado")}  # docente inativo não conta
    assert _linhas(banco, chefe) == {("admin", None, None, True, "legado"), ("professor", None, None, False, "legado")}
    assert _linhas(banco, aluno) == {("aluno", None, None, True, "legado")}


def test_linhas_da_053_viram_legado_ao_adicionar_a_coluna_origem(banco):
    """Bancos que só tinham a 053: as linhas existentes entram como 'legado' e a coluna passa a assumir 'manual'."""
    usuario = _usuario(banco, "polo")
    _sql(banco, "ALTER TABLE usuario_perfis DROP COLUMN origem")  # estado da 053

    _sql(banco, SINCRONIA.read_text(encoding="utf-8"))

    assert _linhas(banco, usuario) == {("polo", None, None, True, "legado")}
    _adicionar(banco, usuario, "professor")
    assert ("professor", None, None, False, "manual") in _linhas(banco, usuario)


# --- Repositório de autenticação ---------------------------------------------------------------------

def test_repositorio_de_auth_devolve_os_papeis_com_o_principal_primeiro(banco):
    from app.modules.auth.repository import PostgresAuthRepository

    usuario = _usuario(banco, "polo")
    _adicionar(banco, usuario, "professor")

    linhas = PostgresAuthRepository().get_usuario_perfis(usuario)
    assert [(l["perfil_nome"], l["principal"]) for l in linhas] == [("polo", True), ("professor", False)]
    assert all(isinstance(l["perfil_id"], str) for l in linhas)


def test_repositorio_de_auth_traz_o_nome_do_polo_e_da_escola(banco):
    from app.modules.auth.repository import PostgresAuthRepository

    polo_a, _, escola_a, escola_b = _unidades(banco)
    usuario = _usuario(banco, "polo", polo=polo_a)
    _adicionar(banco, usuario, "escola", escola=escola_b)

    linhas = {(l["perfil_nome"], l["polo_nome"], l["escola_nome"]) for l in PostgresAuthRepository().get_usuario_perfis(usuario)}
    assert linhas == {("polo", "Polo A", None), ("escola", None, "Escola B")}


def test_repositorio_de_auth_sem_a_tabela_devolve_vazio(banco):
    """Código publicado antes da migração 053: a API segue de pé, sem papéis."""
    from app.modules.auth.repository import PostgresAuthRepository

    _sql(banco, "DROP TABLE usuario_perfis CASCADE")
    assert PostgresAuthRepository().get_usuario_perfis(_id()) == []
