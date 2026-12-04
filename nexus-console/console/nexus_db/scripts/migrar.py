"""Migrações rastreadas e criação do banco de uma escola nova.

    python scripts/migrar.py novo --dsn <DSN> --admin-email admin@escola.com.br --admin-nome "Maria Souza" \\
        [--url-frontend https://app.escola.com.br]
        Banco VAZIO -> db/base.sql + db/seed.sql + admin inicial (convite) + migrações posteriores à base.
        Tudo da base e do admin numa transação: se algo falha, o banco continua vazio.

    python scripts/migrar.py aplicar [--dsn <DSN>]    Aplica as migrações pendentes, uma transação cada.
    python scripts/migrar.py status  [--dsn <DSN>]    Aplicadas, pendentes e arquivos alterados.

Sem ``--dsn``, usa o PG_DSN do .env. Registro em ``schema_migrations`` (nome, checksum, origem).
Bancos que já existiam antes deste controle (sem ``schema_migrations``) são recusados: a migração
de clientes existentes é tratada caso a caso.

Regras para migrações novas (posteriores à base):
- arquivo ``scripts/migrations/NNN_descricao.sql``, com número maior que o da base;
- SEM ``BEGIN``/``COMMIT``: o migrar.py abre a transação e grava o registro junto;
- idempotente quando possível (``IF NOT EXISTS``), pois a base é regenerada depois.

Também é importável (o Console usa ``criar_banco_novo``, ``aplicar_pendentes`` e ``situacao``).
**Autocontido** (só psycopg2 e argon2-cffi): o Console carrega uma cópia exata deste arquivo, de
db/ e de scripts/migrations/ (nexus-console/console/nexus_db), conferida por teste.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import secrets
import sys
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Dict, List, Optional

import psycopg2
from argon2 import PasswordHasher, Type
from psycopg2.extras import Json, RealDictCursor

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

BASE = RAIZ / "db" / "base.sql"
SEED = RAIZ / "db" / "seed.sql"
MIGRACOES = RAIZ / "scripts" / "migrations"
MARCADOR = "-- inclui-migracoes-ate: "
# Chave do advisory lock: dois migrar.py no mesmo banco não rodam ao mesmo tempo.
_LOCK = 742_150_042
# Só o comando de transação inteiro ("BEGIN;", "COMMIT WORK;", "START TRANSACTION ...;"). O BEGIN que abre
# um bloco PL/pgSQL (DO $$ BEGIN ... END $$) não termina em ";" na mesma linha e não pode ser barrado.
_RE_TRANSACAO = re.compile(
    r"^\s*(BEGIN(\s+(TRANSACTION|WORK))?|START\s+TRANSACTION|COMMIT|ROLLBACK|ABORT)\b[^;\n]*;", re.I | re.M
)

_DDL_CONTROLE = """
CREATE TABLE IF NOT EXISTS public.schema_migrations (
    nome VARCHAR(200) PRIMARY KEY,
    checksum CHAR(64) NOT NULL,
    origem VARCHAR(16) NOT NULL DEFAULT 'arquivo',  -- 'base' = já contida no db/base.sql
    aplicada_em TIMESTAMPTZ NOT NULL DEFAULT now()
)
"""


class ErroMigracao(RuntimeError):
    pass


# Mesmos parâmetros de app/core/security.py (o login do NEXUS confere este hash).
_HASHER = PasswordHasher(time_cost=2, memory_cost=65536, parallelism=2, hash_len=32, type=Type.ID)
# Permissões do primeiro admin (as de scripts/create_admin.py).
PERMISSOES_ADMIN = [
    "p_cadastro", "p_edicao", "p_acomp", "p_vendas", "p_matriculas", "p_matricula_manual",
    "p_ranking", "p_cursos", "p_users", "p_chat", "p_academico", "p_financeiro",
]


def criar_admin_convidado(cur, nome: str, sobrenome: str, email: str, validade_horas: int = 72) -> dict:
    """Cria o primeiro admin sem senha conhecida e devolve o token de convite.

    A senha inicial é um segredo aleatório descartado na hora: o acesso só existe depois que a
    pessoa define a própria senha em /auth/redefinir-senha?token=<token> (mesmo fluxo do convite
    de alunos; o token fica em password_reset como SHA-256, igual a app/core/security.hash_token).
    """
    email_clean = email.strip().lower()
    cur.execute("SELECT id FROM perfis WHERE nome = 'admin'")
    perfil = cur.fetchone()
    if not perfil:
        raise ErroMigracao("Perfil 'admin' inexistente: aplique db/seed.sql antes.")
    perfil_id = perfil["id"] if isinstance(perfil, dict) else perfil[0]

    usuario_id = str(uuid.uuid4())
    cur.execute(
        """
        INSERT INTO usuarios (id, nome, sobrenome, email, senha_hash, senha_algoritmo, perfil_id, status,
                              criado_em, atualizado_em)
        VALUES (%s, %s, %s, %s, %s, 'argon2id', %s, 'ativo', now(), now())
        """,
        (usuario_id, nome.strip(), sobrenome.strip(), email_clean, _HASHER.hash(secrets.token_urlsafe(48)), perfil_id),
    )
    cur.execute(
        "INSERT INTO usuario_permissoes (usuario_id, permissao_id) SELECT %s, id FROM permissoes WHERE chave = ANY(%s)",
        (usuario_id, PERMISSOES_ADMIN),
    )
    token = secrets.token_urlsafe(32)
    cur.execute(
        "INSERT INTO password_reset (usuario_id, token_hash, expira_em, criado_em, atualizado_em) "
        "VALUES (%s, %s, %s, now(), now())",
        (usuario_id, hashlib.sha256(token.encode("utf-8")).hexdigest(),
         datetime.now(timezone.utc) + timedelta(hours=validade_horas)),
    )
    cur.execute(
        """
        INSERT INTO logs_auditoria (usuario_id, acao, entidade, entidade_id, dados_depois, criado_em, atualizado_em)
        VALUES (%s, 'usuario_admin_inicial', 'usuarios', %s, %s, now(), now())
        """,
        (usuario_id, usuario_id, Json({"email": email_clean, "perfil": "admin"})),
    )
    return {"usuario_id": usuario_id, "email": email_clean, "token": token, "validade_horas": validade_horas}


@dataclass
class Situacao:
    aplicadas: List[str] = field(default_factory=list)
    pendentes: List[str] = field(default_factory=list)
    alteradas: List[str] = field(default_factory=list)  # aplicadas cujo arquivo mudou depois


def checksum(conteudo: str) -> str:
    """SHA-256 com quebras de linha normalizadas (o mesmo arquivo dá o mesmo valor no Windows e no Linux)."""
    return hashlib.sha256(conteudo.replace("\r\n", "\n").encode("utf-8")).hexdigest()


def arquivos() -> List[Path]:
    return sorted(MIGRACOES.glob("*.sql"), key=lambda p: p.name)


def ultima_da_base() -> str:
    for linha in BASE.read_text(encoding="utf-8").splitlines()[:10]:
        if linha.startswith(MARCADOR):
            return linha[len(MARCADOR):].strip()
    raise ErroMigracao("db/base.sql sem a linha '-- inclui-migracoes-ate:'")


def _conectar(dsn: str):
    conn = psycopg2.connect(dsn, cursor_factory=RealDictCursor)
    conn.autocommit = False
    return conn


def _tem_tabela(cur, nome: str) -> bool:
    cur.execute("SELECT to_regclass(%s) IS NOT NULL AS existe", (f"public.{nome}",))
    return bool(cur.fetchone()["existe"])


def _banco_vazio(cur) -> bool:
    cur.execute(
        "SELECT count(*) AS n FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
        "WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p', 'v', 'S')"
    )
    return cur.fetchone()["n"] == 0


def _aplicadas(cur) -> Dict[str, str]:
    cur.execute("SELECT nome, checksum FROM public.schema_migrations")
    return {r["nome"]: r["checksum"] for r in cur.fetchall()}


def _com_lock(dsn: str, acao: Callable[[object], object]):
    conn = _conectar(dsn)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT pg_try_advisory_lock(%s) AS ok", (_LOCK,))
            if not cur.fetchone()["ok"]:
                raise ErroMigracao("Outro migrar.py está rodando neste banco. Tente de novo em instantes.")
        conn.commit()
        return acao(conn)
    finally:
        try:
            conn.rollback()
            with conn.cursor() as cur:
                cur.execute("SELECT pg_advisory_unlock(%s)", (_LOCK,))
            conn.commit()
        finally:
            conn.close()


def _situacao(cur) -> Situacao:
    if not _tem_tabela(cur, "schema_migrations"):
        if _banco_vazio(cur):
            raise ErroMigracao("Banco vazio: use 'migrar.py novo' para criar a escola.")
        raise ErroMigracao(
            "Este banco existia antes do controle de migrações (sem schema_migrations). "
            "Bancos existentes são migrados caso a caso; nada foi alterado."
        )
    aplicadas = _aplicadas(cur)
    s = Situacao(aplicadas=sorted(aplicadas))
    for arq in arquivos():
        if arq.name not in aplicadas:
            s.pendentes.append(arq.name)
        elif aplicadas[arq.name] != checksum(arq.read_text(encoding="utf-8")):
            s.alteradas.append(arq.name)
    return s


def situacao(dsn: str) -> Situacao:
    conn = _conectar(dsn)
    try:
        with conn.cursor() as cur:
            return _situacao(cur)
    finally:
        conn.close()


def _aplicar_pendentes(conn, log: Callable[[str], None]) -> List[str]:
    with conn.cursor() as cur:
        s = _situacao(cur)
    conn.commit()
    for nome in s.alteradas:
        log(f"aviso: {nome} foi alterado depois de aplicado (o banco não muda; crie uma migração nova).")
    ultima_aplicada = max(s.aplicadas) if s.aplicadas else ""
    feitas: List[str] = []
    for nome in s.pendentes:
        conteudo = (MIGRACOES / nome).read_text(encoding="utf-8")
        if _RE_TRANSACAO.search(conteudo):
            raise ErroMigracao(
                f"{nome} tem BEGIN/COMMIT. Remova: o migrar.py já roda cada migração numa transação."
            )
        if nome < ultima_aplicada:
            log(f"aviso: {nome} é anterior à última aplicada ({ultima_aplicada}); aplicando assim mesmo.")
        try:
            with conn.cursor() as cur:
                cur.execute(conteudo)
                cur.execute(
                    "INSERT INTO public.schema_migrations (nome, checksum, origem) VALUES (%s, %s, 'arquivo')",
                    (nome, checksum(conteudo)),
                )
            conn.commit()
        except Exception as exc:
            conn.rollback()
            raise ErroMigracao(f"{nome} falhou (nada dela foi gravado): {exc}") from exc
        feitas.append(nome)
        log(f"aplicada: {nome}")
    return feitas


def aplicar_pendentes(dsn: str, log: Callable[[str], None] = print) -> List[str]:
    return _com_lock(dsn, lambda conn: _aplicar_pendentes(conn, log))


@dataclass
class BancoCriado:
    admin_usuario_id: str
    admin_email: str
    convite_token: str
    convite_validade_horas: int
    migracoes_posteriores: List[str]


def criar_banco_novo(
    dsn: str, admin_nome: str, admin_email: str, admin_sobrenome: str = "", log: Callable[[str], None] = print
) -> BancoCriado:
    ultima = ultima_da_base()

    def criar(conn) -> BancoCriado:
        with conn.cursor() as cur:
            if not _banco_vazio(cur):
                raise ErroMigracao("O banco não está vazio. 'novo' só cria escolas em bancos vazios.")
            cur.execute(BASE.read_text(encoding="utf-8"))
            # O pg_dump zera o search_path da sessão; o seed e o restante usam o schema public.
            cur.execute("SET search_path TO public")
            cur.execute(SEED.read_text(encoding="utf-8"))
            cur.execute(_DDL_CONTROLE)
            for arq in arquivos():
                if arq.name <= ultima:
                    cur.execute(
                        "INSERT INTO public.schema_migrations (nome, checksum, origem) VALUES (%s, %s, 'base')",
                        (arq.name, checksum(arq.read_text(encoding="utf-8"))),
                    )
            admin = criar_admin_convidado(cur, admin_nome, admin_sobrenome, admin_email)
        conn.commit()
        log(f"esquema base aplicado (migrações até {ultima}) e admin {admin['email']} criado.")
        posteriores = _aplicar_pendentes(conn, log)
        return BancoCriado(admin["usuario_id"], admin["email"], admin["token"], admin["validade_horas"], posteriores)

    return _com_lock(dsn, criar)


def _dsn(args: argparse.Namespace) -> str:
    if args.dsn:
        return args.dsn
    from app.core.config import settings

    if not settings.PG_DSN:
        sys.exit("Informe --dsn ou configure PG_DSN.")
    return settings.PG_DSN


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="comando", required=True)
    n = sub.add_parser("novo", help="Cria a escola num banco vazio")
    n.add_argument("--dsn")
    n.add_argument("--admin-email", required=True)
    n.add_argument("--admin-nome", required=True, help="Nome completo do primeiro administrador")
    n.add_argument("--url-frontend", help="URL do frontend, para imprimir o link do convite")
    for nome in ("aplicar", "status"):
        sub.add_parser(nome).add_argument("--dsn")
    args = p.parse_args()

    try:
        if args.comando == "novo":
            nome, _, sobrenome = args.admin_nome.strip().partition(" ")
            r = criar_banco_novo(_dsn(args), nome, args.admin_email, sobrenome)
            print(f"\nAdmin: {r.admin_email}. Convite válido por {r.convite_validade_horas}h.")
            if args.url_frontend:
                print(f"Link para definir a senha: {args.url_frontend.rstrip('/')}/auth/redefinir-senha?token={r.convite_token}")
            else:
                print(f"Token para definir a senha (tela Redefinir senha): {r.convite_token}")
        elif args.comando == "aplicar":
            feitas = aplicar_pendentes(_dsn(args))
            print(f"{len(feitas)} migração(ões) aplicada(s)." if feitas else "Nenhuma migração pendente.")
        else:
            s = situacao(_dsn(args))
            print(f"Aplicadas: {len(s.aplicadas)} (última: {s.aplicadas[-1] if s.aplicadas else '-'})")
            print(f"Pendentes: {', '.join(s.pendentes) or 'nenhuma'}")
            if s.alteradas:
                print(f"Alteradas depois de aplicadas: {', '.join(s.alteradas)}")
    except ErroMigracao as exc:
        sys.exit(f"Erro: {exc}")


if __name__ == "__main__":
    main()
