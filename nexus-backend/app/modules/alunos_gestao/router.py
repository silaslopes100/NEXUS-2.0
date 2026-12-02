"""Rotas da Central de Alunos."""
from __future__ import annotations

import re
import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from app.core.file_storage import academic_file_response
from app.modules.admin.dependencies import get_admin_service
from app.modules.admin.ficha_schemas import (
    ContatoEmergenciaUpdate,
    DadosPessoaisUpdate,
    EnderecoUpdate,
    IdentificacaoUpdate,
)
from app.modules.admin.schemas import UsuarioFichaResponse
from app.modules.admin.service import AdminService
from app.modules.alunos_gestao.pdf import gerar_boletim_pdf
from app.modules.alunos_gestao.repository import (
    AlunosGestaoRepositoryInterface,
    get_alunos_gestao_repository,
)
from app.modules.alunos_gestao.schemas import (
    AcademicoResponse,
    AlunoGestaoListResponse,
    CursoAprendizadoResponse,
    MaterialSalaAulaResponse,
    MessageResponse,
    Observacao,
    ReingressoRequest,
    ReingressoResponse,
)
from app.modules.alunos_gestao.service import AlunosGestaoService
from app.modules.auth.dependencies import get_client_ip, get_current_user, require_role
from app.modules.auth.schemas import UserResponse
from app.modules.transferencias.service import ator_de

_APROVADORES = ["admin", "secretario_geral"]
_GESTAO = [*_APROVADORES, "polo", "escola"]

router = APIRouter(prefix="/alunos/gestao", tags=["Central de Alunos"])
router_aprendizado = APIRouter(
    prefix="/alunos/aprendizado",
    tags=["Central de Alunos"],
    dependencies=[Depends(require_role(["aluno"]))],
)


def get_alunos_gestao_service(
    repo: AlunosGestaoRepositoryInterface = Depends(get_alunos_gestao_repository),
) -> AlunosGestaoService:
    return AlunosGestaoService(repo=repo)


@router.get("", response_model=AlunoGestaoListResponse, dependencies=[Depends(require_role(_GESTAO))])
async def listar_alunos(
    polo_id: Optional[uuid.UUID] = None,
    escola_id: Optional[uuid.UUID] = None,
    somente_ead: bool = False,
    observacao: Optional[Observacao] = None,
    q: Optional[str] = Query(default=None, max_length=255),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: UserResponse = Depends(get_current_user),
    service: AlunosGestaoService = Depends(get_alunos_gestao_service),
):
    return service.listar(
        ator_de(current_user),
        str(polo_id) if polo_id else None,
        str(escola_id) if escola_id else None,
        somente_ead,
        observacao,
        q,
        limit,
        offset,
    )


@router.get(
    "/{aluno_id}/ficha",
    response_model=UsuarioFichaResponse,
    dependencies=[Depends(require_role(_GESTAO))],
    summary="Ficha cadastral do aluno (somente leitura) para a equipe da unidade",
)
async def ficha_aluno(
    aluno_id: uuid.UUID,
    current_user: UserResponse = Depends(get_current_user),
    service: AlunosGestaoService = Depends(get_alunos_gestao_service),
    admin_service: AdminService = Depends(get_admin_service),
):
    return service.ficha(ator_de(current_user), str(aluno_id), admin_service.get_usuario_ficha)


# ---------- Edição dos dados pessoais pela unidade (Polo e Escola) ----------
# Reaproveita as mesmas regras da ficha do admin (validação, e-mail/CPF únicos, auditoria).
# Vínculo (polo, escola, modalidade, situação, matrícula) não é editável aqui: só por Transferência.


def _salvar_secao(metodo: str, aluno_id: uuid.UUID, dados, current_user: UserResponse,
                  service: AlunosGestaoService, admin_service: AdminService, ip: Optional[str]) -> UsuarioFichaResponse:
    ator = ator_de(current_user)
    usuario_id = service.usuario_editavel(ator, str(aluno_id))
    getattr(admin_service, metodo)(usuario_id, dados, current_user.id, ip)
    return service.ficha(ator, str(aluno_id), admin_service.get_usuario_ficha)


