"""Cursos livres à venda sem turma: preço único (libera tudo) ou por disciplina (abre ao concluir a anterior)."""
from datetime import date
from decimal import Decimal

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.modules.ead_vendas import service as service_mod
from app.modules.ead_vendas.repository import JaInscrito, dividir_valor
from app.modules.ead_vendas.schemas import CheckoutIn, CupomLojaIn, InscricaoIn
from app.modules.ead_vendas.service import VendasEadService, estado_curso, linhas_por_conclusao

CURSO = "11111111-1111-1111-1111-111111111111"
PEDIDO = "22222222-2222-2222-2222-222222222222"


def test_dividir_valor_bate_com_o_total_e_o_resto_vai_para_a_primeira():
    partes = dividir_valor(100.0, 3)
    assert partes == [33.34, 33.33, 33.33] and round(sum(partes), 2) == 100.0
    assert dividir_valor(199.9, 1) == [199.9]


def _disc(i, publicado=True, aulas=2):
    return {"id": f"d{i}", "nome": f"Módulo {i}", "publicado": publicado, "total_aulas": aulas, "carga_horaria": 10,
            "valor_ead": Decimal("45.00"), "livro_disponivel": False, "valor_livro_ead": Decimal("0")}


def test_estado_do_curso_pelas_compras_das_disciplinas():
    ds = [_disc(1), _disc(2)]
    assert estado_curso(ds, {}) == ("disponivel", None)
    assert estado_curso([_disc(1, publicado=False)], {}) == ("em_breve", None)
    pendente = {"status_pagamento": "pendente", "pagamento_status": "pendente", "pedido_id": PEDIDO}
    assert estado_curso(ds, {"d2": pendente}) == ("pendente", PEDIDO)
    assert estado_curso(ds, {"d1": {"status_pagamento": "pago"}})[0] == "comprado"
    # cobrança vencida não trava: o curso volta a ficar à venda
    assert estado_curso(ds, {"d1": {**pendente, "pagamento_status": "vencido"}})[0] == "disponivel"


def test_inscricao_e_checkout_exigem_turma_ou_curso_so_um():
    base = {"nome": "Ana", "sobrenome": "Silva", "email": "a@x.com", "cpf": "52998224725", "celular": "11999998888",
            "data_nascimento": "2000-01-01", "senha": "12345678", "aceite_termos": True}
    assert InscricaoIn(**base, curso_id=CURSO).curso_id == CURSO
    for errado in ({}, {"turma_id": "t", "curso_id": CURSO}):
        with pytest.raises(ValidationError):
            InscricaoIn(**base, **errado)
    assert CheckoutIn(curso_id=CURSO).disciplina_id is None
    with pytest.raises(ValidationError):
        CheckoutIn()
    with pytest.raises(ValidationError):
        CupomLojaIn(codigo="X", disciplina_id="d1", curso_id=CURSO)


class _Repo:
    def __init__(self):
        self.cursos = [{"id": CURSO, "nome": "Libras", "descricao": "Básico", "carga_horaria_total": 30,
                        "valor_ead": Decimal("100.00"), "total_disciplinas": 3, "modo_venda_ead": "curso"}]
        self.compras = []
        self.matriculados = set()
        self.criadas = None

    def cursos_livres_abertos(self):
        return self.cursos

    def curso_livre(self, curso_id):
        return next((c for c in self.cursos if c["id"] == curso_id), None)

    def disciplinas_venda(self, curso_id):
        return [_disc(i) for i in range(1, 4)]

    def inscrever_no_curso(self, aluno_id, curso_id):
        if (aluno_id, curso_id) in self.matriculados:
            raise JaInscrito()
        self.matriculados.add((aluno_id, curso_id))

    def compras_do_aluno(self, aluno_id):
        return self.compras

    def dados_aluno(self, aluno_id):
        return {"aluno_id": aluno_id, "usuario_id": "u1", "nome": "Ana", "sobrenome": "Silva", "email": "a@x.com",
                "cpf": "52998224725", "pais": "BR"}

    def cancelar_compras_abertas(self, aluno_id, disciplina_id):
        return []

    def turmas_do_aluno(self, aluno_id):
        return []

    def cursos_livres_do_aluno(self, aluno_id):
        return [c for c in self.cursos if (aluno_id, c["id"]) in self.matriculados]

    def criar_compra(self, dados):
        self.criadas = dados

    def criar_compras_curso(self, aluno_id, pedido_id, disciplina_ids, total):
        self.criadas = {"pedido_id": pedido_id, "disciplinas": disciplina_ids, "valores": dividir_valor(total, 3)}

    def pedidos_do_aluno(self, aluno_id, pedido_id=None):
        return [{"id": PEDIDO, "numero": "EAD-1", "tipo": "ead", "status": "aguardando_pagamento", "valor_total": 80.0}]


class _Fin:
    def __init__(self):
        self.pedido = None

    def create_pedido(self, dados, itens, usuario_id):
        self.pedido = {"dados": dados, "itens": itens}
        return PEDIDO


