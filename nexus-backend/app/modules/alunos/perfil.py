"""Rotas self-service do perfil do aluno."""
from __future__ import annotations

import io
import json
import logging
import re
import uuid
import warnings
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from fastapi.responses import Response
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from psycopg2.errors import UniqueViolation
from vercel import blob

from app.core.endereco import validar_endereco
from app.core.config import settings
from app.core.database import get_db_cursor
from app.core.file_storage import gravar_blob_privado
from app.modules.auth.dependencies import exigir_login_completo, get_client_ip, get_current_user, require_role
from app.modules.auth.schemas import UserResponse

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/alunos",
    tags=["Perfil do Aluno"],
    dependencies=[Depends(require_role(["aluno"]))],
)

PHOTO_DIRECTORY = Path(__file__).resolve().parents[3] / "uploads" / "profile_photos"
PHOTO_URL = "/alunos/meu-perfil/foto"
MAX_PHOTO_BYTES = 4 * 1024 * 1024
MAX_PHOTO_PIXELS = 20_000_000
PHOTO_FORMATS = {
    "image/jpeg": "JPEG",
    "image/png": "PNG",
    "image/webp": "WEBP",
}
PHOTO_EXTENSIONS = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}
_PHOTO_FILENAME = re.compile(r"^[a-f0-9]{32}\.(?:jpg|png|webp)$")
PHOTO_MEDIA_TYPES = {
    "jpg": "image/jpeg",
    "png": "image/png",
    "webp": "image/webp",
}

_PROFILE_FIELDS = """
    id, nome, sobrenome, email, telefone, celular, foto_url,
    cep, logradouro, numero, complemento, bairro, cidade, uf, pais
"""


class EnderecoAluno(BaseModel):
    cep: Optional[str] = None
    logradouro: Optional[str] = None
    numero: Optional[str] = None
    complemento: Optional[str] = None
    bairro: Optional[str] = None
    cidade: Optional[str] = None
    uf: Optional[str] = None
    pais: str = "BR"


class PerfilAlunoResponse(BaseModel):
    id: str
    nome: str
    sobrenome: Optional[str] = None
    email: Optional[EmailStr] = None
    telefone: Optional[str] = None
    celular: Optional[str] = None
    foto_url: Optional[str] = None
    endereco: EnderecoAluno


class PerfilAlunoUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    telefone: Optional[str] = Field(default=None, max_length=64)
    celular: Optional[str] = Field(default=None, max_length=64)
    cep: Optional[str] = Field(default=None, max_length=16)
    logradouro: Optional[str] = Field(default=None, max_length=255)
    numero: Optional[str] = Field(default=None, max_length=32)
    complemento: Optional[str] = Field(default=None, max_length=255)
    bairro: Optional[str] = Field(default=None, max_length=255)
    cidade: Optional[str] = Field(default=None, max_length=255)
    uf: Optional[str] = Field(default=None, max_length=60)  # UF no Brasil; estado/província no exterior
    pais: str = Field(default="BR", max_length=2)


class FotoAlunoResponse(BaseModel):
    foto_url: str


def _stored_photo_path(filename: Optional[str]) -> Optional[Path]:
    if not filename or not _PHOTO_FILENAME.fullmatch(filename):
        return None
    return PHOTO_DIRECTORY / filename


def _uses_blob_storage() -> bool:
    return settings.ENVIRONMENT.lower() == "production"


def _blob_photo_path(filename: str) -> str:
    if not _PHOTO_FILENAME.fullmatch(filename):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Foto de perfil não encontrada",
        )
    return f"profile_photos/{filename}"


def _photo_media_type(filename: Optional[str]) -> str:
    photo_path = _stored_photo_path(filename)
    if not photo_path:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Foto de perfil não encontrada",
        )
    return PHOTO_MEDIA_TYPES[photo_path.suffix[1:]]


def _prepare_photo(content: bytes, content_type: str) -> tuple[bytes, str]:
    expected_format = PHOTO_FORMATS.get(content_type.lower())
    if not expected_format:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Formato inválido. Envie uma imagem JPEG, PNG ou WebP.",
        )

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            source = Image.open(io.BytesIO(content))
            if source.format != expected_format:
                raise HTTPException(
                    status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                    detail="O conteúdo da imagem não corresponde ao formato informado.",
                )
            if source.width * source.height > MAX_PHOTO_PIXELS:
                raise HTTPException(
                    status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                    detail="A imagem excede a resolução máxima permitida.",
                )
            source.verify()

        with Image.open(io.BytesIO(content)) as source:
            image = ImageOps.exif_transpose(source)
            image.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
            if expected_format == "JPEG":
                image = image.convert("RGB")
            elif expected_format == "PNG" and image.mode not in ("RGB", "RGBA", "L", "LA", "P"):
                image = image.convert("RGBA")
            elif expected_format == "WEBP" and image.mode not in ("RGB", "RGBA"):
                image = image.convert("RGBA")

            output = io.BytesIO()
            image.save(output, format=expected_format, optimize=True)
            return output.getvalue(), PHOTO_EXTENSIONS[expected_format]
    except HTTPException:
        raise
    except (
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
        UnidentifiedImageError,
        OSError,
        ValueError,
    ) as exc:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="O arquivo enviado não é uma imagem válida.",
        ) from exc


