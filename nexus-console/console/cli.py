"""Comandos de administração do Console.

    python -m console.cli gerar-chaves        Par Ed25519 (privada -> CONSOLE_PRIVATE_KEY; pública -> clientes)
                                             e uma CONSOLE_SECRETS_KEY nova.
    python -m console.cli preparar-banco      Cria/atualiza as tabelas do Console (idempotente; o Console
                                              também faz isso sozinho na primeira consulta após um deploy).
    python -m console.cli criar-operador --nome "Nome" --email x@y.com
                                             Pede a senha (ou lê de CONSOLE_NOVA_SENHA) e imprime o segredo TOTP.
    python -m console.cli sincronizar-nexus  Copia base, migrações, migrar.py e catálogo do nexus-backend.
    python -m console.cli verificar-provedores
                                             Confere os tokens da Neon e da Vercel (só leitura).
"""
from __future__ import annotations

import argparse
import base64
import getpass
import os
import sys

from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


def gerar_chaves(_: argparse.Namespace) -> None:
    privada = Ed25519PrivateKey.generate()
    bruta = privada.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw,
                                  serialization.NoEncryption())
    print("CONSOLE_PRIVATE_KEY (secreta, só no Console):")
    print(base64.b64encode(bruta).decode())
    print("\nCONSOLE_PUBLIC_KEY (configure na API de cada cliente):")
    print(base64.b64encode(privada.public_key().public_bytes_raw()).decode())
    print("\nCONSOLE_SECRETS_KEY (secreta, só no Console):")
    print(Fernet.generate_key().decode())


def preparar_banco(_: argparse.Namespace) -> None:
    from console.db import preparar_banco as preparar

    preparar()
    print("Banco do Console pronto.")


def criar_operador(args: argparse.Namespace) -> None:
    from console import repositorio as repo
    from console.seguranca import cifrar, hash_senha, novo_segredo_totp, uri_totp

    if repo.operador_por_email(args.email):
        sys.exit("Já existe um operador com esse e-mail.")
    senha = os.getenv("CONSOLE_NOVA_SENHA") or getpass.getpass("Senha (mín. 12 caracteres): ")
    try:
        senha_hash = hash_senha(senha)
    except ValueError as exc:
        sys.exit(str(exc))
    segredo = novo_segredo_totp()
    repo.criar_operador(args.nome, args.email, senha_hash, cifrar(segredo))
    repo.auditar(None, "operador_criado", None, {"email": args.email.strip().lower(), "via": "cli"})
    print(f"Operador {args.email} criado.")
    print("Cadastre no app autenticador (Google Authenticator, 1Password, Authy...):")
    print(f"  segredo: {segredo}")
    print(f"  ou URI:  {uri_totp(segredo, args.email.strip().lower())}")


def sincronizar_nexus(_: argparse.Namespace) -> None:
    from console.nexus_db import sincronizar

    mudou = sincronizar()
    print("\n".join(mudou) if mudou else "Cópia do NEXUS já estava em dia.")


def verificar_provedores(_: argparse.Namespace) -> None:
    import asyncio

    from console.jobs import provedores
    from console.rotas_jobs import pendencias_provedores

    faltando = pendencias_provedores()
    if faltando:
        print(f"Falta configurar: {', '.join(faltando)}")
    neon, vercel = provedores()
    for nome, api in (("Neon", neon), ("Vercel", vercel)):
        try:
            asyncio.run(api.conferir_credenciais())
            print(f"{nome}: credenciais OK")
        except Exception as exc:  # noqa: BLE001
            print(f"{nome}: {exc}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="comando", required=True)
    sub.add_parser("gerar-chaves").set_defaults(func=gerar_chaves)
    sub.add_parser("preparar-banco").set_defaults(func=preparar_banco)
    sub.add_parser("sincronizar-nexus").set_defaults(func=sincronizar_nexus)
    sub.add_parser("verificar-provedores").set_defaults(func=verificar_provedores)
    c = sub.add_parser("criar-operador")
    c.add_argument("--nome", required=True)
    c.add_argument("--email", required=True)
    c.set_defaults(func=criar_operador)
    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
