"""Logos e ícones da instalação: validação, geração de tamanhos e armazenamento.

Os arquivos são gravados com o hash do conteúdo no nome (``logo-<hash>.png``), então podem ser
servidos com cache imutável: trocar o logo gera outro nome e outra URL.
Armazenamento igual ao das fotos de perfil: Blob privado em produção, ``uploads/`` em dev.
"""
from __future__ import annotations

import hashlib
import io
import logging
import re
import warnings
from pathlib import Path
from typing import Dict, Tuple

from fastapi import HTTPException, status
from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.config import settings
from app.modules.instalacao.schemas import NOME_ASSET

logger = logging.getLogger(__name__)

MAX_BYTES = 4 * 1024 * 1024
MAX_PIXELS = 4096 * 4096
FORMATOS = {"PNG", "JPEG", "WEBP"}
DIRETORIO = Path(__file__).resolve().parents[3] / "uploads" / "instalacao"
_PREFIXO_BLOB = "instalacao"
_RE_NOME = re.compile(NOME_ASSET)
_MEDIA = {"png": "image/png", "ico": "image/x-icon"}

# Ícones gerados a partir do ícone quadrado: chave -> (lado, fundo sólido?, margem para "maskable")
ICONES: Dict[str, Tuple[int, bool, float]] = {
    "favicon-16": (16, False, 0.0),
    "favicon-32": (32, False, 0.0),
    "favicon-64": (64, False, 0.0),
    "apple-touch": (180, True, 0.08),
    "icon-192": (192, False, 0.0),
    "icon-512": (512, False, 0.0),
    "maskable-512": (512, True, 0.2),
}


def _usa_blob() -> bool:
    return settings.ENVIRONMENT.lower() == "production"


def _abrir(conteudo: bytes) -> Image.Image:
    if not conteudo:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Arquivo vazio.")
    if len(conteudo) > MAX_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, detail="A imagem deve ter no máximo 4 MB.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            origem = Image.open(io.BytesIO(conteudo))
            if origem.format not in FORMATOS:
                raise HTTPException(
                    status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail="Envie uma imagem PNG, JPEG ou WebP."
                )
            if origem.width * origem.height > MAX_PIXELS:
                raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, detail="A imagem excede a resolução máxima.")
            origem.verify()
        imagem = Image.open(io.BytesIO(conteudo))
        imagem = ImageOps.exif_transpose(imagem)
        return imagem.convert("RGBA")
    except HTTPException:
        raise
    except (Image.DecompressionBombError, Image.DecompressionBombWarning, UnidentifiedImageError, OSError, ValueError):
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail="O arquivo não é uma imagem válida.") from None


def _png(imagem: Image.Image) -> bytes:
    saida = io.BytesIO()
    imagem.save(saida, format="PNG", optimize=True)
    return saida.getvalue()


def _hash(conteudo: bytes) -> str:
    return hashlib.sha256(conteudo).hexdigest()[:16]


def _quadrado(imagem: Image.Image) -> Image.Image:
    """Centraliza a arte num quadrado transparente (sem cortar)."""
    lado = max(imagem.size)
    tela = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    tela.paste(imagem, ((lado - imagem.width) // 2, (lado - imagem.height) // 2), imagem)
    return tela


def _cor(hexa: str) -> Tuple[int, int, int, int]:
    if not re.fullmatch(r"#[0-9A-Fa-f]{6}", hexa or ""):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Cor de fundo inválida (use #RRGGBB).")
    return int(hexa[1:3], 16), int(hexa[3:5], 16), int(hexa[5:7], 16), 255


def _icone(base: Image.Image, lado: int, fundo: Tuple[int, int, int, int], solido: bool, margem: float) -> Image.Image:
    interno = max(1, round(lado * (1 - 2 * margem)))
    arte = base.resize((interno, interno), Image.Resampling.LANCZOS)
    tela = Image.new("RGBA", (lado, lado), fundo if solido else (0, 0, 0, 0))
    deslocamento = (lado - interno) // 2
    tela.paste(arte, (deslocamento, deslocamento), arte)
    return tela


def preparar_logo(conteudo: bytes) -> Tuple[str, bytes]:
    """Logo horizontal: limita a 1200x400 mantendo proporção e transparência."""
    imagem = _abrir(conteudo)
    imagem.thumbnail((1200, 400), Image.Resampling.LANCZOS)
    dados = _png(imagem)
    return _hash(dados), dados


def preparar_icones(conteudo: bytes, fundo_hex: str) -> Dict[str, bytes]:
    """Ícone quadrado -> favicons, apple-touch, PWA (192/512) e maskable; mais o favicon.ico."""
    fundo = _cor(fundo_hex)
    base = _quadrado(_abrir(conteudo))
    if base.width < 192:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail="O ícone deve ter pelo menos 192×192 pixels.")
    base = base.resize((1024, 1024), Image.Resampling.LANCZOS) if base.width > 1024 else base
    arquivos = {chave: _png(_icone(base, lado, fundo, solido, margem)) for chave, (lado, solido, margem) in ICONES.items()}
    ico = io.BytesIO()
    base.save(ico, format="ICO", sizes=[(16, 16), (32, 32), (48, 48)])
    arquivos["favicon"] = ico.getvalue()
    return arquivos


def nome_asset(tipo: str, conteudo: bytes, extensao: str = "png") -> str:
    return f"{tipo}-{_hash(conteudo)}.{extensao}"


async def gravar(nome: str, conteudo: bytes) -> None:
    if not _RE_NOME.fullmatch(nome):
        raise ValueError("Nome de asset inválido")
    if _usa_blob():
        from app.core.file_storage import gravar_blob_privado

        # Nome = hash do conteúdo: republicar o mesmo logo regrava o mesmo arquivo (o Blob recusaria sem isso).
        await gravar_blob_privado(f"{_PREFIXO_BLOB}/{nome}", conteudo, media_type(nome), sobrescrever=True)
        return
    DIRETORIO.mkdir(parents=True, exist_ok=True)
    temporario = DIRETORIO / f".{nome}.tmp"
    temporario.write_bytes(conteudo)
    temporario.replace(DIRETORIO / nome)


async def ler(nome: str) -> bytes:
    if not _RE_NOME.fullmatch(nome):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Arquivo não encontrado.")
    if _usa_blob():
        from vercel import blob

        try:
            return (await blob.get_blob(f"{_PREFIXO_BLOB}/{nome}", access="private")).body
        except blob.BlobNotFoundError:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Arquivo não encontrado.") from None
    try:
        return (DIRETORIO / nome).read_bytes()
    except FileNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Arquivo não encontrado.") from None


def media_type(nome: str) -> str:
    return _MEDIA[nome.rsplit(".", 1)[-1]]
