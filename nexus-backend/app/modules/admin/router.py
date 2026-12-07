"""Rotas HTTP da API Administrativa do NEXUS 2.0."""
from __future__ import annotations

import json
from datetime import date, datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import Response
from pydantic import ValidationError

from fastapi.concurrency import run_in_threadpool

from app.core.crypto import SecretCryptoError, encrypt_secret
from app.core.database import get_db_cursor
from app.core.email import CHAVE_EMAIL, config_smtp, enviar_smtp
from app.core.marca import nome_plataforma
from app.modules.alunos import perfil as perfil_aluno
from app.modules.admin.dependencies import get_admin_service, require_admin_user
from app.modules.admin.schemas import (
    PesosRanking,
    PesosRankingOut,
    AdminDashboardMetricsResponse,
    CertificadoDashboardListResponse,
    DashboardExecutivoResponse,
    MatriculaDashboardListResponse,
    RankingPolosResponse,
    ConfiguracaoBulkUpdateRequest,
    ConfiguracaoResponse,
    ConfiguracaoSetRequest,
    EmailConfigIn,
    EmailConfigOut,
    EmailTesteIn,
    EtlErroResponse,
    EtlSyncRunListResponse,
    LogAuditoriaListResponse,
    MessageResponse,
    PerfilItemResponse,
    PermissaoItemResponse,
    ResumoMetricasUsuarioResponse,
    UsuarioAdminResponse,
    UsuarioCreateRequest,
    UsuarioFichaResponse,
    UsuarioListResponse,
    UsuarioPermissoesUpdateRequest,
    UsuarioSenhaResetRequest,
    UsuarioUpdateRequest,
)
from app.modules.admin.service import AdminService
from app.modules.financeiro.schemas import FiltrosPeriodo
from app.modules.auth.dependencies import get_client_ip
from app.modules.auth.schemas import UserResponse

router = APIRouter(
    prefix="/admin",
    tags=["Administração Geral"],
    dependencies=[Depends(require_admin_user)],
)


# ==========================================
# Dashboard Administrativa
# ==========================================

@router.get(
    "/dashboard/metrics",
    response_model=AdminDashboardMetricsResponse,
    summary="Retorna os indicadores da Dashboard com dados sincronizados pelo Batch",
)
async def get_dashboard_metrics(
    service: AdminService = Depends(get_admin_service),
) -> AdminDashboardMetricsResponse:
    return service.get_dashboard_metrics()