@router.put("/{aluno_id}/identificacao", response_model=UsuarioFichaResponse,
            dependencies=[Depends(require_role(_GESTAO))], summary="Nome, e-mail, CPF e telefones do aluno")
async def editar_identificacao(
    aluno_id: uuid.UUID,
    dados: IdentificacaoUpdate,
    current_user: UserResponse = Depends(get_current_user),
    service: AlunosGestaoService = Depends(get_alunos_gestao_service),
    admin_service: AdminService = Depends(get_admin_service),
    ip: Optional[str] = Depends(get_client_ip),
):
    return _salvar_secao("atualizar_identificacao", aluno_id, dados, current_user, service, admin_service, ip)


@router.put("/{aluno_id}/dados-pessoais", response_model=UsuarioFichaResponse,
            dependencies=[Depends(require_role(_GESTAO))], summary="Nascimento, documentos e naturalidade do aluno")
async def editar_dados_pessoais(
    aluno_id: uuid.UUID,
    dados: DadosPessoaisUpdate,
    current_user: UserResponse = Depends(get_current_user),
    service: AlunosGestaoService = Depends(get_alunos_gestao_service),
    admin_service: AdminService = Depends(get_admin_service),
    ip: Optional[str] = Depends(get_client_ip),
):
    return _salvar_secao("atualizar_dados_pessoais", aluno_id, dados, current_user, service, admin_service, ip)


@router.put("/{aluno_id}/endereco", response_model=UsuarioFichaResponse,
            dependencies=[Depends(require_role(_GESTAO))], summary="Endereço do aluno")
async def editar_endereco(
    aluno_id: uuid.UUID,
    dados: EnderecoUpdate,
    current_user: UserResponse = Depends(get_current_user),
    service: AlunosGestaoService = Depends(get_alunos_gestao_service),
    admin_service: AdminService = Depends(get_admin_service),
    ip: Optional[str] = Depends(get_client_ip),
):
    return _salvar_secao("atualizar_endereco", aluno_id, dados, current_user, service, admin_service, ip)


@router.put("/{aluno_id}/contato-emergencia", response_model=UsuarioFichaResponse,
            dependencies=[Depends(require_role(_GESTAO))], summary="Contato de emergência do aluno")
async def editar_contato_emergencia(
    aluno_id: uuid.UUID,
    dados: ContatoEmergenciaUpdate,
    current_user: UserResponse = Depends(get_current_user),
    service: AlunosGestaoService = Depends(get_alunos_gestao_service),
    admin_service: AdminService = Depends(get_admin_service),
    ip: Optional[str] = Depends(get_client_ip),
):
    return _salvar_secao("atualizar_contato_emergencia", aluno_id, dados, current_user, service, admin_service, ip)


@router.get(
    "/{aluno_id}/academico",
    response_model=AcademicoResponse,
    dependencies=[Depends(require_role(_GESTAO))],
)
async def academico_aluno(
    aluno_id: uuid.UUID,
    current_user: UserResponse = Depends(get_current_user),
    service: AlunosGestaoService = Depends(get_alunos_gestao_service),
):
    return service.academico(ator_de(current_user), str(aluno_id))


@router.get("/{aluno_id}/boletim/pdf", dependencies=[Depends(require_role(_GESTAO))])
async def boletim_pdf(
    aluno_id: uuid.UUID,
    curso_id: Optional[uuid.UUID] = None,
    current_user: UserResponse = Depends(get_current_user),
    service: AlunosGestaoService = Depends(get_alunos_gestao_service),
):
    academico = service.academico(ator_de(current_user), str(aluno_id))
    curso = str(curso_id) if curso_id else None
    if curso and not any(item.id == curso for item in academico.cursos):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Curso não encontrado no boletim do aluno")
    identificador = re.sub(r"[^A-Za-z0-9_-]", "_", academico.numero_matricula or academico.aluno_id)
    return Response(
        content=gerar_boletim_pdf(academico, curso),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="boletim-{identificador}.pdf"'},
    )


