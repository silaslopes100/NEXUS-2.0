"""O Console e a instalação do NEXUS falam o mesmo protocolo e aplicam as mesmas regras."""
import itertools

import pytest

from conftest import CHAVE


def test_assinatura_do_console_e_aceita_pelo_verificador_da_instalacao():
    from app.modules.instalacao import assinatura as lado_nexus
    from console import assinatura as lado_console

    corpo = b'{"versao": 3}'
    headers = lado_console.assinar("escola-x", "PUT", "/instalacao/config", corpo, chave=CHAVE, timestamp=1700000000)
    assert lado_console.VERSAO_PROTOCOLO == lado_nexus.VERSAO_PROTOCOLO
    assert (lado_console.HEADER_TIMESTAMP, lado_console.HEADER_ASSINATURA) == (
        lado_nexus.HEADER_TIMESTAMP, lado_nexus.HEADER_ASSINATURA)
    assert lado_console.mensagem("escola-x", "PUT", "/p", "1", corpo) == lado_nexus.mensagem("escola-x", "PUT", "/p", "1", corpo)

    import base64

    publica = lado_nexus.carregar_chave_publica(lado_console.chave_publica_b64(CHAVE))
    publica.verify(
        base64.b64decode(headers[lado_nexus.HEADER_ASSINATURA]),
        lado_nexus.mensagem("escola-x", "PUT", "/instalacao/config", headers[lado_nexus.HEADER_TIMESTAMP], corpo),
    )


def _casos():
    modulos = ["presencial", "transferencias", "ead", "ead_vendas", "financeiro", "chat", "gamificacao", "logistica"]
    perfis = ["polo", "escola", "financeiro", "logistica", "professor"]
    for edicao in ("completo", "ead", "outra"):
        for n in (0, 2, 4, len(modulos)):
            for sel_m in itertools.islice(itertools.combinations(modulos, n), 6):
                for sel_p in ((), ("polo",), ("financeiro", "logistica"), tuple(perfis)):
                    yield edicao, list(sel_m), list(sel_p)


def test_validacao_do_console_igual_a_da_instalacao():
    from app.core.modulos import SelecaoInvalida, catalogo_publico, validar_selecao as nexus_validar
    from console.catalogo import validar_selecao as console_validar

    catalogo = catalogo_publico()
    casos = list(_casos())
    assert len(casos) > 100
    for edicao, mods, pers in casos:
        erros, m, p = console_validar(catalogo, edicao, mods, pers)
        try:
            esperado = nexus_validar(edicao, mods, pers)
            assert erros == [], (edicao, mods, pers, erros)
            assert (m, p) == esperado
        except SelecaoInvalida as exc:
            assert erros == exc.erros, (edicao, mods, pers)


def test_catalogo_usado_nos_testes_da_interface_esta_atualizado():
    import json

    from app.core.modulos import catalogo_publico
    from conftest import CONSOLE

    retrato = json.loads((CONSOLE / "tests-web" / "catalogo.json").read_text(encoding="utf-8"))
    assert retrato == catalogo_publico(), (
        "Regere tests-web/catalogo.json: python -c \"import json,sys; sys.path.insert(0,'../nexus-backend'); "
        "from app.core.modulos import catalogo_publico; print(json.dumps(catalogo_publico(), ensure_ascii=False, indent=2))\""
    )


@pytest.mark.parametrize("arquivo", ["src/lib/tema.ts"])
def test_previa_do_console_usa_a_mesma_paleta_do_nexus(arquivo):
    """A prévia de tema do Console gera as cores com o mesmo código do frontend do NEXUS."""
    from conftest import BACKEND, CONSOLE

    original = (BACKEND.parent / "nexus-frontend" / arquivo).read_text(encoding="utf-8")
    copia = (CONSOLE / arquivo).read_text(encoding="utf-8")
    assert copia == original, "Copie nexus-frontend/src/lib/tema.ts para nexus-console/src/lib/tema.ts"


def test_copia_do_nexus_no_console_esta_em_dia():
    """console/nexus_db = base, seed, migrar.py, migrações e catálogo do nexus-backend (mesma versão)."""
    from console import nexus_db

    origem = nexus_db.ORIGEM_PADRAO
    esperados = nexus_db.arquivos_da_origem(origem)
    copiados = sorted(p.relative_to(nexus_db.COPIA).as_posix() for p in nexus_db.COPIA.rglob("*")
                      if p.is_file() and p.suffix in (".sql", ".py"))
    assert copiados == sorted(esperados), "Rode: python -m console.cli sincronizar-nexus"
    for relativo in esperados:
        assert (nexus_db.COPIA / relativo).read_bytes() == (origem / relativo).read_bytes(), (
            f"{relativo} desatualizado. Rode: python -m console.cli sincronizar-nexus")
    assert nexus_db.catalogo_embutido() == nexus_db.catalogo_da_origem(origem)


def test_licenca_emitida_pelo_console_e_aceita_pela_instalacao():
    """Mesmo formato e mesmo domínio de assinatura nos dois lados; a instalação recusa se alterada."""
    from datetime import date

    from app.modules.instalacao import licenca as lado_nexus
    from console import licencas as lado_console
    from console.assinatura import chave_publica_b64

    assert lado_console.DOMINIO == lado_nexus.DOMINIO
    dados = {"instalacao_id": "escola-x", "numero": 4, "valida_ate": "2027-02-28", "carencia_dias": 5,
             "aviso_dias": 10, "plano": "anual", "emitida_em": "2026-12-01T12:00:00+00:00"}
    token = lado_console.emitir_token(CHAVE, dados)
    lic = lado_nexus.ler_token(token, chave_publica_b64(CHAVE), "escola-x")
    assert (lic.numero, lic.valida_ate, lic.carencia_dias, lic.aviso_dias) == (4, date(2027, 2, 28), 5, 10)
    with pytest.raises(lado_nexus.LicencaInvalida):
        lado_nexus.ler_token(token, chave_publica_b64(CHAVE), "escola-y")


@pytest.mark.parametrize("dias", [40, 15, 3, 0, -1, -5, -6, -30])
def test_situacao_da_licenca_igual_nos_dois_lados(dias):
    from datetime import date, timedelta

    from app.modules.instalacao import licenca as lado_nexus
    from console import licencas as lado_console

    hoje = date(2026, 12, 1)
    lic = lado_nexus.Licenca("x", 1, hoje + timedelta(days=dias), 5, 15, "mensal", "")
    assert lado_console.situacao(lic.valida_ate, 5, 15, hoje) == lado_nexus.calcular_situacao(lic, True, hoje).situacao
