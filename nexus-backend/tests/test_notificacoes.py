"""Preferências por evento (sino / e-mail) e avisos de status do pedido."""
from __future__ import annotations

import pytest

from app.core.email import sent_emails_history
from app.modules.financeiro.service import _avisar_status
from app.modules.notificacoes import EVENTOS, notificar, notificar_perfil, notificar_usuarios, preferencias_eventos


@pytest.fixture(autouse=True)
def _limpa_emails(monkeypatch):
    from app.core import email

    monkeypatch.setattr(email.settings, "ENVIRONMENT", "test")  # nunca usar o SMTP real do .env
    sent_emails_history.clear()
    yield
    sent_emails_history.clear()


def test_sem_config_vai_so_para_o_sino(notificacoes_mem):
    notificacoes_mem.emails["u1"] = ["u1@x.com"]
    assert notificar(titulo="Oi", destino_usuario_id="u1", evento="solicitacao")
    assert len(notificacoes_mem.itens) == 1
    assert sent_emails_history == []
    assert preferencias_eventos(notificacoes_mem)["solicitacao"] == {"sino": True, "email": False}
    assert set(preferencias_eventos(notificacoes_mem)) == set(EVENTOS)


def test_email_ligado_envia_para_a_equipe_da_unidade(notificacoes_mem):
    notificacoes_mem.prefs = {"solicitacao": {"sino": True, "email": True}}
    notificacoes_mem.emails["escola-1"] = ["a@escola.com", "b@escola.com"]
    notificar(titulo="Nova solicitação", mensagem="detalhe", destino_escola_id="escola-1", evento="solicitacao")
    assert [e.to for e in sent_emails_history] == ["a@escola.com", "b@escola.com"]
    assert "Nova solicitação" in sent_emails_history[0].subject and "detalhe" in sent_emails_history[0].body
    assert len(notificacoes_mem.itens) == 1


def test_sino_desligado_nao_cria_e_sem_evento_ignora_config(notificacoes_mem):
    notificacoes_mem.prefs = {"chat": {"sino": False, "email": False}}
    assert notificar(titulo="x", destino_usuario_id="u1", evento="chat") is None
    assert notificacoes_mem.itens == []
    notificar(titulo="x", destino_usuario_id="u1")  # chamada sem evento: sempre no sino
    assert len(notificacoes_mem.itens) == 1


def test_falha_no_email_nao_derruba_e_mantem_o_sino(notificacoes_mem, monkeypatch):
    notificacoes_mem.prefs = {"chat": {"email": True}}
    monkeypatch.setattr(notificacoes_mem, "emails_destino", lambda _d: 1 / 0)
    assert notificar(titulo="x", destino_usuario_id="u1", evento="chat")


def test_config_ilegivel_usa_o_padrao(notificacoes_mem, monkeypatch):
    monkeypatch.setattr(notificacoes_mem, "preferencias", lambda: 1 / 0)
    assert notificar(titulo="x", destino_usuario_id="u1", evento="chat")


def test_notificar_perfil_repassa_o_evento(notificacoes_mem):
    notificacoes_mem.perfis["admin"] = ["a1", "a2"]
    notificacoes_mem.prefs = {"estagio": {"sino": True, "email": True}}
    notificacoes_mem.emails["a1"] = ["a1@x.com"]
    assert notificar_perfil("admin", titulo="x", evento="estagio") == 2
    assert [e.to for e in sent_emails_history] == ["a1@x.com"]


def _pedido(**extra):
    return {"id": "p1", "numero": "PED-1", "escola_id": None, "polo_id": None, "aluno_usuario_id": None, **extra}


def test_pedido_pago_avisa_a_unidade_e_a_logistica(notificacoes_mem):
    notificacoes_mem.perfis["logistica"] = ["log-1"]
    _avisar_status(_pedido(polo_id="polo-1"), "aguardando_pagamento", "pago_aguardando_envio")
    unidade, logistica = notificacoes_mem.itens
    assert unidade["destino_polo_id"] == "polo-1" and unidade["titulo"] == "Pagamento do pedido PED-1 confirmado"
    assert logistica["destino_usuario_id"] == "log-1"


def test_pedido_ead_enviado_avisa_o_aluno_e_troca_nao_duplica(notificacoes_mem):
    _avisar_status(_pedido(aluno_usuario_id="u-aluno"), "pago_aguardando_envio", "enviado")
    assert notificacoes_mem.itens[-1]["destino_usuario_id"] == "u-aluno"
    assert notificacoes_mem.itens[-1]["titulo"] == "Pedido PED-1 enviado"
    _avisar_status(_pedido(escola_id="e1"), "troca_solicitada", "cancelado")  # a troca já avisa
    _avisar_status(_pedido(escola_id="e1"), "aguardando_pagamento", "troca_solicitada")
    assert len(notificacoes_mem.itens) == 1


def test_notificar_usuarios_junta_os_publicos_sem_repetir(notificacoes_mem):
    notificacoes_mem.grupos.update({"aluno:a1": ["u1"], "turma+prof:t1": ["u1", "u2", "prof"], "licenca:d1": ["u3"]})
    notificacoes_mem.prefs = {"turma_situacao": {"email": True}}
    notificacoes_mem.emails = {"u2": ["u2@x.com"], "prof": ["prof@x.com"]}
    n = notificar_usuarios(["u0"], aluno_ids=["a1"], turma_id="t1", com_professores=True, licenca_disciplina_id="d1",
                           titulo="Turma cancelada", evento="turma_situacao")
    assert n == 5
    assert [i["destino_usuario_id"] for i in notificacoes_mem.itens] == ["u0", "u1", "u2", "prof", "u3"]
    assert sorted(e.to for e in sent_emails_history) == ["prof@x.com", "u2@x.com"]


def test_notificar_usuarios_sem_publico_ou_com_falha_nao_derruba(notificacoes_mem, monkeypatch):
    assert notificar_usuarios(turma_id="vazia", titulo="x") == 0
    monkeypatch.setattr(notificacoes_mem, "usuarios_da_turma", lambda *_: 1 / 0)
    assert notificar_usuarios(turma_id="t1", titulo="x") == 0
    assert notificacoes_mem.itens == []