def filtros_dashboard(
    data_inicio: Optional[date] = None,
    data_fim: Optional[date] = None,
    mes: Optional[int] = Query(None, ge=1, le=12),
    semestre: Optional[int] = Query(None, ge=1, le=2),
    ano: Optional[int] = Query(None, ge=2000, le=2100),
    polo_id: Optional[str] = None,
    escola_id: Optional[str] = None,
    limit: int = Query(20, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> FiltrosPeriodo:
    """Período e unidade da Dashboard Executiva (sem período = últimos 30 dias)."""
    try:
        return FiltrosPeriodo(
            data_inicio=data_inicio, data_fim=data_fim, mes=mes, semestre=semestre, ano=ano,
            polo_id=polo_id, escola_id=escola_id, limit=limit, offset=offset,
        )
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=[{"loc": e["loc"], "msg": e["msg"]} for e in exc.errors()],
        ) from exc


_ORDENAR_RANKING = Query(
    "indice", pattern="^(indice|notas_media|compras_qtd|novas_licencas|receita_paga|alunos_ativos|presenca_pct)$"
)


@router.get(
    "/dashboard/executivo",
    response_model=DashboardExecutivoResponse,
    summary="Indicadores estratégicos do período com comparação ao período anterior",
)
async def get_dashboard_executivo(
    filtros: FiltrosPeriodo = Depends(filtros_dashboard),
    service: AdminService = Depends(get_admin_service),
) -> DashboardExecutivoResponse:
    return service.get_dashboard_executivo(filtros)


@router.get(
    "/dashboard/ranking-polos",
    response_model=RankingPolosResponse,
    summary="Ranking de Polos no período (novas licenças, receita, alunos, presença)",
)
async def get_ranking_polos(
    filtros: FiltrosPeriodo = Depends(filtros_dashboard),
    ordenar_por: str = _ORDENAR_RANKING,
    service: AdminService = Depends(get_admin_service),
) -> RankingPolosResponse:
    return service.get_ranking_polos(filtros, ordenar_por)


@router.get("/dashboard/ranking-polos/config", response_model=PesosRankingOut,
            summary="Pesos do índice de desempenho (notas, frequência, compras)")
async def get_pesos_ranking(service: AdminService = Depends(get_admin_service)) -> PesosRankingOut:
    return service.pesos_ranking()


@router.put("/dashboard/ranking-polos/config", response_model=PesosRankingOut,
            summary="Altera os pesos do índice de desempenho")
async def salvar_pesos_ranking(
    payload: PesosRanking,
    current_user: UserResponse = Depends(require_admin_user),
    service: AdminService = Depends(get_admin_service),
) -> PesosRankingOut:
    return service.salvar_pesos_ranking(payload, str(current_user.id))


@router.get(
    "/dashboard/ranking-polos/exportar",
    summary="Exporta o Ranking de Polos em PDF ou XLSX",
    response_class=Response,
)
async def exportar_ranking_polos(
    filtros: FiltrosPeriodo = Depends(filtros_dashboard),
    ordenar_por: str = _ORDENAR_RANKING,
    formato: str = Query("pdf", pattern="^(pdf|xlsx)$"),
    service: AdminService = Depends(get_admin_service),
) -> Response:
    return service.exportar_ranking_polos(filtros, ordenar_por, formato)


@router.get(
    "/dashboard/matriculas",
    response_model=MatriculaDashboardListResponse,
    summary="Lista matrículas EAD por período (data da matrícula), Polo e Escola",
)
async def list_matriculas_dashboard(
    filtros: FiltrosPeriodo = Depends(filtros_dashboard),
    q: Optional[str] = Query(None, max_length=255, description="Nome do aluno ou nº de matrícula"),
    service: AdminService = Depends(get_admin_service),
) -> MatriculaDashboardListResponse:
    return service.list_matriculas_dashboard(filtros, q)


@router.get(
    "/dashboard/certificados",
    response_model=CertificadoDashboardListResponse,
    summary="Lista certificados emitidos por período (data de emissão)",
)
async def list_certificados_dashboard(
    filtros: FiltrosPeriodo = Depends(filtros_dashboard),
    q: Optional[str] = Query(None, max_length=255, description="Nome do aluno ou nº de matrícula"),
    service: AdminService = Depends(get_admin_service),
) -> CertificadoDashboardListResponse:
    return service.list_certificados_dashboard(filtros, q)


# ==========================================
# 1. CRUD de Usuários Administrativos / Staff
# ==========================================

@router.get(
    "/usuarios",
    response_model=UsuarioListResponse,
    summary="Lista usuários do sistema com filtros e paginação",
)
async def list_usuarios(
    q: Optional[str] = Query(None, description="Busca por nome, sobrenome, e-mail ou CPF"),
    perfil_id: Optional[str] = Query(None, description="Filtra por ID do perfil"),
    perfil: Optional[str] = Query(None, description="Filtra por nome do perfil (admin, polo, escola, professor, aluno)"),
    status: Optional[str] = Query(None, description="Filtra por status (ativo, inativo, bloqueado)"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    service: AdminService = Depends(get_admin_service),
) -> UsuarioListResponse:
    return service.list_usuarios(
        query=q,
        perfil_id=perfil_id,
        perfil_nome=perfil,
        status_filter=status,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/usuarios/{usuario_id}",
    response_model=UsuarioAdminResponse,
    summary="Obtém detalhes completos de um usuário e suas permissões",
)
async def get_usuario(
    usuario_id: str,
    service: AdminService = Depends(get_admin_service),
) -> UsuarioAdminResponse:
    return service.get_usuario(usuario_id)


@router.get(
    "/usuarios/{usuario_id}/ficha",
    response_model=UsuarioFichaResponse,
    summary="Obtém a ficha cadastral completa de um usuário (vínculos de aluno/professor incluídos)",
)
async def get_usuario_ficha(
    usuario_id: str,
    service: AdminService = Depends(get_admin_service),
) -> UsuarioFichaResponse:
    return service.get_usuario_ficha(usuario_id)


@router.get(
    "/usuarios/{usuario_id}/foto",
    summary="Retorna a foto compartilhada do usuário com acesso administrativo",
)
async def get_usuario_foto(usuario_id: str) -> Response:
    with get_db_cursor() as cur:
        cur.execute("SELECT foto_url FROM usuarios WHERE id = %s", (usuario_id,))
        row = cur.fetchone()

    filename = row.get("foto_url") if row else None
    content = await perfil_aluno._read_photo(filename)
    return Response(
        content=content,
        media_type=perfil_aluno._photo_media_type(filename),
        headers={"Cache-Control": "private, no-store"},
    )


@router.post(
    "/usuarios/{usuario_id}/foto",
    summary="Atualiza a foto compartilhada do usuário",
)
async def upload_usuario_foto(
    usuario_id: str,
    request: Request,
    foto: UploadFile = File(...),
    current_admin: UserResponse = Depends(require_admin_user),
) -> Dict[str, str]:
    content = await foto.read(perfil_aluno.MAX_PHOTO_BYTES + 1)
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selecione uma imagem para enviar.",
        )
    if len(content) > perfil_aluno.MAX_PHOTO_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="A imagem deve ter no máximo 4 MB.",
        )

    processed_content, extension = perfil_aluno._prepare_photo(
        content,
        foto.content_type or "",
    )
    new_filename = await perfil_aluno._write_photo(processed_content, extension)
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
                    current_admin.id,
                    "usuario_foto_atualizada",
                    "usuarios",
                    usuario_id,
                    json.dumps({"foto_url": "/admin/usuarios/{}/foto".format(usuario_id)}),
                    get_client_ip(request),
                ),
            )
    except Exception:
        await perfil_aluno._remove_photo(new_filename)
        raise

    if previous_filename != new_filename:
        await perfil_aluno._remove_photo(previous_filename)
    return {"foto_url": f"/admin/usuarios/{usuario_id}/foto?v={new_filename}"}


