"""Dependências FastAPI para autenticação, perfis e permissões granulares."""
from __future__ import annotations

from typing import Callable, List, Literal, Optional

from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import settings
from app.core.security import decode_access_token
from app.modules.auth.repository import AuthRepositoryInterface, get_auth_repository
from app.modules.auth.roles import escolher_perfil_ativo, perfil_canonico, perfil_do_usuario, perfis_atribuidos
from app.modules.auth.schemas import PerfilResponse, UserResponse
from app.modules.auth.service import AuthService
from app.modules.instalacao.acesso import exigir_perfil_disponivel

security_bearer = HTTPBearer(auto_error=False)


def get_auth_service(
    repo: AuthRepositoryInterface = Depends(get_auth_repository),
) -> AuthService:
    """Provedor injetável da camada de serviço de autenticação."""
    return AuthService(repo=repo)


def get_client_ip(request: Request) -> Optional[str]:
    """IP do cliente: X-Forwarded-For só com proxy confiável (settings.TRUST_FORWARDED_FOR); senão a conexão direta."""
    forwarded = request.headers.get("x-forwarded-for") if settings.TRUST_FORWARDED_FOR else None
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


async def get_current_user(
    auth_header: Optional[HTTPAuthorizationCredentials] = Depends(security_bearer),
    service: AuthService = Depends(get_auth_service),
    x_perfil_ativo: Optional[str] = Header(None),
) -> UserResponse:
    """Extrai e valida o token JWT do header de autorização, retornando o usuário logado."""
    if not auth_header or not auth_header.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token de autenticação não informado",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = auth_header.credentials
    payload = decode_access_token(token)
    if not payload or not payload.get("sub"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token de autenticação inválido ou expirado",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = str(payload["sub"])
    user = service.repo.get_user_by_id(user_id)
    if not user or user.get("status") != "ativo":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuário inativo ou não encontrado",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Perfil desligado nesta instalação: tokens já emitidos param de valer na hora.
    exigir_perfil_disponivel(user.get("perfil_nome"))

    permissoes = service.repo.get_usuario_permissoes(user_id)
<<<<<<< HEAD
    resposta = service._build_user_response(user, permissoes)
    # Polo/Escola que também é professor age como professor quando o frontend pede; sem o
    # cadastro docente ativo o header é ignorado e o usuário segue com o perfil principal.
    if (x_perfil_ativo or "").strip().lower() == "professor" and resposta.tambem_professor:
        resposta = service._build_user_response(
            {**user, "perfil_principal": user.get("perfil_nome"), "perfil_nome": "professor",
             "perfil_id": None, "perfil_descricao": "Professor"},
            permissoes,
        )
=======
    perfis = service.repo.get_usuario_perfis(user_id)
    # X-Perfil-Ativo só vale para um papel que o usuário possui (usuario_perfis); o escopo (polo/escola)
    # passa a ser o do papel escolhido, então ele não herda os poderes do perfil principal.
    ativo = escolher_perfil_ativo(x_perfil_ativo, perfis)
    if ativo and not ativo["principal"]:
        exigir_perfil_disponivel(ativo["perfil_nome"])
        if ativo.get("escola_id") or ativo.get("polo_id"):
            polo_id, escola_id = ativo.get("polo_id"), ativo.get("escola_id")
        else:  # papel sem escopo próprio (ex.: professor): fica o vínculo do usuário
            polo_id, escola_id = user.get("polo_id"), user.get("escola_id")
        resposta = service._build_user_response(
            {**user, "perfil_principal": user.get("perfil_nome"), "perfil_nome": ativo["perfil_nome"],
             "perfil_id": ativo["perfil_id"], "perfil_descricao": ativo.get("perfil_descricao"),
             "polo_id": polo_id, "escola_id": escola_id},
            permissoes,
        )
    else:
        ativo = next((l for l in perfis if l["principal"]), None)
        resposta = service._build_user_response(user, permissoes)
        # Polo/Escola que também é professor age como professor quando o frontend pede; sem o cadastro docente
        # ativo o header é ignorado. Vale também sem a linha de professor em usuario_perfis (cadastro novo, até
        # a gravação dos papéis nascer no cadastro docente).
        if (x_perfil_ativo or "").strip().lower() == "professor" and resposta.tambem_professor:
            ativo = None
            resposta = service._build_user_response(
                {**user, "perfil_principal": user.get("perfil_nome"), "perfil_nome": "professor",
                 "perfil_id": None, "perfil_descricao": "Professor"},
                permissoes,
            )
    resposta.perfis_disponiveis = perfis_atribuidos(perfis, ativo)
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
    return resposta


async def exigir_login_completo(
    auth_header: Optional[HTTPAuthorizationCredentials] = Depends(security_bearer),
) -> None:
    """Sessões abertas pelo número da licença não alteram dados pessoais nem senha (exige e-mail e senha)."""
    payload = decode_access_token(auth_header.credentials) if auth_header and auth_header.credentials else None
    if payload and payload.get("via") == "licenca":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Para alterar seus dados, entre com e-mail e senha.",
        )


