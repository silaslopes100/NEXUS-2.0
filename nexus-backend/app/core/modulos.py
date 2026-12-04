"""Catálogo de perfis, módulos e edições de uma instalação do NEXUS.

Fonte única das regras de "o que o cliente contratou":

- **Perfis** opcionais (Polo, Escola, Professor, Financeiro, Logística). Admin e Aluno existem
  sempre. Cada perfil opcional depende de um módulo: sem o módulo, o perfil não faz sentido.
- **Módulos** funcionais, ligados ou desligados por instalação. Cada módulo declara os prefixos
  de rota da API que lhe pertencem; o middleware de módulos devolve 404 quando a rota pertence
  a um módulo desligado. Rotas fora do catálogo (login, usuários, cursos, turmas, notas…) são o
  núcleo e estão sempre disponíveis.
- **Edições** comerciais: "completo" e "ead". A edição limita quais módulos e perfis podem ser
  ligados e define o pacote padrão.

O Console (ferramenta externa) lê este catálogo por ``GET /instalacao/catalogo`` para montar a
tela de seleção, e a instalação valida com :func:`validar_selecao` toda config recebida.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, FrozenSet, Iterable, List, Optional, Pattern, Sequence, Tuple

PERFIS_FIXOS: Tuple[str, ...] = ("admin", "aluno")
PERFIS_OPCIONAIS: Tuple[str, ...] = ("polo", "escola", "professor", "financeiro", "logistica")


@dataclass(frozen=True)
class Modulo:
    chave: str
    nome: str
    descricao: str
    # Regex (ancoradas no início do caminho) das rotas da API que pertencem ao módulo.
    rotas_api: Tuple[str, ...] = ()
    depende_de: Tuple[str, ...] = ()
    # Perfis opcionais que só existem com este módulo ligado.
    perfis: Tuple[str, ...] = ()


@dataclass(frozen=True)
class Edicao:
    chave: str
    nome: str
    descricao: str
    modulos_permitidos: FrozenSet[str]
    modulos_obrigatorios: FrozenSet[str]
    modulos_padrao: FrozenSet[str]
    perfis_permitidos: FrozenSet[str]
    perfis_padrao: FrozenSet[str]


def _prefixo(caminho: str) -> str:
    """Prefixo de rota: casa o caminho exato e tudo abaixo dele (``/chat`` casa ``/chat/x``)."""
    return rf"^{caminho}(?:/|$)"


MODULOS: Tuple[Modulo, ...] = (
    Modulo(
        "presencial",
        "Ensino presencial (Polos e Escolas)",
        "Polos, escolas, licenças por polo, diário de aulas, presenças e solicitações escola → polo.",
        rotas_api=(
            _prefixo("/polos"),
            _prefixo("/escolas"),
            _prefixo("/presencas"),
            _prefixo("/aulas"),
            _prefixo("/solicitacoes"),
            _prefixo("/licencas-alunos"),
            r"^/alunos/[^/]+/licencas(?:/|$)",
        ),
        perfis=("polo", "escola"),
    ),
    Modulo(
        "transferencias",
        "Transferências",
        "Transferência de alunos entre polos e escolas.",
        rotas_api=(_prefixo("/transferencias"),),
        depende_de=("presencial",),
    ),
    Modulo(
        "professores",
        "Corpo docente",
        "Cadastro de professores, vínculos com turmas e área do professor.",
        rotas_api=(_prefixo("/professores"),),
        perfis=("professor",),
    ),
    Modulo(
        "ead",
        "Sala de Aula Virtual (EAD)",
        "AVA do aluno, gestor de conteúdo e gestão de matrículas EAD.",
        rotas_api=(_prefixo("/ava"), _prefixo("/ead")),
    ),
    Modulo(
        "ead_vendas",
        "Vitrine e loja EAD",
        "Página pública de turmas EAD com matrícula e pagamento online, e loja do aluno.",
        rotas_api=(_prefixo("/ead/vitrine"), _prefixo("/ead/loja")),
        depende_de=("ead", "financeiro"),
    ),
    Modulo(
        "gamificacao",
        "Gamificação",
        "XP, níveis, conquistas e ranking na Sala de Aula Virtual.",
        rotas_api=(_prefixo("/ava/gamificacao"),),
        depende_de=("ead",),
    ),
    Modulo(
        "treinamentos",
        "Treinamentos",
        "Trilhas de capacitação da equipe, com certificado.",
        rotas_api=(_prefixo("/ava/treinamentos"), _prefixo("/treinamentos"), r"^/professores/[^/]+/treinamentos(?:/|$)"),
        depende_de=("ead",),
    ),
    Modulo(
        "financeiro",
        "Financeiro",
        "Pedidos, cobranças, gateways de pagamento e relatórios de vendas.",
        rotas_api=(_prefixo("/financeiro"),),
        perfis=("financeiro",),
    ),
    Modulo(
        "cupons",
        "Cupons de desconto",
        "Cupons aplicáveis às vendas.",
        rotas_api=(_prefixo("/cupons"),),
        depende_de=("financeiro",),
    ),
    Modulo(
        "logistica",
        "Logística e livros",
        "Envio de materiais físicos: pendentes, etiquetas, estoque e histórico.",
        rotas_api=(r"^/financeiro/pedidos/[^/]+/etiqueta(?:/|$)",),
        depende_de=("financeiro",),
        perfis=("logistica",),
    ),
    Modulo(
        "estagios",
        "Central de estágio",
        "Envio, avaliação e comprovantes de estágio.",
        rotas_api=(_prefixo("/estagios"),),
    ),
    Modulo(
        "chat",
        "Chat",
        "Mensagens individuais e em grupo.",
        rotas_api=(_prefixo("/chat"),),
    ),
    Modulo(
        "comunicacao",
        "Feed e avisos",
        "Feed de publicações, comentários moderados e avisos em pop-up.",
        rotas_api=(_prefixo("/comunicacao"),),
    ),
    Modulo(
        "avaliacoes",
        "Avaliações online",
        "Provas e questionários respondidos na plataforma.",
        rotas_api=(_prefixo("/avaliacoes"),),
    ),
    Modulo(
        "ao_vivo",
        "Aulas ao vivo",
        "Estúdio no navegador para o professor transmitir aulas no YouTube; os alunos assistem com o chat da turma.",
        rotas_api=(_prefixo("/ao-vivo"),),
        depende_de=("professores",),
    ),
)

MODULOS_POR_CHAVE: Dict[str, Modulo] = {m.chave: m for m in MODULOS}
TODOS_MODULOS: FrozenSet[str] = frozenset(MODULOS_POR_CHAVE)
TODOS_PERFIS_OPCIONAIS: FrozenSet[str] = frozenset(PERFIS_OPCIONAIS)

# Perfil opcional -> módulo que ele exige.
MODULO_DO_PERFIL: Dict[str, str] = {p: m.chave for m in MODULOS for p in m.perfis}

EDICOES: Dict[str, Edicao] = {
    "completo": Edicao(
        chave="completo",
        nome="Completo",
        descricao="Gestão acadêmica presencial (polos e escolas) e EAD.",
        modulos_permitidos=TODOS_MODULOS,
        modulos_obrigatorios=frozenset(),
        modulos_padrao=TODOS_MODULOS,
        perfis_permitidos=TODOS_PERFIS_OPCIONAIS,
        perfis_padrao=TODOS_PERFIS_OPCIONAIS,
    ),
    "ead": Edicao(
        chave="ead",
        nome="Só EAD",
        descricao="Educação a distância: Sala de Aula Virtual, vitrine/loja e financeiro, sem polos e escolas.",
        modulos_permitidos=TODOS_MODULOS - {"presencial", "transferencias"},
        modulos_obrigatorios=frozenset({"ead"}),
        modulos_padrao=frozenset(
            {"ead", "ead_vendas", "gamificacao", "financeiro", "cupons", "chat", "comunicacao", "avaliacoes"}
        ),
        perfis_permitidos=frozenset({"professor", "financeiro", "logistica"}),
        perfis_padrao=frozenset({"financeiro"}),
    ),
}

_ROTAS: Tuple[Tuple[Pattern[str], str], ...] = tuple(
    (re.compile(padrao), m.chave) for m in MODULOS for padrao in m.rotas_api
)


class SelecaoInvalida(ValueError):
    """Combinação de edição/módulos/perfis que a instalação não aceita."""

    def __init__(self, erros: Sequence[str]):
        super().__init__("; ".join(erros))
        self.erros = list(erros)


def modulos_da_rota(caminho: str) -> FrozenSet[str]:
    """Módulos aos quais o caminho da API pertence (vazio = núcleo, sempre disponível)."""
    return frozenset(chave for regex, chave in _ROTAS if regex.match(caminho))


def selecao_padrao(edicao: str) -> Tuple[List[str], List[str]]:
    """(módulos, perfis) padrão da edição, em ordem estável."""
    e = EDICOES[edicao]
    return sorted(e.modulos_padrao), sorted(e.perfis_padrao)


def validar_selecao(edicao: str, modulos: Iterable[str], perfis: Iterable[str]) -> Tuple[List[str], List[str]]:
    """Valida a seleção e devolve (módulos, perfis) normalizados; levanta :class:`SelecaoInvalida`."""
    erros: List[str] = []
    e = EDICOES.get(edicao)
    if e is None:
        raise SelecaoInvalida([f"Edição desconhecida: {edicao!r}"])

    mods = set(modulos)
    pers = {p for p in perfis if p not in PERFIS_FIXOS}

    desconhecidos = sorted(mods - TODOS_MODULOS)
    if desconhecidos:
        erros.append(f"Módulos desconhecidos: {', '.join(desconhecidos)}")
    proibidos = sorted((mods & TODOS_MODULOS) - e.modulos_permitidos)
    if proibidos:
        erros.append(f"Módulos não disponíveis na edição {e.nome}: {', '.join(proibidos)}")
    faltando = sorted(e.modulos_obrigatorios - mods)
    if faltando:
        erros.append(f"Módulos obrigatórios na edição {e.nome}: {', '.join(faltando)}")
    for chave in sorted(mods & TODOS_MODULOS):
        sem_dep = [d for d in MODULOS_POR_CHAVE[chave].depende_de if d not in mods]
        if sem_dep:
            erros.append(f"O módulo {chave} depende de: {', '.join(sem_dep)}")

    perfis_desconhecidos = sorted(pers - TODOS_PERFIS_OPCIONAIS)
    if perfis_desconhecidos:
        erros.append(f"Perfis desconhecidos: {', '.join(perfis_desconhecidos)}")
    perfis_proibidos = sorted((pers & TODOS_PERFIS_OPCIONAIS) - e.perfis_permitidos)
    if perfis_proibidos:
        erros.append(f"Perfis não disponíveis na edição {e.nome}: {', '.join(perfis_proibidos)}")
    for perfil in sorted(pers & TODOS_PERFIS_OPCIONAIS):
        exigido = MODULO_DO_PERFIL.get(perfil)
        if exigido and exigido not in mods:
            erros.append(f"O perfil {perfil} exige o módulo {exigido}")

    if erros:
        raise SelecaoInvalida(erros)
    return sorted(mods), sorted(pers)


def catalogo_publico() -> dict:
    """Catálogo serializável (Console monta a tela de seleção a partir dele)."""
    return {
        "perfis_fixos": list(PERFIS_FIXOS),
        "perfis_opcionais": [
            {"chave": p, "modulo": MODULO_DO_PERFIL.get(p)} for p in PERFIS_OPCIONAIS
        ],
        "modulos": [
            {"chave": m.chave, "nome": m.nome, "descricao": m.descricao,
             "depende_de": list(m.depende_de), "perfis": list(m.perfis)}
            for m in MODULOS
        ],
        "edicoes": [
            {
                "chave": e.chave,
                "nome": e.nome,
                "descricao": e.descricao,
                "modulos_permitidos": sorted(e.modulos_permitidos),
                "modulos_obrigatorios": sorted(e.modulos_obrigatorios),
                "modulos_padrao": sorted(e.modulos_padrao),
                "perfis_permitidos": sorted(e.perfis_permitidos),
                "perfis_padrao": sorted(e.perfis_padrao),
            }
            for e in EDICOES.values()
        ],
    }


def perfil_opcional(perfil_canonico: Optional[str]) -> bool:
    return (perfil_canonico or "") in TODOS_PERFIS_OPCIONAIS
