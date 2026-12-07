"""Estrangeiros: documento internacional no lugar do CPF e endereço fora do Brasil."""
from __future__ import annotations

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.core.documentos import documento_exibicao, validar_identificacao
from app.core.endereco import MSG_SO_LICENCA, validar_endereco
from app.modules.ead_vendas.schemas import ResponsavelPagamentoIn
from app.modules.ead_vendas.service import VendasEadService
from app.modules.financeiro.repository import InMemoryFinanceiroRepository
from app.modules.financeiro.schemas import PedidoCreate
from app.modules.financeiro.service import FinanceiroService
from app.modules.polos_escolas.schemas import AlunoCreateRequest

CPF = "52998224725"
PASSAPORTE = ("passaporte", "AB123456", "PT")


def test_identificacao_aceita_cpf_ou_documento_e_recusa_nenhum():
    assert validar_identificacao("529.982.247-25", None, None, None) == CPF
    assert validar_identificacao(None, *PASSAPORTE) is None
    with pytest.raises(ValueError, match="Informe o CPF"):
        validar_identificacao(None, None, None, None)
    with pytest.raises(ValueError, match="CPF inválido"):
        validar_identificacao("11111111111", None, None, None)
    with pytest.raises(ValueError, match="país emissor"):
        validar_identificacao(None, "passaporte", "AB123456", None)
    assert validar_identificacao(None, None, None, None, obrigatorio=False) is None


def test_endereco_brasileiro_estrito_e_estrangeiro_livre():
    assert validar_endereco("BR", "01001-000", "sp") == ("BR", "01001000", "SP")
    with pytest.raises(ValueError, match="CEP"):
        validar_endereco("BR", "0100100", "SP")
    with pytest.raises(ValueError, match="UF"):
        validar_endereco(None, "01001000", "Lisboa")
    assert validar_endereco("pt", "1000-001", "Lisboa") == ("PT", "1000-001", "Lisboa")


def test_documento_exibicao():
    assert documento_exibicao({"cpf": CPF}) == "CPF 529.982.247-25"
    assert documento_exibicao({"doc_internacional_tipo": "passaporte", "doc_internacional_numero": "AB123456",
                               "doc_internacional_pais": "PT"}) == "Passaporte AB123456 (PT)"


def test_cadastro_de_aluno_pelo_polo_aceita_passaporte_no_lugar_do_cpf():
    base = {"nome": "Ana", "email": "ana@x.com", "data_nascimento": "2000-01-01"}
    aluno = AlunoCreateRequest(**base, doc_internacional_tipo="passaporte", doc_internacional_numero=" ab123456 ",
                               doc_internacional_pais="pt")
    assert aluno.cpf is None
    assert aluno.campos_doc() == {"doc_internacional_tipo": "passaporte", "doc_internacional_numero": "AB123456",
                                  "doc_internacional_pais": "PT"}
    with pytest.raises(ValidationError):
        AlunoCreateRequest(**base)


def _responsavel() -> ResponsavelPagamentoIn:
    return ResponsavelPagamentoIn(
        nome="Responsável", documento="529.982.247-25", email="resp@x.com",
        endereco={"cep": "01001-000", "logradouro": "Praça da Sé", "numero": "1", "cidade": "São Paulo", "uf": "SP"},
    )


def test_aluno_sem_cpf_paga_no_nome_do_responsavel():
    aluno = {"aluno_id": "al-1", "nome": "Ana", "email": "ana@x.com", "cpf": None}
    exterior = {"pais": "PT", "cep": "1000-001", "cidade": "Lisboa", "uf": "Lisboa"}

    with pytest.raises(HTTPException) as erro:
        VendasEadService._pagador(None, aluno, exterior)
    assert erro.value.status_code == 422 and "responsável" in erro.value.detail

    pagador = VendasEadService._pagador(None, aluno, exterior, _responsavel())
    assert pagador.documento == CPF and pagador.nome == "Responsável"
    assert pagador.endereco.cep == "01001-000"


def test_aluno_com_cpf_morando_fora_paga_sem_endereco_estrangeiro():
    aluno = {"aluno_id": "al-1", "nome": "Ana", "email": "ana@x.com", "cpf": CPF}
    pagador = VendasEadService._pagador(None, aluno, {"pais": "PT", "cep": "1000-001", "cidade": "Lisboa"})
    assert pagador.documento == CPF
    assert pagador.endereco.cep is None and pagador.endereco.cidade is None


@pytest.mark.parametrize(("tipo", "bloqueado"), [("livro", True), ("kit", True), ("licenca", False)])
def test_polo_fora_do_brasil_so_recebe_licenca(tipo, bloqueado):
    repo = InMemoryFinanceiroRepository()
    repo.polos["polo-1"] = {"nome": "Polo Lisboa", "pais": "PT", "cep": "1000-001", "logradouro": "Rua A",
                            "cidade": "Lisboa", "uf": "Lisboa"}
    pedido = PedidoCreate(tipo=tipo, polo_id="polo-1", itens=[{"produto_id": "p-1", "quantidade": 1}])

    if bloqueado:
        with pytest.raises(HTTPException) as erro:
            FinanceiroService(repo)._endereco(pedido, "polo-1")
        assert erro.value.status_code == 422 and erro.value.detail == MSG_SO_LICENCA
    else:
        FinanceiroService(repo)._endereco(pedido, "polo-1")
