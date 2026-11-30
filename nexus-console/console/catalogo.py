"""Validação de edição/módulos/perfis a partir do catálogo que a própria instalação informa
(GET /instalacao/catalogo). Cada instalação pode estar numa versão diferente do NEXUS, por isso o
catálogo vem dela, e não de uma cópia no Console. A instalação valida de novo ao receber a config.

Mesmas regras de ``nexus-backend/app/core/modulos.py::validar_selecao`` (o teste
``tests/test_catalogo_compat.py`` compara os dois lados).
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Tuple


def validar_selecao(
    catalogo: Dict[str, Any], edicao: str, modulos: Iterable[str], perfis: Iterable[str]
) -> Tuple[List[str], List[str], List[str]]:
    """(erros, módulos normalizados, perfis normalizados)."""
    edicoes = {e["chave"]: e for e in catalogo["edicoes"]}
    todos_modulos = {m["chave"]: m for m in catalogo["modulos"]}
    perfis_opcionais = {p["chave"]: p.get("modulo") for p in catalogo["perfis_opcionais"]}
    fixos = set(catalogo.get("perfis_fixos", []))

    e = edicoes.get(edicao)
    if e is None:
        return [f"Edição desconhecida: {edicao!r}"], [], []
    nome = e["nome"]
    mods = set(modulos)
    pers = {p for p in perfis if p not in fixos}
    erros: List[str] = []

    desconhecidos = sorted(mods - set(todos_modulos))
    if desconhecidos:
        erros.append(f"Módulos desconhecidos: {', '.join(desconhecidos)}")
    proibidos = sorted((mods & set(todos_modulos)) - set(e["modulos_permitidos"]))
    if proibidos:
        erros.append(f"Módulos não disponíveis na edição {nome}: {', '.join(proibidos)}")
    faltando = sorted(set(e["modulos_obrigatorios"]) - mods)
    if faltando:
        erros.append(f"Módulos obrigatórios na edição {nome}: {', '.join(faltando)}")
    for chave in sorted(mods & set(todos_modulos)):
        sem_dep = [d for d in todos_modulos[chave]["depende_de"] if d not in mods]
        if sem_dep:
            erros.append(f"O módulo {chave} depende de: {', '.join(sem_dep)}")

    desconhecidos_p = sorted(pers - set(perfis_opcionais))
    if desconhecidos_p:
        erros.append(f"Perfis desconhecidos: {', '.join(desconhecidos_p)}")
    proibidos_p = sorted((pers & set(perfis_opcionais)) - set(e["perfis_permitidos"]))
    if proibidos_p:
        erros.append(f"Perfis não disponíveis na edição {nome}: {', '.join(proibidos_p)}")
    for perfil in sorted(pers & set(perfis_opcionais)):
        exigido = perfis_opcionais[perfil]
        if exigido and exigido not in mods:
            erros.append(f"O perfil {perfil} exige o módulo {exigido}")

    return erros, sorted(mods), sorted(pers)
