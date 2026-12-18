"""Ponto de entrada da aplicação FastAPI NEXUS 2.0."""
from __future__ import annotations

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from psycopg2.errors import UniqueViolation
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.database import close_connection_pool
from app.modules.admin.router import router as admin_router
from app.modules.admin.ficha_router import router as admin_ficha_router
from app.modules.auth.router import router as auth_router
from app.modules.aulas.router import router as aulas_router
from app.modules.ao_vivo.router import router as ao_vivo_router
from app.modules.ava.admin_router import router as ava_admin_router
from app.modules.ava.aluno_router import router as ava_aluno_router
from app.modules.ava.professor_router import router as ava_professor_router
from app.modules.ava.gamificacao.router import router as ava_gamificacao_router
from app.modules.ava.treinamentos.router import router as treinamentos_router
from app.modules.alunos.perfil import router as aluno_perfil_router
from app.modules.alunos_gestao import router as alunos_gestao_router
from app.modules.alunos_gestao import router_aprendizado as aluno_aprendizado_router
from app.modules.chat import router as chat_router
from app.modules.comunicacao import router as comunicacao_router
from app.modules.cupons import router as cupons_router
from app.modules.admin.landing import router as landing_router
from app.modules.dashboards.router import router as dashboards_router
from app.modules.dashboard_layouts import router as dashboard_layouts_router
from app.modules.cursos_disciplinas import router as cursos_disciplinas_router
from app.modules.ead import router as ead_router
from app.modules.ead_vendas.router import loja_router as ead_loja_router, vitrine_router as ead_vitrine_router
from app.modules.ead_vendas.admin_router import router as ead_admin_router
from app.modules.estagios import router as estagios_router
from app.modules.financeiro import router as financeiro_router
from app.modules.avaliacoes import router as avaliacoes_router
from app.modules.notificacoes import router as notificacoes_router
from app.modules.solicitacoes import router as solicitacoes_router
from app.modules.notas_historico import router as notas_historico_router
from app.modules.polos_escolas import router as polos_escolas_router
from app.modules.presencas import router as presencas_router
from app.modules.professores import router as professores_router
from app.modules.transferencias import router as transferencias_router
from app.modules.turmas import router as turmas_router
from app.modules.carga_horaria.router import router as carga_horaria_router
from app.modules.instalacao.middleware import LicencaMiddleware, ModulosMiddleware
from app.modules.instalacao.router import router as instalacao_router

# Nota: os módulos legados de gestão `alunos` e `licencas` foram absorvidos por
# `polos_escolas`. O router isolado de perfil self-service do aluno é registrado
# separadamente, sem expor o CRUD legado. `financeiro` (2.4) substitui os
# antigos `financeiro`/`pedidos_livros` e usa a tabela única `pedidos`.


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    close_connection_pool()


app = FastAPI(
    title="NEXUS 2.0 API",
    description="Backend unificado e modernizado do ecossistema educacional NEXUS 2.0 com os 18 módulos integrados.",
    version="2.0.0",
    lifespan=lifespan,
)

# Documento repetido entre usuários: o índice único do banco é a garantia (vale em todos os cadastros).
_UNICOS_USUARIO = {
    "uq_usuarios_doc_internacional": "Este documento internacional já está cadastrado.",
    "uq_usuarios_cpf": "O CPF informado já está cadastrado.",
}


@app.exception_handler(UniqueViolation)
async def _documento_repetido(request: Request, exc: UniqueViolation):
    mensagem = _UNICOS_USUARIO.get(getattr(exc.diag, "constraint_name", None) or "")
    if mensagem is None:
        raise exc
    return JSONResponse(status_code=409, content={"detail": mensagem})


# Módulos desligados nesta instalação respondem 404. Registrado antes do CORS para que o CORS
# (middleware externo) também cubra essas respostas e continue tratando o preflight.
app.add_middleware(ModulosMiddleware)
# Licença suspensa (só com LICENCA_OBRIGATORIA=1) responde 402; também por dentro do CORS.
app.add_middleware(LicencaMiddleware)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    # Nome dos arquivos exportados (PDF/XLSX/etiqueta) quando frontend e API estão em domínios diferentes.
    expose_headers=["Content-Disposition"],
)

# Inclusão dos Módulos do Sistema
app.include_router(instalacao_router)
app.include_router(auth_router)
app.include_router(aluno_perfil_router)
app.include_router(alunos_gestao_router)
app.include_router(aluno_aprendizado_router)
app.include_router(admin_router)
app.include_router(admin_ficha_router)
# `professores` precisa ser registrado antes de `polos_escolas` para que o
# PUT /professores/{id} completo (retorno com dados do docente) tenha
# precedência sobre a rota homônima legada de polos_escolas.
app.include_router(professores_router)
app.include_router(presencas_router)
app.include_router(aulas_router)
app.include_router(polos_escolas_router)
app.include_router(cursos_disciplinas_router)
app.include_router(carga_horaria_router)
app.include_router(dashboards_router)
app.include_router(dashboard_layouts_router)
app.include_router(turmas_router)
app.include_router(ead_router)
app.include_router(ead_vitrine_router)
app.include_router(ead_loja_router)
app.include_router(ead_admin_router)
app.include_router(notas_historico_router)
app.include_router(cupons_router)
app.include_router(landing_router)
app.include_router(financeiro_router)
app.include_router(avaliacoes_router)
app.include_router(notificacoes_router)
app.include_router(solicitacoes_router)
app.include_router(transferencias_router)
app.include_router(comunicacao_router)
app.include_router(chat_router)
app.include_router(estagios_router)
app.include_router(ava_admin_router)
app.include_router(ava_aluno_router)
app.include_router(ava_professor_router)
app.include_router(ava_gamificacao_router)
app.include_router(treinamentos_router)
app.include_router(ao_vivo_router)


@app.get("/health", tags=["Health"])
async def health_check():
    return {"status": "ok", "version": "2.0.0", "environment": settings.ENVIRONMENT}
