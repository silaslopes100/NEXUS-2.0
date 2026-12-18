"""Equivalência entre os nomes de perfil usados no NEXUS 2.0.

O mesmo papel tem dois nomes: os curtos vêm da carga do legado e os longos do
cadastro de polos e escolas. As comparações de perfil devem passar por aqui.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, Optional, Tuple

from app.modules.auth.schemas import PerfilAtribuido, UserResponse

_ALIASES = {"coordenador_polo": "polo", "secretario_escola": "escola"}

# Perfis que mantêm o próprio perfil ao entrar no Corpo Docente e alternam para "professor".
<<<<<<< HEAD
PERFIS_TAMBEM_PROFESSOR = frozenset({"polo", "escola"})
=======
PERFIS_TAMBEM_PROFESSOR = frozenset({"polo", "escola", "admin"})

# Perfis que acumulam outros perfis (usuario_perfis). Os demais (aluno, financeiro, logistica) são exclusivos:
# valem sozinhos. A mesma regra está no gatilho do banco (migração 053).
PERFIS_COMBINAVEIS = frozenset({"admin", "polo", "escola", "professor"})
PERFIS_EXCLUSIVOS = frozenset({"aluno", "financeiro", "logistica"})
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8


def _limpar(nome: Optional[str]) -> str:
    return (nome or "").lower().strip()


def perfil_canonico(nome: Optional[str]) -> str:
    """Retorna o nome canônico (curto) do perfil."""
    limpo = _limpar(nome)
    return _ALIASES.get(limpo, limpo)


def perfil_do_usuario(user: UserResponse) -> str:
    """Retorna o nome canônico do perfil do usuário, ou vazio se não houver perfil."""
    return perfil_canonico(user.perfil.nome if user.perfil else None)


def nomes_equivalentes(nome: Optional[str]) -> Tuple[str, ...]:
    """Retorna todos os nomes do papel, começando pelo nome informado."""
    limpo = _limpar(nome)
    canonico = perfil_canonico(limpo)
    longos = [longo for longo, curto in _ALIASES.items() if curto == canonico]
    return tuple(dict.fromkeys([limpo, canonico, *longos]))


def perfis_atribuidos(linhas: Iterable[Dict[str, Any]], ativo: Optional[Dict[str, Any]]) -> list:
    """Papéis do usuário para o seletor do frontend, com o papel ativo (``ativo``, uma das linhas) marcado."""
    return [
        PerfilAtribuido(
            nome=l["perfil_nome"], polo_id=l.get("polo_id"), polo_nome=l.get("polo_nome"),
            escola_id=l.get("escola_id"), escola_nome=l.get("escola_nome"),
            principal=l["principal"], ativo=l is ativo,
        )
        for l in linhas
    ]


# Coluna de escopo de cada papel: "escola:<id>" escolhe entre papéis do mesmo perfil.
_COLUNA_ESCOPO = {"polo": "polo_id", "escola": "escola_id"}


def escolher_perfil_ativo(header: Optional[str], linhas: Iterable[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Linha de ``usuario_perfis`` pedida no X-Perfil-Ativo ("perfil" ou "perfil:<id do polo/escola>").

    Só devolve um papel que o usuário possui. Pedido sem correspondência, ou ambíguo (vários papéis do
    mesmo perfil sem informar o escopo), devolve None: quem chama segue com o perfil principal.
    """
    nome, _, escopo = (header or "").strip().lower().partition(":")
    alvo = perfil_canonico(nome)
    if not alvo:
        return None
    candidatas = [l for l in linhas if perfil_canonico(l.get("perfil_nome")) == alvo]
    if escopo:
        coluna = _COLUNA_ESCOPO.get(alvo)
        candidatas = [l for l in candidatas if coluna and str(l.get(coluna) or "").lower() == escopo.strip()]
    return candidatas[0] if len(candidatas) == 1 else None