async def get_current_active_user(
    current_user: UserResponse = Depends(get_current_user),
) -> UserResponse:
    """Garante que o usuário autenticado está ativo."""
    if current_user.status != "ativo":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Usuário inativo ou bloqueado",
        )
    return current_user


# Perfis que enxergam dados de todos os Polos/Escolas.
PERFIS_ESCOPO_GLOBAL = frozenset({"admin", "financeiro", "logistica"})


def _tem_permissao(current_user: UserResponse, chave: str) -> bool:
    """True se o usuário possui `chave` (aceita 'x' ou 'p_x')."""
    target_key = chave.lower().strip()
    target_p_key = f"p_{target_key}" if not target_key.startswith("p_") else target_key
    user_perms = {p.lower().strip() for p in current_user.permissoes}
    return (
        target_key in user_perms
        or target_p_key in user_perms
        or (target_key.startswith("p_") and target_key[2:] in user_perms)
    )


async def get_scoped_user(
    current_user: UserResponse = Depends(get_current_user),
) -> dict:
    """Aplica o escopo de visibilidade com base no perfil do usuário."""
    perfil = perfil_do_usuario(current_user)
    if perfil in PERFIS_ESCOPO_GLOBAL:
        return {"user": current_user, "polo_id": None, "escola_id": None}
    if perfil == "polo":
        if not current_user.polo_id:
            raise HTTPException(status_code=403, detail="Usuário Polo sem vínculo.")
        return {"user": current_user, "polo_id": current_user.polo_id, "escola_id": None}
    if perfil == "escola":
        if not current_user.escola_id:
            raise HTTPException(status_code=403, detail="Usuário Escola sem vínculo.")
        return {"user": current_user, "polo_id": current_user.polo_id, "escola_id": current_user.escola_id}
    raise HTTPException(status_code=403, detail="Perfil não autorizado.")


def require_role(allowed_roles: List[str]) -> Callable:
    """Gera dependência FastAPI para controle de acesso baseado em papéis (RBAC).

    Exemplo:
        @router.get("/polos", dependencies=[Depends(require_role(["admin", "polo"]))])
    """
    normalized_allowed = {perfil_canonico(r) for r in allowed_roles}

    async def role_checker(
        current_user: UserResponse = Depends(get_current_user),
    ) -> UserResponse:
        user_role = perfil_do_usuario(current_user)
        acesso_como_aluno = current_user.tambem_aluno and "aluno" in normalized_allowed
        if user_role not in normalized_allowed and not acesso_como_aluno:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Acesso negado: perfil '{user_role}' não possui autorização para este recurso",
            )
        return current_user

    return role_checker


def require_permissao(chave: str) -> Callable:
    """Gera dependência FastAPI para permissões granulares (ex: 'vendas', 'financeiro', 'academico').

    O perfil 'admin' possui acesso total irrestrito.
    Para outros perfis, valida se a chave (ou sua variante 'p_<chave>') está associada ao usuário.
    """
    target_key = chave.lower().strip()

    async def permissao_checker(
        current_user: UserResponse = Depends(get_current_user),
    ) -> UserResponse:
        # Administrador possui bypass de permissão granular
        if current_user.perfil and current_user.perfil.nome.lower() == "admin":
            return current_user

        if not _tem_permissao(current_user, target_key):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Acesso negado: usuário não possui a permissão '{chave}'",
            )
        return current_user

    return permissao_checker


def require_area(*areas: Literal["financeiro", "logistica"]) -> Callable:
    """Acesso às áreas do módulo 2.4: admin, o perfil da área ou a permissão `p_<area>` (qualquer das áreas)."""

    async def area_checker(
        current_user: UserResponse = Depends(get_current_user),
    ) -> UserResponse:
        perfil = perfil_do_usuario(current_user)
        if perfil == "admin" or any(perfil == a or _tem_permissao(current_user, a) for a in areas):
            return current_user
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Acesso negado: requer acesso à área '{' ou '.join(areas)}'",
        )

    return area_checker