@router.get(
    "/usuarios/{usuario_id}/resumo",
    response_model=ResumoMetricasUsuarioResponse,
    summary="Obtém métricas operacionais do usuário (aluno/professor/unidade/consolidado)",
)
async def get_usuario_resumo(
    usuario_id: str,
    service: AdminService = Depends(get_admin_service),
) -> ResumoMetricasUsuarioResponse:
    return service.get_resumo_metricas(usuario_id)


@router.post(
    "/usuarios",
    response_model=UsuarioAdminResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Cadastra um novo usuário interno ou administrativo com perfil e permissões",
)
async def create_usuario(
    dados: UsuarioCreateRequest,
    request: Request,
    current_admin: UserResponse = Depends(require_admin_user),
    service: AdminService = Depends(get_admin_service),
) -> UsuarioAdminResponse:
    client_ip = get_client_ip(request)
    return service.create_usuario(
        dados=dados,
        actor_user_id=current_admin.id,
        client_ip=client_ip,
    )


@router.put(
    "/usuarios/{usuario_id}",
    response_model=UsuarioAdminResponse,
    summary="Atualiza dados cadastrais, perfil, status ou permissões de um usuário",
)
async def update_usuario(
    usuario_id: str,
    dados: UsuarioUpdateRequest,
    request: Request,
    current_admin: UserResponse = Depends(require_admin_user),
    service: AdminService = Depends(get_admin_service),
) -> UsuarioAdminResponse:
    client_ip = get_client_ip(request)
    return service.update_usuario(
        user_id=usuario_id,
        dados=dados,
        actor_user_id=current_admin.id,
        client_ip=client_ip,
    )


@router.put(
    "/usuarios/{usuario_id}/permissoes",
    response_model=UsuarioAdminResponse,
    summary="Atualiza a lista de permissões granulares de um usuário",
)
async def update_usuario_permissoes(
    usuario_id: str,
    dados: UsuarioPermissoesUpdateRequest,
    request: Request,
    current_admin: UserResponse = Depends(require_admin_user),
    service: AdminService = Depends(get_admin_service),
) -> UsuarioAdminResponse:
    client_ip = get_client_ip(request)
    return service.update_usuario_permissoes(
        user_id=usuario_id,
        dados=dados,
        actor_user_id=current_admin.id,
        client_ip=client_ip,
    )


@router.post(
    "/usuarios/{usuario_id}/reset-senha",
    response_model=MessageResponse,
    summary="Redefine a senha de um usuário administrativamente com Argon2id",
)
async def reset_usuario_senha(
    usuario_id: str,
    dados: UsuarioSenhaResetRequest,
    request: Request,
    current_admin: UserResponse = Depends(require_admin_user),
    service: AdminService = Depends(get_admin_service),
) -> MessageResponse:
    client_ip = get_client_ip(request)
    resultado = service.reset_usuario_senha(
        user_id=usuario_id,
        nova_senha=dados.nova_senha,
        actor_user_id=current_admin.id,
        client_ip=client_ip,
    )
    return MessageResponse(message=resultado["message"])


