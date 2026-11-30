"""Publica a configuração white-label numa instalação (faz o papel do Console até ele existir).

Uso:
    # 1) Uma vez: gera o par de chaves do Console.
    python scripts/publicar_config.py gerar-chaves
       -> guarde a PRIVADA num cofre (variável CONSOLE_PRIVATE_KEY de quem publica);
       -> configure a PÚBLICA na API do cliente: CONSOLE_PUBLIC_KEY (+ INSTALACAO_ID).

    # 2) Publicar marca/tema/módulos (e, opcionalmente, logos e ícone):
    set CONSOLE_PRIVATE_KEY=...      (PowerShell: $env:CONSOLE_PRIVATE_KEY="...")
    python scripts/publicar_config.py publicar --api https://api.escola.com.br --instalacao escola-aurora \\
        --config aurora.json --logo logo.png --logo-negativo logo-claro.png --icone icone.png

    # 3) Conferir:
    python scripts/publicar_config.py status --api https://api.escola.com.br --instalacao escola-aurora

O JSON segue ``InstalacaoConfig`` (app/modules/instalacao/schemas.py); campos omitidos usam o
padrão. A versão é a atual + 1 quando não informada. A chave privada só é lida do ambiente,
nunca da linha de comando (não fica no histórico do terminal).
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, Optional

import httpx
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.modules.instalacao.assinatura import assinar  # noqa: E402
from app.modules.instalacao.schemas import InstalacaoConfig  # noqa: E402


def _chave_privada() -> Ed25519PrivateKey:
    bruto = os.getenv("CONSOLE_PRIVATE_KEY", "").strip()
    if not bruto:
        sys.exit("Defina CONSOLE_PRIVATE_KEY (base64 da chave privada gerada por 'gerar-chaves').")
    return Ed25519PrivateKey.from_private_bytes(base64.b64decode(bruto, validate=True))


def _requisicao(
    cliente: httpx.Client, chave: Ed25519PrivateKey, instalacao: str, metodo: str, caminho: str,
    corpo: bytes = b"", content_type: str = "application/json", params: Optional[Dict[str, str]] = None,
) -> httpx.Response:
    headers = assinar(chave, instalacao, metodo, caminho, corpo)
    if corpo:
        headers["Content-Type"] = content_type
    resposta = cliente.request(metodo, caminho, content=corpo or None, headers=headers, params=params)
    if resposta.status_code >= 400:
        sys.exit(f"{metodo} {caminho} -> HTTP {resposta.status_code}: {resposta.text}")
    return resposta


def gerar_chaves(_: argparse.Namespace) -> None:
    privada = Ed25519PrivateKey.generate()
    from cryptography.hazmat.primitives import serialization

    priv = privada.private_bytes(
        serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption()
    )
    pub = privada.public_key().public_bytes_raw()
    print("CONSOLE_PRIVATE_KEY (secreta; só para quem publica):")
    print(base64.b64encode(priv).decode())
    print()
    print("CONSOLE_PUBLIC_KEY (configure na API de cada cliente):")
    print(base64.b64encode(pub).decode())


def publicar(args: argparse.Namespace) -> None:
    chave = _chave_privada()
    dados: Dict[str, Any] = json.loads(Path(args.config).read_text(encoding="utf-8"))
    with httpx.Client(base_url=args.api.rstrip("/"), timeout=60) as cliente:
        logos = dict(dados.get("logos") or {})
        for campo, arquivo in (("logo", args.logo), ("logo_negativo", args.logo_negativo)):
            if arquivo:
                r = _requisicao(cliente, chave, args.instalacao, "PUT", f"/instalacao/assets/{campo}",
                                Path(arquivo).read_bytes(), "application/octet-stream")
                logos[campo] = r.json()["arquivo"]
                print(f"{campo}: {logos[campo]}")
        if args.icone:
            fundo = (dados.get("tema") or {}).get("padrao") == "claro" and "#F3EFE6" or "#0B0F19"
            r = _requisicao(cliente, chave, args.instalacao, "PUT", "/instalacao/assets/icone",
                            Path(args.icone).read_bytes(), "application/octet-stream", params={"fundo": fundo})
            logos["icones"] = r.json()["icones"]
            print(f"ícones: {len(logos['icones'])} gerados")
        dados["logos"] = logos

        if not dados.get("versao"):
            atual = cliente.get("/instalacao/config").json().get("versao", 0)
            dados["versao"] = int(atual) + 1
        # Valida localmente antes de enviar (mesmas regras da instalação).
        corpo = InstalacaoConfig.model_validate(dados).model_dump_json().encode()
        r = _requisicao(cliente, chave, args.instalacao, "PUT", "/instalacao/config", corpo)
        publica = r.json()
        print(f"Publicada a versão {publica['versao']}: {publica['marca']['nome']} (edição {publica['edicao_nome']}).")
        print("Lembrete: gere um novo deploy do frontend para atualizar favicon, ícones do app e título.")


def status(args: argparse.Namespace) -> None:
    chave = _chave_privada()
    with httpx.Client(base_url=args.api.rstrip("/"), timeout=30) as cliente:
        print(json.dumps(_requisicao(cliente, chave, args.instalacao, "GET", "/instalacao/status").json(),
                         indent=2, ensure_ascii=False, default=str))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="comando", required=True)
    sub.add_parser("gerar-chaves", help="Gera o par de chaves Ed25519 do Console").set_defaults(func=gerar_chaves)

    p = sub.add_parser("publicar", help="Envia logos/ícone e publica a configuração")
    p.add_argument("--api", required=True, help="URL pública da API do cliente")
    p.add_argument("--instalacao", required=True, help="INSTALACAO_ID configurado na API do cliente")
    p.add_argument("--config", required=True, help="Arquivo JSON da configuração")
    p.add_argument("--logo", help="Logo horizontal para o tema escuro (PNG/JPEG/WebP)")
    p.add_argument("--logo-negativo", dest="logo_negativo", help="Logo para o tema claro")
    p.add_argument("--icone", help="Ícone quadrado (mín. 192x192) para favicon e app")
    p.set_defaults(func=publicar)

    s = sub.add_parser("status", help="Versões e migrações da instalação")
    s.add_argument("--api", required=True)
    s.add_argument("--instalacao", required=True)
    s.set_defaults(func=status)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