@router.post(
    "/{aluno_id}/churn",
    response_model=MessageResponse,
    dependencies=[Depends(require_role(_APROVADORES))],
)
async def confirmar_churn(
    aluno_id: uuid.UUID,
    current_user: UserResponse = Depends(get_current_user),
    service: AlunosGestaoService = Depends(get_alunos_gestao_service),
    client_ip: Optional[str] = Depends(get_client_ip),
):
    service.confirmar_churn(str(aluno_id), current_user.id, client_ip)
    return MessageResponse(message="Aluno enviado para o Churn")


@router.post(
    "/{aluno_id}/reingresso",
    response_model=ReingressoResponse,
    dependencies=[Depends(require_role(_APROVADORES))],
)
async def reingressar_aluno(
    aluno_id: uuid.UUID,
    dados: ReingressoRequest,
    current_user: UserResponse = Depends(get_current_user),
    service: AlunosGestaoService = Depends(get_alunos_gestao_service),
    client_ip: Optional[str] = Depends(get_client_ip),
):
    return service.reingressar(str(aluno_id), dados, current_user.id, client_ip)


@router_aprendizado.get("", response_model=List[CursoAprendizadoResponse])
async def meu_aprendizado(
    current_user: UserResponse = Depends(get_current_user),
    service: AlunosGestaoService = Depends(get_alunos_gestao_service),
):
    return service.aprendizado(current_user.id)


@router_aprendizado.get("/materiais", response_model=List[MaterialSalaAulaResponse])
async def materiais_sala_aula(
    current_user: UserResponse = Depends(get_current_user),
    service: AlunosGestaoService = Depends(get_alunos_gestao_service),
):
    """Materiais de Sala de Aula: o que os professores publicaram para as turmas presenciais do aluno."""
    return service.materiais_sala_aula(current_user.id)


@router_aprendizado.get("/materiais/{material_id}/arquivo")
async def baixar_material_sala_aula(
    material_id: uuid.UUID,
    current_user: UserResponse = Depends(get_current_user),
    service: AlunosGestaoService = Depends(get_alunos_gestao_service),
):
    return await academic_file_response(service.arquivo_material(current_user.id, str(material_id)))


@router_aprendizado.get("/conteudos/{conteudo_id}/arquivo")
async def baixar_arquivo_conteudo_aluno(
    conteudo_id: uuid.UUID,
    current_user: UserResponse = Depends(get_current_user),
    service: AlunosGestaoService = Depends(get_alunos_gestao_service),
):
    arquivo = service.arquivo_conteudo(current_user.id, str(conteudo_id))
    return await academic_file_response(arquivo)


@router_aprendizado.put("/conteudos/{conteudo_id}/concluido", response_model=MessageResponse)
async def concluir_conteudo(
    conteudo_id: uuid.UUID,
    current_user: UserResponse = Depends(get_current_user),
    service: AlunosGestaoService = Depends(get_alunos_gestao_service),
):
    service.marcar_conteudo(current_user.id, str(conteudo_id), True)
    return MessageResponse(message="Conteúdo concluído")


@router_aprendizado.delete("/conteudos/{conteudo_id}/concluido", response_model=MessageResponse)
async def desmarcar_conteudo(
    conteudo_id: uuid.UUID,
    current_user: UserResponse = Depends(get_current_user),
    service: AlunosGestaoService = Depends(get_alunos_gestao_service),
):
    service.marcar_conteudo(current_user.id, str(conteudo_id), False)
    return MessageResponse(message="Conclusão removida")
