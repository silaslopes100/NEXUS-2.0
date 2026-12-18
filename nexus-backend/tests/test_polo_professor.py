from __future__ import annotations

import pytest
from fastapi.security import HTTPAuthorizationCredentials

from app.core.security import create_access_token
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.repository import InMemoryAuthRepository
from app.modules.auth.service import AuthService


def _service(perfil_id: str, possui_cadastro_professor: bool) -> AuthService:
    repo = InMemoryAuthRepository()
    repo.usuarios["u-1"] = {
        "id": "u-1", "nome": "Usuário", "email": "u@x.com", "status": "ativo", "perfil_id": perfil_id,
        "polo_id": "polo-1", "possui_cadastro_professor": possui_cadastro_professor,
    }
    return AuthService(repo=repo)


async def _usuario(service: AuthService, header: str | None):
    token = HTTPAuthorizationCredentials(scheme="Bearer", credentials=create_access_token({"sub": "u-1"}))
    return await get_current_user(auth_header=token, service=service, x_perfil_ativo=header)


@pytest.mark.asyncio
async def test_polo_com_cadastro_docente_alterna_para_professor():
    service = _service("p-polo", possui_cadastro_professor=True)

    normal = await _usuario(service, None)
    assert normal.perfil.nome == "polo" and normal.tambem_professor

    professor = await _usuario(service, "professor")
    assert professor.perfil.nome == "professor"
    assert professor.perfil_principal == "polo"
    assert professor.professor_tipo == "polo"


@pytest.mark.asyncio
<<<<<<< HEAD
@pytest.mark.parametrize(("perfil_id", "possui"), [("p-polo", False), ("p-aluno", True), ("p-admin", True)])
async def test_header_ignorado_sem_cadastro_docente_ou_fora_de_polo_escola(perfil_id, possui):
=======
@pytest.mark.parametrize(("perfil_id", "possui"), [("p-polo", False), ("p-aluno", True), ("p-admin", False)])
async def test_header_ignorado_sem_cadastro_docente_ou_em_perfil_exclusivo(perfil_id, possui):
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
    usuario = await _usuario(_service(perfil_id, possui), "professor")

    assert usuario.perfil.nome != "professor"
    assert usuario.perfil_principal is None
<<<<<<< HEAD
=======


@pytest.mark.asyncio
async def test_admin_com_cadastro_docente_alterna_para_professor_sem_deixar_de_ser_admin():
    service = _service("p-admin", possui_cadastro_professor=True)

    normal = await _usuario(service, None)
    assert normal.perfil.nome == "admin" and normal.tambem_professor

    professor = await _usuario(service, "professor")
    assert (professor.perfil.nome, professor.perfil_principal) == ("professor", "admin")
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
