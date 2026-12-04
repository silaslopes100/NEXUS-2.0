"""Material de Apoio do professor: /ava/professor.

Lista as disciplinas cujo conteúdo do AVA o professor pode consultar (somente leitura, pelo
player em pré-visualização). Professor Polo vê as disciplinas a que está vinculado; professor EAD
vê todas as disciplinas ativas.
"""
from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.database import get_db_cursor
from app.modules.auth.dependencies import require_role
from app.modules.auth.roles import perfil_do_usuario
from app.modules.auth.schemas import UserResponse
from app.modules.ava.acesso import professor_do_usuario

router = APIRouter(prefix="/ava/professor", tags=["AVA: Material de Apoio do professor"])


class DisciplinaApoioOut(BaseModel):
    id: str
    nome: str
    curso_id: Optional[str] = None
    curso_nome: Optional[str] = None
    semestre: Optional[int] = None
    capa_url: Optional[str] = None
    vinculada: bool = False
    total_capitulos: int = 0
    total_aulas: int = 0
    tem_ava: bool = False


class MaterialApoioOut(BaseModel):
    tipo_professor: str
    disciplinas: List[DisciplinaApoioOut]


_SQL = """
    WITH caps AS (
        SELECT cap.disciplina_id, count(DISTINCT cap.id) AS total_capitulos, count(a.id) AS total_aulas
        FROM ava_capitulos cap
        LEFT JOIN ava_aulas a ON a.capitulo_id = cap.id AND a.publicado
        WHERE cap.disciplina_id IS NOT NULL AND cap.publicado
        GROUP BY cap.disciplina_id
    ),
    vinc AS (
        SELECT DISTINCT pd.disciplina_id
        FROM professor_disciplinas pd
        JOIN professores p ON p.id = pd.professor_id
        WHERE p.usuario_id = %(usuario_id)s
    )
    SELECT d.id::text AS id, d.nome, d.curso_id::text AS curso_id, cu.nome AS curso_nome, d.semestre,
           cfg.capa_url, (v.disciplina_id IS NOT NULL) AS vinculada,
           COALESCE(caps.total_capitulos, 0) AS total_capitulos, COALESCE(caps.total_aulas, 0) AS total_aulas
    FROM disciplinas d
    LEFT JOIN cursos cu ON cu.id = d.curso_id
    LEFT JOIN ava_disciplina_config cfg ON cfg.disciplina_id = d.id
    LEFT JOIN caps ON caps.disciplina_id = d.id
    LEFT JOIN vinc v ON v.disciplina_id = d.id
    WHERE (%(todas)s AND d.ativo) OR v.disciplina_id IS NOT NULL
    ORDER BY cu.nome NULLS LAST, d.semestre NULLS LAST, d.ordem, d.nome
"""


@router.get("/disciplinas", response_model=MaterialApoioOut)
async def disciplinas(user: UserResponse = Depends(require_role(["admin", "professor"]))):
    if perfil_do_usuario(user) == "admin":
        tipo = "admin"
    else:
        professor = professor_do_usuario(str(user.id))
        tipo = professor["tipo"] if professor else "polo"
    with get_db_cursor() as cur:
        cur.execute(_SQL, {"usuario_id": str(user.id), "todas": tipo in ("admin", "ead")})
        linhas = cur.fetchall()
    return MaterialApoioOut(
        tipo_professor=tipo,
        disciplinas=[DisciplinaApoioOut(**r, tem_ava=int(r["total_aulas"] or 0) > 0) for r in linhas],
    )