@router.delete(
    "/usuarios/{usuario_id}",
    response_model=MessageResponse,
    summary="Exclui um usuário do sistema com registro em auditoria",
)
async def delete_usuario(
    usuario_id: str,
    request: Request,
    current_admin: UserResponse = Depends(require_admin_user),
    service: AdminService = Depends(get_admin_service),
) -> MessageResponse:
    client_ip = get_client_ip(request)
    resultado = service.delete_usuario(
        user_id=usuario_id,
        actor_user_id=current_admin.id,
        client_ip=client_ip,
    )
    return MessageResponse(message=resultado["message"])


# ==========================================
# 2. Perfis & Permissões Granulares
# ==========================================

@router.get(
    "/perfis",
    response_model=List[PerfilItemResponse],
    summary="Lista todos os perfis de acesso cadastrados",
)
async def list_perfis(
    service: AdminService = Depends(get_admin_service),
) -> List[PerfilItemResponse]:
    return service.list_perfis()


@router.get(
    "/permissoes",
    response_model=List[PermissaoItemResponse],
    summary="Lista todas as chaves de permissões granulares disponíveis",
)
async def list_permissoes(
    service: AdminService = Depends(get_admin_service),
) -> List[PermissaoItemResponse]:
    return service.list_permissoes()


# ==========================================
# 3. Logs de Auditoria
# ==========================================

@router.get(
    "/logs-auditoria",
    response_model=LogAuditoriaListResponse,
    summary="Consulta os logs de auditoria do sistema com filtros avançados",
)
async def list_audit_logs(
    usuario_id: Optional[str] = Query(None, description="Filtra por ID do usuário executor"),
    entidade: Optional[str] = Query(None, description="Filtra por entidade (usuarios, configuracoes, etc.)"),
    acao: Optional[str] = Query(None, description="Filtra por tipo de ação (ex: login_sucesso, configuracao_atualizada)"),
    data_inicio: Optional[datetime] = Query(None, description="Data/hora inicial (ISO 8601)"),
    data_fim: Optional[datetime] = Query(None, description="Data/hora final (ISO 8601)"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    service: AdminService = Depends(get_admin_service),
) -> LogAuditoriaListResponse:
    return service.list_audit_logs(
        usuario_id=usuario_id,
        entidade=entidade,
        acao=acao,
        data_inicio=data_inicio,
        data_fim=data_fim,
        limit=limit,
        offset=offset,
    )


# ==========================================
# 4. Parâmetros & Configurações Gerais
# ==========================================

@router.get(
    "/configuracoes",
    response_model=List[ConfiguracaoResponse],
    summary="Lista todos os parâmetros e configurações gerais do sistema",
)
async def list_configuracoes(
    service: AdminService = Depends(get_admin_service),
) -> List[ConfiguracaoResponse]:
    return service.list_configuracoes()


@router.get(
    "/configuracoes/{chave}",
    response_model=ConfiguracaoResponse,
    summary="Obtém uma configuração específica pela chave",
)
async def get_configuracao(
    chave: str,
    service: AdminService = Depends(get_admin_service),
) -> ConfiguracaoResponse:
    return service.get_configuracao(chave)


@router.put(
    "/configuracoes/{chave}",
    response_model=ConfiguracaoResponse,
    summary="Cria ou atualiza uma configuração (chave/valor JSONB) com registro em auditoria",
)
async def set_configuracao_by_key(
    chave: str,
    payload: Dict[str, Any],
    request: Request,
    current_admin: UserResponse = Depends(require_admin_user),
    service: AdminService = Depends(get_admin_service),
) -> ConfiguracaoResponse:
    client_ip = get_client_ip(request)
    # Se o corpo for {"valor": ...}, extrai valor, caso contrário usa o payload inteiro
    valor = payload.get("valor", payload) if isinstance(payload, dict) and "valor" in payload else payload
    return service.set_configuracao(
        chave=chave,
        valor=valor,
        actor_user_id=current_admin.id,
        client_ip=client_ip,
    )


@router.put(
    "/configuracoes",
    response_model=ConfiguracaoResponse,
    summary="Cria ou atualiza uma configuração via objeto ConfiguracaoSetRequest",
)
async def set_configuracao_body(
    dados: ConfiguracaoSetRequest,
    request: Request,
    current_admin: UserResponse = Depends(require_admin_user),
    service: AdminService = Depends(get_admin_service),
) -> ConfiguracaoResponse:
    client_ip = get_client_ip(request)
    return service.set_configuracao(
        chave=dados.chave,
        valor=dados.valor,
        actor_user_id=current_admin.id,
        client_ip=client_ip,
    )


# ---------- E-mail (SMTP) ----------

def _email_out() -> EmailConfigOut:
    cfg = config_smtp()
    return EmailConfigOut(
        host=cfg["host"] or "", porta=cfg["porta"], usuario=cfg["usuario"] or "",
        remetente_email=cfg["remetente_email"] or "", remetente_nome=cfg["remetente_nome"] or "",
        senha_configurada=bool(cfg["senha"]), origem=cfg["origem"] if cfg["host"] else "nenhum",
    )


@router.get("/email", response_model=EmailConfigOut, summary="Servidor de e-mail (SMTP) em uso, sem a senha")
async def get_email_config() -> EmailConfigOut:
    return _email_out()


@router.put("/email", response_model=EmailConfigOut, summary="Salva o servidor de e-mail (senha cifrada, com auditoria)")
async def set_email_config(
    dados: EmailConfigIn,
    request: Request,
    current_admin: UserResponse = Depends(require_admin_user),
    service: AdminService = Depends(get_admin_service),
) -> EmailConfigOut:
    anterior = (service.repo.get_configuracao(CHAVE_EMAIL) or {}).get("valor") or {}
    senha_cifrada = anterior.get("senha_cifrada")
    if dados.senha:
        try:
            senha_cifrada = encrypt_secret(dados.senha)
        except SecretCryptoError as exc:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT,
                                detail=f"Não foi possível guardar a senha com segurança: {exc}.") from None
    service.set_configuracao(
        chave=CHAVE_EMAIL,
        valor={"host": dados.host.strip(), "porta": dados.porta, "usuario": dados.usuario.strip(),
               "senha_cifrada": senha_cifrada, "remetente_email": str(dados.remetente_email or ""),
               "remetente_nome": dados.remetente_nome.strip()},
        actor_user_id=current_admin.id,
        client_ip=get_client_ip(request),
    )
    return _email_out()