class _User:
    id = "u1"
    nome = "Ana"


@pytest.fixture()
def servico(monkeypatch):
    monkeypatch.setattr(service_mod.CobrancaService, "gerar_cobranca_aluno", lambda self, *a, **k: None)
    s = VendasEadService(_Repo())
    s.fin_repo = _Fin()
    s.carga = _Carga()
    return s


class _Carga:
    conclusoes = {}

    def conclusoes_ava(self, alunos, disciplinas):
        return {("a1", d): dt for d, dt in self.conclusoes.items()}


def test_vitrine_e_detalhe_do_curso_livre(servico):
    [c] = servico.cursos_livres()
    assert c.nome == "Libras" and c.valor_ead == 100.0
    assert [d.nome for d in servico.curso_livre(CURSO).disciplinas] == ["Módulo 1", "Módulo 2", "Módulo 3"]
    with pytest.raises(HTTPException) as exc:
        servico.curso_livre("33333333-3333-3333-3333-333333333333")
    assert exc.value.status_code == 404


def test_checkout_do_curso_cria_um_pedido_com_uma_compra_por_disciplina_e_aplica_cupom(servico, monkeypatch):
    monkeypatch.setattr(service_mod, "aplicar_cupom", lambda codigo, aluno, bruto, hoje: ("cupom-1", Decimal("20")))
    ctx = {"user": _User(), "aluno": {"id": "a1"}}
    pedido = servico.checkout(ctx, CheckoutIn(curso_id=CURSO, cupom="DEZ"))
    assert pedido.id == PEDIDO
    feito = servico.fin_repo.pedido
    assert [i["descricao"] for i in feito["itens"]] == ["Curso livre — Libras"]
    assert feito["dados"]["valor_total"] == Decimal("80.00") and feito["dados"]["cupom_id"] == "cupom-1"
    criadas = servico.repo.criadas
    assert criadas["disciplinas"] == ["d1", "d2", "d3"] and round(sum(criadas["valores"]), 2) == 80.0
    assert ("a1", CURSO) in servico.repo.matriculados  # a compra garante a matrícula no curso


def test_checkout_recusa_curso_ja_comprado_ou_com_livro(servico):
    ctx = {"user": _User(), "aluno": {"id": "a1"}}
    with pytest.raises(HTTPException) as exc:
        servico.checkout(ctx, CheckoutIn(curso_id=CURSO, com_livro=True))
    assert exc.value.status_code == 422
    servico.repo.compras = [{"disciplina_id": "d1", "status_pagamento": "pago", "liberada_em": None}]
    with pytest.raises(HTTPException) as exc:
        servico.checkout(ctx, CheckoutIn(curso_id=CURSO))
    assert exc.value.status_code == 409 and "já comprou" in exc.value.detail


def test_linhas_por_conclusao_abre_so_depois_da_anterior():
    ds = [_disc(1), _disc(2), _disc(3)]
    assert [l["situacao"] for l in linhas_por_conclusao(ds, {}).values()] == ["liberada", "aguardando", "aguardando"]
    feitas = {"d1": date(2026, 1, 5)}
    assert [l["situacao"] for l in linhas_por_conclusao(ds, feitas).values()] == ["concluida", "liberada", "aguardando"]


def test_curso_por_disciplina_vende_uma_a_uma_sem_turma(servico, monkeypatch):
    servico.repo.cursos[0].update(modo_venda_ead="disciplina", valor_ead=None, valor_minimo=Decimal("45.00"))
    [c] = servico.cursos_livres()
    assert c.modo_venda == "disciplina" and c.valor_ead is None and c.valor_minimo == 45.0
    assert servico.curso_livre(CURSO).disciplinas[0].valor_ead == 45.0

    ctx = {"user": _User(), "aluno": {"id": "a1"}}
    servico.repo.matriculados.add(("a1", CURSO))
    servico.repo.compras = [{"disciplina_id": "d1", "status_pagamento": "pago", "liberada_em": "2026-01-01"}]
    monkeypatch.setattr(_Carga, "conclusoes", {"d1": date(2026, 1, 5)})
    [meu] = servico._cursos_loja("a1")
    assert [d.estado for d in meu.disciplinas] == ["concluida", "disponivel", "aguardando"]

    with pytest.raises(HTTPException) as exc:  # a próxima só abre depois de concluir a anterior
        servico.checkout(ctx, CheckoutIn(disciplina_id="d3"))
    assert exc.value.status_code == 409 and "anterior" in exc.value.detail
    with pytest.raises(HTTPException) as exc:  # curso por disciplina não tem preço único
        servico.checkout(ctx, CheckoutIn(curso_id=CURSO))
    assert exc.value.status_code == 409

    servico.checkout(ctx, CheckoutIn(disciplina_id="d2"))
    assert servico.repo.criadas["disciplina_id"] == "d2" and servico.repo.criadas["turma_id"] is None
    assert [i["descricao"] for i in servico.fin_repo.pedido["itens"]] == ["Disciplina EAD — Módulo 2"]
