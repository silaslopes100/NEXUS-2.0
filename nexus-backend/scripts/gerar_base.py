"""Gera ``db/base.sql``: o esquema com que toda escola nova começa.

O esquema de produção foi construído aos poucos (ETL do legado + migrações aplicadas à mão), e a
cadeia de migrações antigas não roda num banco vazio. Por isso a base é a **estrutura real** de um
banco atualizado (``pg_dump --schema-only``), sem dados e sem o que é só do legado/ETL:

- tabelas ``*_legado`` e ``migracao_*`` (cópias e mapas da migração do sistema antigo). As ``etl_*``
  ficam: a tela de execuções do ETL as consulta (numa escola nova, vazias);
- qualquer objeto que dependa delas (ex.: FK de ``pagamentos`` para ``pedidos_licenca_legado``);
- comandos exclusivos do psql (``\\restrict``), para o arquivo rodar por psycopg2.

Uso (pg_dump >= versão do servidor; a conexão é somente leitura):
    python scripts/gerar_base.py --pg-dump C:/pgsql/bin/pg_dump.exe --ultima-migracao 039_pedidos_licencas_creditadas.sql
    python scripts/gerar_base.py --pg-dump ... --verificar     # produção divergiu do db/base.sql?

O DSN vem de ``--dsn`` ou do PG_DSN do .env. Regra de manutenção: toda migração nova entra em
``scripts/migrations/`` e, no release seguinte, a base é regenerada a partir de um banco que já a
tem (``--ultima-migracao`` passa a ser ela).
"""
from __future__ import annotations

import argparse
import difflib
import os
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
BASE = RAIZ / "db" / "base.sql"
MIGRACOES = RAIZ / "scripts" / "migrations"

# Tabelas que não fazem parte de uma escola nova.
EXCLUIR = (r"\w+_legado", r"migracao_\w+")
_RE_EXCLUIDA = re.compile(r"\bpublic\.(?:" + "|".join(EXCLUIR) + r")\b")
_RE_BLOCO = re.compile(r"(?=^--\n-- (?:Name|Data for Name): )", re.M)
MARCADOR = "-- inclui-migracoes-ate: "


def despejar(dsn: str, pg_dump: str) -> str:
    args = [pg_dump, "--schema-only", "--no-owner", "--no-privileges", "--schema=public", "-d", dsn]
    for padrao in ("public.*_legado", "public.migracao_*"):
        args += ["--exclude-table", padrao]
    env = dict(os.environ, PGOPTIONS="-c default_transaction_read_only=on")
    r = subprocess.run(args, env=env, capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        sys.exit(f"pg_dump falhou: {r.stderr.replace(dsn, '<dsn>')}")
    return r.stdout


def limpar(sql: str) -> str:
    """Remove meta-comandos do psql, versões e objetos ligados a tabelas excluídas."""
    linhas = [
        l for l in sql.splitlines()
        if not l.startswith(("\\restrict", "\\unrestrict", "-- Dumped from", "-- Dumped by"))
    ]
    texto = "\n".join(linhas)
    blocos = _RE_BLOCO.split(texto)
    mantidos = []
    for bloco in blocos:
        if _RE_EXCLUIDA.search(bloco):
            continue
        # O schema public já existe em qualquer banco novo.
        if re.search(r"^CREATE SCHEMA public;$|^COMMENT ON SCHEMA public ", bloco, re.M):
            continue
        mantidos.append(bloco)
    return re.sub(r"\n{3,}", "\n\n", "".join(mantidos)).strip() + "\n"


def montar(corpo: str, ultima: str) -> str:
    cabecalho = (
        "-- Esquema base de uma escola nova do NEXUS (gerado por scripts/gerar_base.py; não edite à mão).\n"
        "-- Aplicado por: python scripts/migrar.py --novo\n"
        f"{MARCADOR}{ultima}\n"
        "-- Migrações com nome maior que a acima são aplicadas depois, por scripts/migrar.py.\n\n"
    )
    return cabecalho + corpo


def corpo_da_base(texto: str) -> str:
    return texto.split("\n\n", 1)[1] if texto.startswith("-- Esquema base") else texto


def ultima_migracao_da_base(texto: str) -> str:
    for linha in texto.splitlines()[:10]:
        if linha.startswith(MARCADOR):
            return linha[len(MARCADOR):].strip()
    raise ValueError("db/base.sql sem a linha '-- inclui-migracoes-ate:'")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--dsn", help="Banco de origem (padrão: PG_DSN do .env)")
    p.add_argument("--pg-dump", default="pg_dump", help="Caminho do pg_dump (versão >= a do servidor)")
    p.add_argument("--ultima-migracao", help="Última migração já aplicada no banco de origem")
    p.add_argument("--verificar", action="store_true", help="Só compara com db/base.sql (sai com 1 se divergir)")
    args = p.parse_args()

    dsn = args.dsn
    if not dsn:
        sys.path.insert(0, str(RAIZ))
        from app.core.config import settings

        dsn = settings.PG_DSN
    if not dsn:
        sys.exit("Informe --dsn ou configure PG_DSN.")

    corpo = limpar(despejar(dsn, args.pg_dump))
    if args.verificar:
        atual = corpo_da_base(BASE.read_text(encoding="utf-8"))
        if atual == corpo:
            print("db/base.sql confere com o banco de origem.")
            return
        diff = difflib.unified_diff(atual.splitlines(), corpo.splitlines(), "db/base.sql", "banco", lineterm="", n=1)
        print("\n".join(list(diff)[:200]))
        sys.exit("db/base.sql diverge do banco de origem.")

    if not args.ultima_migracao or not (MIGRACOES / args.ultima_migracao).is_file():
        sys.exit("Informe --ultima-migracao com o nome de um arquivo existente em scripts/migrations/.")
    BASE.parent.mkdir(exist_ok=True)
    BASE.write_text(montar(corpo, args.ultima_migracao), encoding="utf-8", newline="\n")
    print(f"db/base.sql gerado ({corpo.count('CREATE TABLE')} tabelas, migrações até {args.ultima_migracao}).")


if __name__ == "__main__":
    main()
