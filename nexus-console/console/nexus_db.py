"""Cópia, dentro do Console, do que cria e atualiza o banco de uma escola do NEXUS.

O Console aplica no banco do cliente exatamente o esquema e as migrações da versão do NEXUS que ele
publica. Como o Console é implantado à parte (pasta nexus-console), ele carrega uma cópia de:

    nexus-backend/db/base.sql, db/seed.sql, scripts/migrar.py, scripts/migrations/*.sql
    -> nexus-console/console/nexus_db/ (mesma estrutura)
    + catalogo.json (módulos/perfis/edições de app/core/modulos.py), usado para configurar um
      cliente antes de a instalação dele existir.

Atualize com ``python -m console.cli sincronizar-nexus`` sempre que o NEXUS ganhar uma migração; o teste
``tests/test_compat.py`` falha se a cópia divergir.
"""
from __future__ import annotations

import importlib.util
import json
import shutil
import sys
from pathlib import Path
from types import ModuleType
from typing import Any, Dict, List, Optional

COPIA = Path(__file__).resolve().parent / "nexus_db"
ORIGEM_PADRAO = Path(__file__).resolve().parents[2] / "nexus-backend"
ARQUIVOS = ("db/base.sql", "db/seed.sql", "scripts/migrar.py")

_modulo: Optional[ModuleType] = None


def arquivos_da_origem(origem: Path = ORIGEM_PADRAO) -> List[str]:
    migracoes = sorted(p.relative_to(origem).as_posix() for p in (origem / "scripts" / "migrations").glob("*.sql"))
    return [*ARQUIVOS, *migracoes]


def sincronizar(origem: Path = ORIGEM_PADRAO) -> List[str]:
    """Copia os arquivos do NEXUS para a cópia do Console; devolve o que mudou."""
    mudou = []
    esperados = set(arquivos_da_origem(origem))
    for relativo in sorted(esperados):
        destino = COPIA / relativo
        conteudo = (origem / relativo).read_bytes()
        if not destino.exists() or destino.read_bytes() != conteudo:
            destino.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(origem / relativo, destino)
            mudou.append(relativo)
    for sobra in (COPIA / "scripts" / "migrations").glob("*.sql"):
        if sobra.relative_to(COPIA).as_posix() not in esperados:
            sobra.unlink()
            mudou.append(f"(removida) {sobra.name}")
    catalogo = json.dumps(catalogo_da_origem(origem), ensure_ascii=False, indent=2) + "\n"
    destino = COPIA / "catalogo.json"
    if not destino.exists() or destino.read_text(encoding="utf-8") != catalogo:
        destino.write_text(catalogo, encoding="utf-8", newline="\n")
        mudou.append("catalogo.json")
    return mudou


def catalogo_da_origem(origem: Path = ORIGEM_PADRAO) -> Dict[str, Any]:
    """catalogo_publico() de app/core/modulos.py (módulo puro: carrega sem o resto do NEXUS)."""
    spec = importlib.util.spec_from_file_location("nexus_modulos", origem / "app" / "core" / "modulos.py")
    modulo = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = modulo
    spec.loader.exec_module(modulo)
    return modulo.catalogo_publico()


def catalogo_embutido() -> Dict[str, Any]:
    return json.loads((COPIA / "catalogo.json").read_text(encoding="utf-8"))


def migrar() -> ModuleType:
    """O ``migrar.py`` copiado, carregado como módulo (com BASE/SEED/MIGRACOES apontando para a cópia)."""
    global _modulo
    if _modulo is None:
        caminho = COPIA / "scripts" / "migrar.py"
        spec = importlib.util.spec_from_file_location("nexus_migrar", caminho)
        modulo = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        # dataclasses (com anotações adiadas) procuram o módulo em sys.modules durante a execução.
        sys.modules[spec.name] = modulo
        spec.loader.exec_module(modulo)
        _modulo = modulo
    return _modulo
