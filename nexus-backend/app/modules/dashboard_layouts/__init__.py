"""Layout pessoal das dashboards (blocos visíveis, ordem e tamanho), um por usuário e painel.

O layout só guarda ids de blocos: o frontend descarta os que o perfil não pode ver, e os dados
continuam vindo dos endpoints de cada dashboard. Por isso qualquer usuário logado edita o próprio.
"""
from __future__ import annotations

from typing import Dict, List, Literal, Optional, Protocol, Tuple

from fastapi import APIRouter, Depends, Response, status
from psycopg2.extras import Json
from pydantic import BaseModel, Field

from app.core.database import get_db_cursor
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.schemas import UserResponse

PAINEIS = Literal["admin", "financeiro", "logistica", "polo", "escola", "professor", "aluno"]


class ItemLayout(BaseModel):
    id: str = Field(max_length=64, pattern=r"^[a-z0-9_-]+$")
    tamanho: Literal["P", "M", "G", "inteiro"]
    oculto: bool = False


class Layout(BaseModel):
    itens: List[ItemLayout] = Field(max_length=60)


class DashboardLayoutsRepository(Protocol):
    def obter(self, usuario_id: str, painel: str) -> Optional[dict]: ...
    def salvar(self, usuario_id: str, painel: str, layout: dict) -> None: ...
    def apagar(self, usuario_id: str, painel: str) -> None: ...


class PostgresDashboardLayoutsRepository:
    def obter(self, usuario_id, painel):
        with get_db_cursor() as cur:
            cur.execute("SELECT layout FROM dashboard_layouts WHERE usuario_id = %s AND painel = %s", (usuario_id, painel))
            row = cur.fetchone()
            return row["layout"] if row else None

    def salvar(self, usuario_id, painel, layout):
        with get_db_cursor() as cur:
            cur.execute(
                """INSERT INTO dashboard_layouts (usuario_id, painel, layout) VALUES (%s, %s, %s)
                   ON CONFLICT (usuario_id, painel) DO UPDATE SET layout = EXCLUDED.layout, atualizado_em = now()""",
                (usuario_id, painel, Json(layout)),
            )

    def apagar(self, usuario_id, painel):
        with get_db_cursor() as cur:
            cur.execute("DELETE FROM dashboard_layouts WHERE usuario_id = %s AND painel = %s", (usuario_id, painel))


class InMemoryDashboardLayoutsRepository:
    def __init__(self):
        self.dados: Dict[Tuple[str, str], dict] = {}

    def obter(self, usuario_id, painel):
        return self.dados.get((usuario_id, painel))

    def salvar(self, usuario_id, painel, layout):
        self.dados[(usuario_id, painel)] = layout

    def apagar(self, usuario_id, painel):
        self.dados.pop((usuario_id, painel), None)


_repo: Optional[DashboardLayoutsRepository] = None


def get_dashboard_layouts_repository() -> DashboardLayoutsRepository:
    return _repo or PostgresDashboardLayoutsRepository()


def set_dashboard_layouts_repository(repo: Optional[DashboardLayoutsRepository]) -> None:
    global _repo
    _repo = repo


router = APIRouter(prefix="/dashboards/layout", tags=["Dashboards por perfil"])


@router.get("/{painel}", response_model=Optional[Layout])
async def obter_layout(painel: PAINEIS, user: UserResponse = Depends(get_current_user),
                       repo: DashboardLayoutsRepository = Depends(get_dashboard_layouts_repository)):
    """Layout salvo; ``null`` quando o usuário ainda não personalizou (vale o padrão do painel)."""
    salvo = repo.obter(user.id, painel)
    return Layout.model_validate(salvo) if salvo else None


@router.put("/{painel}", response_model=Layout)
async def salvar_layout(painel: PAINEIS, layout: Layout, user: UserResponse = Depends(get_current_user),
                        repo: DashboardLayoutsRepository = Depends(get_dashboard_layouts_repository)):
    repo.salvar(user.id, painel, layout.model_dump())
    return layout


@router.delete("/{painel}", status_code=status.HTTP_204_NO_CONTENT)
async def restaurar_layout(painel: PAINEIS, user: UserResponse = Depends(get_current_user),
                           repo: DashboardLayoutsRepository = Depends(get_dashboard_layouts_repository)):
    repo.apagar(user.id, painel)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
