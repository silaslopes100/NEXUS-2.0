import pytest

from app.core.busca import like_matricula, matricula_contem, normalizar_matricula, sql_matricula

MATRICULA = "NX-2026-0001234"


@pytest.mark.parametrize(
    "termo",
    ["20260001234", "0001234", "1234", "2026 0001234", "2026-0001234", "nx20260001234", "NX-2026-0001234", " nx 2026 "],
)
def test_matricula_casa_com_variacoes_de_digitacao(termo):
    assert matricula_contem(MATRICULA, termo)


@pytest.mark.parametrize("termo", ["20261234", "9999", "", "  ", "-", "Maria"])
def test_matricula_nao_casa_com_termos_diferentes(termo):
    assert not matricula_contem(MATRICULA, termo)


def test_matricula_vazia_nao_casa():
    assert not matricula_contem(None, "2026")


def test_normalizar_matricula():
    assert normalizar_matricula(MATRICULA) == "nx20260001234"


def test_like_matricula_monta_padrao_normalizado():
    assert like_matricula("2026-0001234") == "%20260001234%"
    # Sem letras nem dígitos, o padrão não pode virar '%%' (que traria todos os alunos).
    assert like_matricula(" - ") == "-"


def test_sql_matricula_usa_placeholder_informado():
    assert sql_matricula("a.numero_matricula").endswith("LIKE %s")
    assert sql_matricula("a.numero_matricula", "%(qm)s").endswith("LIKE %(qm)s")
    assert "a.numero_matricula" in sql_matricula("a.numero_matricula")