async def _write_photo(content: bytes, extension: str) -> str:
    filename = f"{uuid.uuid4().hex}.{extension}"
    if _uses_blob_storage():
        await gravar_blob_privado(_blob_photo_path(filename), content, PHOTO_MEDIA_TYPES[extension])
        return filename

    PHOTO_DIRECTORY.mkdir(parents=True, exist_ok=True)
    destination = PHOTO_DIRECTORY / filename
    temporary = PHOTO_DIRECTORY / f".{filename}.tmp"
    try:
        temporary.write_bytes(content)
        temporary.replace(destination)
    except OSError:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            logger.exception("Não foi possível limpar foto temporária")
        raise
    return filename


async def _read_photo(filename: Optional[str]) -> bytes:
    if not filename or not _PHOTO_FILENAME.fullmatch(filename):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Foto de perfil não encontrada",
        )
    photo_path = PHOTO_DIRECTORY / filename

    if _uses_blob_storage():
        try:
            result = await blob.get_blob(_blob_photo_path(filename), access="private")
        except blob.BlobNotFoundError:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Foto de perfil não encontrada",
            ) from None
        return result.body

    try:
        return photo_path.read_bytes()
    except FileNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Foto de perfil não encontrada",
        ) from None


async def _remove_photo(filename: Optional[str]) -> None:
    if not filename or not _PHOTO_FILENAME.fullmatch(filename):
        return
    path = PHOTO_DIRECTORY / filename
    if _uses_blob_storage():
        try:
            await blob.delete_blob(_blob_photo_path(filename))
        except blob.BlobError:
            logger.warning(
                "Não foi possível remover foto antiga do aluno: %s",
                filename,
                exc_info=True,
            )
        return
    try:
        path.unlink(missing_ok=True)
    except OSError:
        logger.warning("Não foi possível remover foto antiga do aluno: %s", path.name)


def _profile_response(row: dict) -> PerfilAlunoResponse:
    filename = row.get("foto_url")
    photo_path = _stored_photo_path(filename)
    photo_exists = bool(
        photo_path
        and (_uses_blob_storage() or photo_path.is_file())
    )
    return PerfilAlunoResponse(
        id=str(row["id"]),
        nome=row.get("nome") or "",
        sobrenome=row.get("sobrenome"),
        email=row["email"],
        telefone=row.get("telefone"),
        celular=row.get("celular"),
        foto_url=(
            f"{PHOTO_URL}?v={filename}"
            if photo_exists
            else None
        ),
        endereco=EnderecoAluno(
            cep=row.get("cep"),
            logradouro=row.get("logradouro"),
            numero=row.get("numero"),
            complemento=row.get("complemento"),
            bairro=row.get("bairro"),
            cidade=row.get("cidade"),
            uf=row.get("uf"),
            pais=row.get("pais") or "BR",
        ),
    )


@router.get("/meu-perfil", response_model=PerfilAlunoResponse)
async def get_meu_perfil(
    current_user: UserResponse = Depends(get_current_user),
) -> PerfilAlunoResponse:
    with get_db_cursor() as cur:
        cur.execute(
            f"SELECT {_PROFILE_FIELDS} FROM usuarios WHERE id = %s",
            (current_user.id,),
        )
        row = cur.fetchone()

    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Perfil do aluno não encontrado",
        )
    return _profile_response(dict(row))


@router.get("/meu-perfil/foto")
async def get_meu_perfil_foto(
    current_user: UserResponse = Depends(get_current_user),
) -> Response:
    with get_db_cursor() as cur:
        cur.execute(
            "SELECT foto_url FROM usuarios WHERE id = %s",
            (current_user.id,),
        )
        row = cur.fetchone()

    filename = row.get("foto_url") if row else None
    content = await _read_photo(filename)
    return Response(
        content=content,
        media_type=_photo_media_type(filename),
        headers={"Cache-Control": "private, no-store"},
    )


