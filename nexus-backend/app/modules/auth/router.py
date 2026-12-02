"""Rotas HTTP da API de Autenticação do NEXUS 2.0."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials
from fastapi.responses import Response

from app.modules.auth.dependencies import (
    get_auth_service,
    get_client_ip,
    get_current_user,
    security_bearer,
)
from app.modules.auth.schemas import (
    ForgotPasswordRequest,
    LoginLicencaRequest,
    LoginRequest,
    LoginResponse,
    LogoutRequest,
    MessageResponse,
    RefreshTokenRequest,
    RefreshTokenResponse,
    ResetPasswordRequest,
    UserResponse,
)
from app.modules.auth.service import AuthService

router = APIRouter(prefix="/auth", tags=["Autenticação"])


@router.post(
    "/login",
    response_model=LoginResponse,
    summary="Efetua login do usuário",
    description="Valida credenciais, efetua lazy rehash se legado, checa tentativas e retorna tokens de acesso e refresh.",
)
async def login(
    dados: LoginRequest,
    request: Request,
    service: AuthService = Depends(get_auth_service),
) -> LoginResponse:
    client_ip = get_client_ip(request)
    return service.login(
        email=dados.email,
        senha=dados.senha,
        client_ip=client_ip,
    )


@router.post(
    "/login-licenca",
    response_model=LoginResponse,
    summary="Login do aluno pelo número da licença (cartão de acesso)",
)
async def login_licenca(
    dados: LoginLicencaRequest,
    request: Request,
    service: AuthService = Depends(get_auth_service),
) -> LoginResponse:
    return service.login_licenca(dados.numero, client_ip=get_client_ip(request))


@router.post(
    "/refresh",
    response_model=RefreshTokenResponse,
    summary="Rotaciona o refresh token e emite novo access token",
    description="Valida o refresh token atual, revoga-o e emite um novo par de tokens (uso único).",
)
async def refresh(
    dados: RefreshTokenRequest,
    request: Request,
    service: AuthService = Depends(get_auth_service),
) -> RefreshTokenResponse:
    client_ip = get_client_ip(request)
    return service.refresh(
        refresh_token_str=dados.refresh_token,
        client_ip=client_ip,
    )


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Encerra sessão e revoga refresh token",
    description="Revoga o refresh token informado no corpo ou a sessão ativa.",
)
async def logout(
    request: Request,
    dados: Optional[LogoutRequest] = None,
    auth_header: Optional[HTTPAuthorizationCredentials] = Depends(security_bearer),
    service: AuthService = Depends(get_auth_service),
) -> MessageResponse:
    client_ip = get_client_ip(request)
    refresh_token = dados.refresh_token if dados else None

    # Tenta extrair ID do usuário logado se token access estiver presente
    current_user_id = None
    if auth_header and auth_header.credentials:
        try:
            from app.core.security import decode_access_token
            payload = decode_access_token(auth_header.credentials)
            if payload and payload.get("sub"):
                current_user_id = str(payload["sub"])
        except Exception:
            pass

    resultado = service.logout(
        refresh_token_str=refresh_token,
        current_user_id=current_user_id,
        client_ip=client_ip,
    )
    return MessageResponse(message=resultado["message"])


@router.post(
    "/esqueci-senha",
    response_model=MessageResponse,
    summary="Solicita recuperação de senha",
    description="Gera token temporário e envia e-mail com instruções em português.",
)
async def forgot_password(
    dados: ForgotPasswordRequest,
    request: Request,
    service: AuthService = Depends(get_auth_service),
) -> MessageResponse:
    client_ip = get_client_ip(request)
    resultado = service.forgot_password(email=dados.email, client_ip=client_ip)
    return MessageResponse(message=resultado["message"])


@router.post(
    "/redefinir-senha",
    response_model=MessageResponse,
    summary="Redefine a senha com token de validação",
    description="Valida o token de recuperação e define uma nova senha em Argon2id.",
)
async def reset_password(
    dados: ResetPasswordRequest,
    request: Request,
    service: AuthService = Depends(get_auth_service),
) -> MessageResponse:
    client_ip = get_client_ip(request)
    resultado = service.reset_password(
        token=dados.token,
        nova_senha=dados.nova_senha,
        client_ip=client_ip,
    )
    return MessageResponse(message=resultado["message"])


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Dados do usuário logado",
    description="Retorna informações completas do usuário autenticado, seu perfil e lista de permissões.",
)
async def get_me(
    current_user: UserResponse = Depends(get_current_user),
) -> UserResponse:
    return current_user


@router.get(
    "/me/foto",
    summary="Retorna a foto do próprio usuário autenticado",
)
async def get_my_photo(
    current_user: UserResponse = Depends(get_current_user),
) -> Response:
    from app.modules.alunos import perfil as perfil_aluno

    with perfil_aluno.get_db_cursor() as cur:
        cur.execute(
            "SELECT foto_url FROM usuarios WHERE id = %s",
            (current_user.id,),
        )
        row = cur.fetchone()

    filename = row.get("foto_url") if row else None
    content = await perfil_aluno._read_photo(filename)
    return Response(
        content=content,
        media_type=perfil_aluno._photo_media_type(filename),
        headers={"Cache-Control": "private, no-store"},
    )


@router.get(
    "/usuarios/{usuario_id}/foto",
    summary="Retorna a foto de perfil de um usuário (avatar em Chat, listas etc.)",
)
async def get_usuario_foto(
    usuario_id: str,
    current_user: UserResponse = Depends(get_current_user),
) -> Response:
    """Disponível a qualquer usuário logado; 404 quando o usuário não tem foto."""
    import uuid

    from app.modules.alunos import perfil as perfil_aluno

    try:
        uuid.UUID(usuario_id)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Foto de perfil não encontrada")

    with perfil_aluno.get_db_cursor() as cur:
        cur.execute("SELECT foto_url FROM usuarios WHERE id = %s", (usuario_id,))
        row = cur.fetchone()

    filename = row.get("foto_url") if row else None
    content = await perfil_aluno._read_photo(filename)
    return Response(
        content=content,
        media_type=perfil_aluno._photo_media_type(filename),
        # no-cache: o navegador sempre confere com o servidor; com max-age a foto antiga voltava após trocar.
        headers={"Cache-Control": "private, no-cache"},
    )