@router.post("/email/teste", summary="Envia um e-mail de teste com o SMTP em uso e devolve o erro do servidor, se houver")
async def testar_email(dados: EmailTesteIn) -> Dict[str, str]:
    cfg = config_smtp()
    if not cfg["host"]:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Nenhum servidor de e-mail configurado.")
    try:
        await run_in_threadpool(enviar_smtp, cfg, str(dados.para), f"{nome_plataforma()} - E-mail de teste",
                                "Este é um e-mail de teste. Se você o recebeu, o envio de e-mails está funcionando.")
    except Exception as exc:  # noqa: BLE001 — o motivo do servidor é justamente o que o Admin precisa ver
        raise HTTPException(status.HTTP_502_BAD_GATEWAY,
                            detail=f"O servidor de e-mail recusou o envio: {exc.__class__.__name__}: {exc}") from None
    return {"mensagem": f"E-mail de teste enviado para {dados.para}."}


# ==========================================
# 5. Execuções do Batch de Sincronização (ETL)
# ==========================================

@router.get(
    "/etl/execucoes",
    response_model=EtlSyncRunListResponse,
    summary="Lista as execuções do batch de sincronização diária (etl_sync_runs) com status e totais",
)
async def list_etl_execucoes(
    status: Optional[str] = Query(None, description="Filtra por status da execução (ex: sucesso, erro, rodando)"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    service: AdminService = Depends(get_admin_service),
) -> EtlSyncRunListResponse:
    return service.list_etl_execucoes(
        status_filter=status,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/etl/execucoes/{execucao_id}/erros",
    response_model=List[EtlErroResponse],
    summary="Lista os erros detalhados de uma execução do ETL",
)
async def get_etl_execucao_erros(
    execucao_id: int,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    service: AdminService = Depends(get_admin_service),
) -> List[EtlErroResponse]:
    return service.get_etl_execucao_erros(
        execucao_id=execucao_id,
        limit=limit,
        offset=offset,
    )