async def salvar_foto_usuario(usuario_id: str, foto: UploadFile, ip: Optional[str]) -> str:
    """Valida, grava e liga a foto ao usuário (qualquer perfil); devolve o nome do arquivo novo."""
    content = await foto.read(MAX_PHOTO_BYTES + 1)
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selecione uma imagem para enviar.",
        )
    if len(content) > MAX_PHOTO_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="A imagem deve ter no máximo 4 MB.",
        )

    processed_content, extension = _prepare_photo(content, foto.content_type or "")
    new_filename = await _write_photo(processed_content, extension)
    previous_filename: Optional[str] = None
    try:
        with get_db_cursor() as cur:
            cur.execute(
                "SELECT foto_url FROM usuarios WHERE id = %s FOR UPDATE",
                (usuario_id,),
            )
            previous = cur.fetchone()
            if not previous:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Usuário não encontrado",
                )
            previous_filename = previous.get("foto_url")

            cur.execute(
                """
                UPDATE usuarios SET foto_url = %s, atualizado_em = now()
                WHERE id = %s
                """,
                (new_filename, usuario_id),
            )
            cur.execute(
                """
                INSERT INTO logs_auditoria (
                    usuario_id, acao, entidade, entidade_id, dados_depois,
                    ip, criado_em, atualizado_em
                ) VALUES (%s, %s, %s, %s, %s, %s, now(), now())
                """,
                (
                    usuario_id,
                    "perfil_foto_atualizada",
                    "usuarios",
                    usuario_id,
                    json.dumps({"foto_url": PHOTO_URL}),
                    ip,
                ),
            )
    except Exception:
        await _remove_photo(new_filename)
        raise

    if previous_filename != new_filename:
        await _remove_photo(previous_filename)
    return new_filename


@router.post("/meu-perfil/foto", response_model=FotoAlunoResponse, dependencies=[Depends(exigir_login_completo)])
async def upload_meu_perfil_foto(
    request: Request,
    foto: UploadFile = File(...),
    current_user: UserResponse = Depends(get_current_user),
) -> FotoAlunoResponse:
    new_filename = await salvar_foto_usuario(current_user.id, foto, get_client_ip(request))
    return FotoAlunoResponse(foto_url=f"{PHOTO_URL}?v={new_filename}")


@router.put("/meu-perfil", response_model=PerfilAlunoResponse, dependencies=[Depends(exigir_login_completo)])
async def update_meu_perfil(
    dados: PerfilAlunoUpdate,
    request: Request,
    current_user: UserResponse = Depends(get_current_user),
) -> PerfilAlunoResponse:
    values = dados.model_dump()
    values["email"] = str(dados.email).strip().lower()
    for key, value in values.items():
        if isinstance(value, str):
            values[key] = value.strip() or None
    for field, expected_length, label in (
        ("telefone", 11, "O telefone"),
        ("celular", 11, "O celular"),
    ):
        value = values[field]
        if value is None:
            continue
        digits = re.sub(r"\D", "", value)
        if len(digits) != expected_length:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"{label} deve conter {expected_length} dígitos",
            )
        values[field] = digits
    if values["email"] is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="O e-mail é obrigatório",
        )
    try:
        values["pais"], values["cep"], values["uf"] = validar_endereco(values["pais"], values["cep"], values["uf"])
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc))

    try:
        with get_db_cursor() as cur:
            cur.execute(
                f"SELECT {_PROFILE_FIELDS} FROM usuarios WHERE id = %s",
                (current_user.id,),
            )
            previous = cur.fetchone()
            if not previous:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Perfil do aluno não encontrado",
                )

            cur.execute(
                """
                SELECT id FROM usuarios
                WHERE lower(email) = lower(%s) AND id <> %s
                LIMIT 1
                """,
                (values["email"], current_user.id),
            )
            if cur.fetchone():
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Este e-mail já está em uso",
                )

            cur.execute(
                """
                UPDATE usuarios
                SET email = %s, telefone = %s, celular = %s, cep = %s,
                    logradouro = %s, numero = %s, complemento = %s,
                    bairro = %s, cidade = %s, uf = %s, pais = %s, atualizado_em = now()
                WHERE id = %s
                RETURNING id, nome, sobrenome, email, telefone, celular,
                          foto_url, cep, logradouro, numero, complemento,
                          bairro, cidade, uf, pais
                """,
                (
                    values["email"],
                    values["telefone"],
                    values["celular"],
                    values["cep"],
                    values["logradouro"],
                    values["numero"],
                    values["complemento"],
                    values["bairro"],
                    values["cidade"],
                    values["uf"],
                    values["pais"],
                    current_user.id,
                ),
            )
            updated = cur.fetchone()
            if not updated:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Perfil do aluno não encontrado",
                )

            cur.execute(
                """
                INSERT INTO logs_auditoria (
                    usuario_id, acao, entidade, entidade_id, dados_antes,
                    dados_depois, ip, criado_em, atualizado_em
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, now(), now())
                """,
                (
                    current_user.id,
                    "perfil_atualizado",
                    "usuarios",
                    current_user.id,
                    json.dumps({
                        key: previous.get(key)
                        for key in values
                    }, default=str),
                    json.dumps({
                        key: updated.get(key)
                        for key in values
                    }, default=str),
                    get_client_ip(request),
                ),
            )
    except UniqueViolation as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Este e-mail já está em uso",
        ) from exc

    return _profile_response(dict(updated))
