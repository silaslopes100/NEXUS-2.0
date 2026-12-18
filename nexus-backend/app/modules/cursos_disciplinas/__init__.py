"""Módulo de Cursos, Disciplinas e Conteúdos AVA do NEXUS 2.0."""
from __future__ import annotations

import uuid
from typing import Any, Dict, List, Literal, Optional
from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from fastapi.responses import FileResponse
from psycopg2.errors import ForeignKeyViolation
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.blob_upload import MB, EscopoUpload
from app.core.config import settings
from app.core.database import get_db_cursor
from app.modules.auth.dependencies import get_current_user, require_role
from app.modules.auth.schemas import UserResponse
from app.modules.comunicacao.schemas import ArquivoIn, UploadIn, UploadOut
from app.modules.professores.access import exigir_vinculo_disciplina

router = APIRouter(prefix="/cursos-disciplinas", tags=["Cursos & Disciplinas"])

NivelAcademico = Literal[
    "bacharelado",
    "licenciatura",
    "tecnologo",
    "pos_graduacao",
    "mestrado",
    "curso_livre",
]
ModalidadeCurso = Literal["hibrido", "presencial", "ead"]
StatusCurso = Literal["ativo", "cancelado"]
# "polo" e "inativo" só existem em cursos importados do legado; a edição precisa preservá-los.
ModalidadeCursoEdicao = Literal["hibrido", "presencial", "ead", "polo"]
StatusCursoEdicao = Literal["ativo", "cancelado", "inativo"]
ModoVendaEad = Literal["curso", "disciplina", "turma"]

# Capa do curso: armazenamento público, porque aparece na página inicial (aberta sem login).
CAPAS_UPLOAD = EscopoUpload(
    prefixo="cursos_capas",
    categorias={"imagem": (5 * MB, {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"})},
    rota_local="/cursos-disciplinas/capas/local",
    rotulo="capa do curso",
    nome_item="Imagem de capa",
)


def _validar_capa(arquivo: ArquivoIn) -> str:
    return CAPAS_UPLOAD.validar_anexo(url=arquivo.url, pathname=arquivo.pathname, nome=arquivo.nome,
                                      mime=arquivo.mime, tamanho=arquivo.tamanho).url


class CursoSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: Optional[str] = None
    nome: str = Field(min_length=2, max_length=255)
    descricao: Optional[str] = None
    modalidade: str = "hibrido"
    # RN02: soma das disciplinas ativas (calculada; nunca editada à mão).
    carga_horaria_total: Optional[int] = 0
    aulas_previstas_total: Optional[int] = 0
    semestres: int = 3
    status: str = "ativo"
    nivel_academico: Optional[NivelAcademico] = None
    calendario_id: Optional[str] = None
    calendario_nome: Optional[str] = None  # só preenchido no detalhe (GET /cursos/{id})
    # Curso livre: preço único do curso inteiro na vitrine EAD (vazio = não está à venda).
    valor_ead: Optional[float] = None
    # Curso livre: curso (preço único), disciplina (uma a uma, sem turma) ou turma (calendário da Turma EAD).
    modo_venda_ead: ModoVendaEad = "curso"
    capa_url: Optional[str] = None  # só leitura: a escrita usa `capa` (arquivo validado)


def _arredondar_valor(valor: Optional[float]) -> Optional[float]:
    return None if valor is None else round(valor, 2)


class CursoCreateSchema(CursoSchema):
    nome: str = Field(min_length=2, max_length=255)
    descricao: str = Field(min_length=1)
    modalidade: ModalidadeCurso
    carga_horaria_total: Optional[int] = None  # ignorado: calculado pelas disciplinas (RN02)
    semestres: int = Field(gt=0)
    status: StatusCurso
    nivel_academico: NivelAcademico
    # Com calendário vinculado, o curso segue as regras dele. Sem calendário (None), não é possível criar turmas.
    calendario_id: Optional[uuid.UUID] = None
    disciplina_ids: List[uuid.UUID] = Field(default_factory=list)
    valor_ead: Optional[float] = Field(default=None, gt=0, le=999_999.99)
    modo_venda_ead: ModoVendaEad = "curso"
    capa: Optional[ArquivoIn] = None

    @field_validator("valor_ead")
    @classmethod
    def _arredondar(cls, valor: Optional[float]) -> Optional[float]:
        return _arredondar_valor(valor)


class CursoUpdateSchema(BaseModel):
    nome: str = Field(min_length=2, max_length=255)
    descricao: str = Field(min_length=1)
    modalidade: ModalidadeCursoEdicao
    carga_horaria_total: Optional[int] = None  # ignorado: calculado pelas disciplinas (RN02)
    semestres: int = Field(gt=0)
    status: StatusCursoEdicao
    nivel_academico: NivelAcademico
    # None desvincula o Calendário Acadêmico do curso.
    calendario_id: Optional[uuid.UUID] = None
    # None mantém os vínculos atuais; uma lista substitui todos os vínculos do curso.
    disciplina_ids: Optional[List[uuid.UUID]] = None
    valor_ead: Optional[float] = Field(default=None, gt=0, le=999_999.99)
    modo_venda_ead: ModoVendaEad = "curso"
    # Sem `capa` nem `remover_capa`, a capa atual é mantida.
    capa: Optional[ArquivoIn] = None
    remover_capa: bool = False

    @field_validator("valor_ead")
    @classmethod
    def _arredondar(cls, valor: Optional[float]) -> Optional[float]:
        return _arredondar_valor(valor)


class CursosPaginaSchema(BaseModel):
    items: List[CursoSchema]
    total: int
    limit: int
    offset: int


class DisciplinaSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: Optional[str] = None
    curso_id: Optional[str] = None
    semestre: Optional[int] = Field(default=1, ge=0)
    nome: str = Field(min_length=1, max_length=255)
    ordem: int = 0
    carga_horaria: Optional[int] = Field(default=40, ge=0)
    qtd_aulas_prevista: Optional[int] = Field(default=10, ge=0)
    tipo: str = Field(default="presencial", min_length=1, max_length=16)
    eh_extra_grade: bool = False
    preco: Optional[float] = Field(default=None, ge=0)  # preço do kit (livro + licença), R$
    peso_livro_g: Optional[int] = Field(default=None, ge=0)
    ativo: bool = True  # inativa: fora do catálogo de compra e do preço do Curso
    sku: Optional[str] = None
    ead_prazo_dias: Optional[int] = None  # turma EAD: dias para concluir (vazio = padrão do calendário)


class DisciplinaWriteSchema(BaseModel):
    curso_id: Optional[str] = None
    semestre: Optional[int] = Field(default=1, ge=0)
    nome: str = Field(min_length=1, max_length=255)
    ordem: int = 0
    # RN01: carga horária (padrão 40 h) e quantidade de aulas previstas, ambas > 0.
    carga_horaria: int = Field(default=40, gt=0)
    qtd_aulas_prevista: int = Field(default=2, gt=0)
    tipo: str = Field(default="presencial", min_length=1, max_length=16)
    eh_extra_grade: bool = False
    # Preço do kit da disciplina (1 livro + 1 licença). Com preço, o kit fica à venda na compra por Curso;
    # sem preço, o kit fica inativo. Fonte única: o produto "kit" é sincronizado a partir daqui.
    preco: Optional[float] = Field(default=None, ge=0, le=9_999_999_999.99)
    peso_livro_g: Optional[int] = Field(default=None, ge=0, le=100000)  # etiqueta/frete
    ativo: bool = True
    # SKU do kit. Vazio: gerado automaticamente (KIT-<id da disciplina>).
    sku: Optional[str] = Field(default=None, max_length=64)
    # Turma EAD: dias para concluir depois de liberada. Vazio: padrão do Calendário Acadêmico.
    ead_prazo_dias: Optional[int] = Field(default=None, gt=0, le=730)

    @field_validator("sku")
    @classmethod
    def _normalizar_sku(cls, valor: Optional[str]) -> Optional[str]:
        valor = (valor or "").strip().upper()
        return valor or None

    @field_validator("preco")
    @classmethod
    def _arredondar_preco(cls, valor: Optional[float]) -> Optional[float]:
        return None if valor is None else round(valor, 2)


class DisciplinaConteudoSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: Optional[str] = None
    disciplina_id: str
    titulo: Optional[str] = None
    tipo_midia: Optional[str] = "video"
    url_arquivo: Optional[str] = None
    ordem: int = 0


class ProfessorVinculadoSchema(BaseModel):
    professor_id: str
    usuario_id: Optional[str] = None
    nome: str
    email: Optional[str] = None
    polo_nome: Optional[str] = None
    escola_nome: Optional[str] = None
    valor_hora_aula: Optional[float] = None
    quantidade_aulas: int = 0


_cursos_db: Dict[str, Dict[str, Any]] = {}
_disciplinas_db: Dict[str, Dict[str, Any]] = {}
_conteudos_db: Dict[str, Dict[str, Any]] = {}

CURSO_COM_VINCULOS_DETAIL = (
    "Não é possível excluir um curso que possui disciplinas, turmas, calendários, "
    "matrículas EAD ou certificados vinculados."
)


def _totais(disciplinas: List[Dict[str, Any]]) -> Dict[str, int]:
    """RN02: carga e aulas previstas do curso = soma das disciplinas ativas.

    No banco, o trigger `trg_disciplinas_recalcular_curso` mantém os mesmos totais.
    """
    ativas = [d for d in disciplinas if d.get("ativo", True) is not False]
    return {
        "carga_horaria_total": sum(int(d.get("carga_horaria") or 0) for d in ativas),
        "aulas_previstas_total": sum(int(d.get("qtd_aulas_prevista") or 0) for d in ativas),
    }


def _vincular_disciplinas(cur: Any, curso_id: str, disciplina_ids: List[str]) -> List[Dict[str, Any]]:
    cur.execute(
        """
        UPDATE disciplinas
        SET curso_id = %s, atualizado_em = now()
        WHERE id = ANY(%s::uuid[])
        RETURNING id, carga_horaria, qtd_aulas_prevista, ativo
        """,
        (curso_id, disciplina_ids),
    )
    linhas = [dict(row) for row in cur.fetchall()]
    updated_ids = {str(row["id"]) for row in linhas}
    if updated_ids != set(disciplina_ids):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Uma ou mais disciplinas não foram encontradas.",
        )
    return linhas


def _calendario_str(calendario_id: Optional[uuid.UUID]) -> Optional[str]:
    return str(calendario_id) if calendario_id else None


def _calendario_inexistente() -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Calendário Acadêmico não encontrado")


@router.get(
    "/cursos",
    response_model=List[CursoSchema],
    # professor: o professor EAD escolhe o curso no editor do AVA.
    dependencies=[Depends(require_role(["admin", "polo", "escola", "logistica", "professor"]))],
)
async def list_cursos():
    try:
        with get_db_cursor() as cur:
            cur.execute(
                """
                SELECT id, nome, descricao, modalidade, carga_horaria_total, aulas_previstas_total,
                       semestres, status, nivel_academico, calendario_id::text AS calendario_id, valor_ead, modo_venda_ead, capa_url
                FROM cursos
                ORDER BY nome
                """
            )
            return [dict(r) for r in cur.fetchall()]
    except Exception:
        return list(_cursos_db.values())


@router.get(
    "/cursos/paginados",
    response_model=CursosPaginaSchema,
    dependencies=[Depends(require_role(["admin", "polo", "escola"]))],
)
async def list_cursos_paginados(
    q: Optional[str] = Query(None, max_length=255),
    limit: int = Query(10, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    search_term = q.strip().lower() if q and q.strip() else None
    if not settings.PG_DSN:
        filtered = list(_cursos_db.values())
        if search_term:
            filtered = [
                course
                for course in filtered
                if search_term in (course.get("nome") or "").lower()
                or search_term in (course.get("descricao") or "").lower()
            ]
        filtered.sort(
            key=lambda course: (
                (course.get("nome") or "").lower(),
                str(course.get("id") or ""),
            )
        )
        total = len(filtered)
        return {
            "items": filtered[offset : offset + limit],
            "total": total,
            "limit": limit,
            "offset": offset,
        }

    conditions = ""
    params: List[Any] = []
    if search_term:
        conditions = "WHERE lower(nome) LIKE %s OR lower(coalesce(descricao, '')) LIKE %s"
        pattern = f"%{search_term}%"
        params.extend([pattern, pattern])

    with get_db_cursor() as cur:
        cur.execute(f"SELECT COUNT(*) AS total FROM cursos {conditions}", tuple(params))
        total_row = cur.fetchone()
        total = int(total_row["total"]) if total_row else 0

        cur.execute(
            f"""
            SELECT id, nome, descricao, modalidade, carga_horaria_total, aulas_previstas_total,
                   semestres, status, nivel_academico, calendario_id::text AS calendario_id, valor_ead, modo_venda_ead, capa_url
            FROM cursos
            {conditions}
            ORDER BY nome, id
            LIMIT %s OFFSET %s
            """,
            tuple(params + [limit, offset]),
        )
        return {
            "items": [dict(row) for row in cur.fetchall()],
            "total": total,
            "limit": limit,
            "offset": offset,
        }


@router.get(
    "/cursos/{curso_id}",
    response_model=CursoSchema,
    dependencies=[Depends(require_role(["admin", "polo", "escola"]))],
)
async def get_curso(curso_id: uuid.UUID):
    uid = str(curso_id)
    if not settings.PG_DSN:
        curso = _cursos_db.get(uid)
        if curso is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Curso não encontrado")
        return curso

    with get_db_cursor() as cur:
        cur.execute(
            """
            SELECT c.id, c.nome, c.descricao, c.modalidade, c.carga_horaria_total, c.aulas_previstas_total,
                   c.semestres, c.status, c.nivel_academico, c.calendario_id::text AS calendario_id,
                   c.valor_ead, c.modo_venda_ead, c.capa_url, ca.nome AS calendario_nome
              FROM cursos c
              LEFT JOIN calendarios_academicos ca ON ca.id = c.calendario_id
             WHERE c.id = %s
            """,
            (uid,),
        )
        row = cur.fetchone()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Curso não encontrado")
    return dict(row)


@router.post("/capas/upload", response_model=UploadOut, dependencies=[Depends(require_role(["admin"]))])
async def preparar_upload_capa(payload: UploadIn):
    """Capa do curso (JPEG, PNG ou WebP até 5 MB): devolve o token para envio direto ao armazenamento."""
    return CAPAS_UPLOAD.emitir_upload(payload.nome, payload.mime, payload.tamanho)


@router.post("/capas/local", dependencies=[Depends(require_role(["admin"]))])
async def upload_capa_local(pathname: str, arquivo: UploadFile = File(...)):
    """Somente desenvolvimento (sem CHAT_BLOB_READ_WRITE_TOKEN)."""
    return await CAPAS_UPLOAD.salvar_local(pathname, arquivo)


@router.get("/capas/local/{arquivo}")
async def ler_capa_local(arquivo: str):
    """Somente desenvolvimento: serve a capa salva em disco (pública, como a página inicial)."""
    return FileResponse(CAPAS_UPLOAD.caminho_local(arquivo), headers={"Cache-Control": "public, max-age=3600"})


@router.post("/cursos", response_model=CursoSchema, status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_role(["admin"]))])
async def create_curso(dados: CursoCreateSchema):
    new_id = str(uuid.uuid4())
    disciplina_ids = list(dict.fromkeys(str(disciplina_id) for disciplina_id in dados.disciplina_ids))
    c_dict = dados.model_dump(exclude={"disciplina_ids", "capa", "capa_url"})
    c_dict["id"] = new_id
    c_dict["capa_url"] = _validar_capa(dados.capa) if dados.capa else None
    c_dict["calendario_id"] = _calendario_str(dados.calendario_id)
    if not settings.PG_DSN:
        missing_ids = [disciplina_id for disciplina_id in disciplina_ids if disciplina_id not in _disciplinas_db]
        if missing_ids:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Uma ou mais disciplinas não foram encontradas.",
            )
        for disciplina_id in disciplina_ids:
            _disciplinas_db[disciplina_id]["curso_id"] = new_id
        c_dict.update(_totais([_disciplinas_db[d] for d in disciplina_ids]))
        _cursos_db[new_id] = c_dict
        return c_dict

    try:
        with get_db_cursor() as cur:
            cur.execute(
                """
            INSERT INTO cursos (
                id, nome, descricao, modalidade, carga_horaria_total, semestres,
                status, nivel_academico, calendario_id, valor_ead, modo_venda_ead, capa_url, criado_em, atualizado_em
            )
            VALUES (%s, %s, %s, %s, 0, %s, %s, %s, %s, %s, %s, %s, now(), now())
            """,
                (
                    new_id,
                    dados.nome,
                    dados.descricao,
                    dados.modalidade,
                    dados.semestres,
                    dados.status,
                    dados.nivel_academico,
                    _calendario_str(dados.calendario_id),
                    dados.valor_ead,
                    dados.modo_venda_ead,
                    c_dict["capa_url"],
                ),
            )
            vinculadas = _vincular_disciplinas(cur, new_id, disciplina_ids) if disciplina_ids else []
    except ForeignKeyViolation as exc:
        raise _calendario_inexistente() from exc
    c_dict.update(_totais(vinculadas))
    return c_dict


@router.put(
    "/cursos/{curso_id}",
    response_model=CursoSchema,
    dependencies=[Depends(require_role(["admin"]))],
)
async def update_curso(curso_id: uuid.UUID, dados: CursoUpdateSchema):
    uid = str(curso_id)
    muda_capa = dados.capa is not None or dados.remover_capa
    capa_url = _validar_capa(dados.capa) if dados.capa else None
    capa_antiga: Optional[str] = None
    disciplina_ids = (
        None
        if dados.disciplina_ids is None
        else list(dict.fromkeys(str(disciplina_id) for disciplina_id in dados.disciplina_ids))
    )
    if not settings.PG_DSN:
        current = _cursos_db.get(uid)
        if current is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Curso não encontrado")
        if disciplina_ids is not None:
            if any(disciplina_id not in _disciplinas_db for disciplina_id in disciplina_ids):
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Uma ou mais disciplinas não foram encontradas.",
                )
            for disciplina_id, disciplina in _disciplinas_db.items():
                if disciplina_id in disciplina_ids:
                    disciplina["curso_id"] = uid
                elif disciplina.get("curso_id") == uid:
                    disciplina["curso_id"] = None
        current.update(dados.model_dump(exclude={"disciplina_ids", "carga_horaria_total", "capa", "remover_capa"}))
        if muda_capa:
            capa_antiga, current["capa_url"] = current.get("capa_url"), capa_url
        current["calendario_id"] = _calendario_str(dados.calendario_id)
        current.update(_totais([d for d in _disciplinas_db.values() if d.get("curso_id") == uid]))
        if capa_antiga and capa_antiga != capa_url:
            await CAPAS_UPLOAD.excluir([capa_antiga])
        return current

    try:
        with get_db_cursor() as cur:
            if muda_capa:
                cur.execute("SELECT capa_url FROM cursos WHERE id = %s FOR UPDATE", (uid,))
                capa_antiga = (cur.fetchone() or {}).get("capa_url")
            cur.execute(
                """
            UPDATE cursos
            SET nome = %s, descricao = %s, modalidade = %s, calendario_id = %s,
                semestres = %s, status = %s, nivel_academico = %s, valor_ead = %s, modo_venda_ead = %s,
                capa_url = CASE WHEN %s THEN %s ELSE capa_url END, atualizado_em = now()
            WHERE id = %s
            RETURNING id, nome, descricao, modalidade, carga_horaria_total, aulas_previstas_total,
                      semestres, status, nivel_academico, calendario_id::text AS calendario_id, valor_ead, modo_venda_ead, capa_url
            """,
                (
                    dados.nome,
                    dados.descricao,
                    dados.modalidade,
                    _calendario_str(dados.calendario_id),
                    dados.semestres,
                    dados.status,
                    dados.nivel_academico,
                    dados.valor_ead,
                    dados.modo_venda_ead,
                    muda_capa,
                    capa_url,
                    uid,
                ),
            )
            row = cur.fetchone()
            if row is None:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Curso não encontrado")
            resultado = dict(row)
            if disciplina_ids is not None:
                cur.execute(
                    """
                UPDATE disciplinas
                SET curso_id = NULL, atualizado_em = now()
                WHERE curso_id = %s AND NOT (id = ANY(%s::uuid[]))
                """,
                    (uid, disciplina_ids),
                )
                vinculadas = _vincular_disciplinas(cur, uid, disciplina_ids) if disciplina_ids else []
                # O trigger recalcula no banco; a resposta já reflete os novos vínculos.
                resultado.update(_totais(vinculadas))
            if dados.calendario_id is not None:
                # Turmas abertas do curso seguem a vigência do calendário (que pode ter mudado agora);
                # curso desvinculado: elas mantêm as datas atuais.
                cur.execute(
                    """
                    WITH alvo AS (
                        SELECT t.id, t.data_inicio AS inicio_antes, t.data_fim AS fim_antes, ca.data_inicio, ca.data_fim
<<<<<<< HEAD
                          FROM turmas t JOIN calendarios_academicos ca ON ca.id = %s
=======
                          FROM turmas t
                          JOIN calendarios_academicos ca ON ca.id = public.calendario_do_modulo(t.curso_id, t.modulo_atual)
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
                         WHERE t.curso_id = %s AND t.concluida_em IS NULL AND t.cancelada_em IS NULL
                           AND (t.data_inicio IS DISTINCT FROM ca.data_inicio OR t.data_fim IS DISTINCT FROM ca.data_fim)
                    ), alteradas AS (
                        UPDATE turmas t SET data_inicio = alvo.data_inicio, data_fim = alvo.data_fim, atualizado_em = now()
                          FROM alvo WHERE t.id = alvo.id
                        RETURNING t.id, alvo.inicio_antes, alvo.fim_antes, alvo.data_inicio, alvo.data_fim
                    )
                    INSERT INTO logs_auditoria (acao, entidade, entidade_id, dados_antes, dados_depois, criado_em, atualizado_em)
                    SELECT 'turma_datas_sincronizadas', 'turmas', a.id::text,
                           jsonb_build_object('data_inicio', a.inicio_antes, 'data_fim', a.fim_antes),
                           jsonb_build_object('data_inicio', a.data_inicio, 'data_fim', a.data_fim, 'origem', 'curso'),
                           now(), now()
                      FROM alteradas a
                    """,
<<<<<<< HEAD
                    (_calendario_str(dados.calendario_id), uid),
=======
                    (uid,),
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
                )
    except ForeignKeyViolation as exc:
        raise _calendario_inexistente() from exc
    if capa_antiga and capa_antiga != capa_url:
        await CAPAS_UPLOAD.excluir([capa_antiga])  # depois do commit
    return resultado


@router.delete(
    "/cursos/{curso_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_role(["admin"]))],
)
async def delete_curso(curso_id: uuid.UUID) -> Response:
    uid = str(curso_id)
    if not settings.PG_DSN:
        from app.modules.turmas import _turmas_db

        if uid not in _cursos_db:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Curso não encontrado")
        vinculados = (*_disciplinas_db.values(), *_turmas_db.values())
        if any(item.get("curso_id") == uid for item in vinculados):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=CURSO_COM_VINCULOS_DETAIL)
        await CAPAS_UPLOAD.excluir([_cursos_db.pop(uid).get("capa_url")])
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    # As FKs usam ON DELETE SET NULL: sem esta verificação, os registros ficariam órfãos.
    references_sql = """
        SELECT
            EXISTS (SELECT 1 FROM disciplinas WHERE curso_id = %s)
            OR EXISTS (SELECT 1 FROM turmas WHERE curso_id = %s)
            OR EXISTS (SELECT 1 FROM matriculas_ead WHERE curso_id = %s)
            OR EXISTS (SELECT 1 FROM certificados WHERE curso_id = %s)
            AS em_uso
    """
    with get_db_cursor() as cur:
        cur.execute("SELECT id, capa_url FROM cursos WHERE id = %s FOR UPDATE", (uid,))
        curso = cur.fetchone()
        if curso is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Curso não encontrado")

        cur.execute(references_sql, (uid,) * 4)
        row = cur.fetchone()
        if row is None or row["em_uso"]:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=CURSO_COM_VINCULOS_DETAIL)

        cur.execute("DELETE FROM cursos WHERE id = %s", (uid,))
    await CAPAS_UPLOAD.excluir([curso.get("capa_url")])  # depois do commit; ignora vazio
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/disciplinas",
    response_model=List[DisciplinaSchema],
    # financeiro: leitura para o catálogo de produtos de licença (por disciplina).
    dependencies=[Depends(require_role(["admin", "polo", "escola", "financeiro"]))],
)
async def list_disciplinas(
    curso_id: Optional[str] = None,
    semestre: Optional[int] = Query(None, ge=0),
    ativo: Optional[bool] = None,
):
    if not settings.PG_DSN:
        discs = list(_disciplinas_db.values())
        if curso_id:
            discs = [d for d in discs if d.get("curso_id") == curso_id]
        if semestre is not None:
            discs = [d for d in discs if d.get("semestre") == semestre]
        if ativo is not None:
            discs = [d for d in discs if bool(d.get("ativo", True)) == ativo]
        return discs

    sql = ("SELECT id, curso_id, semestre, nome, ordem, carga_horaria, qtd_aulas_prevista, tipo, eh_extra_grade, "
           "preco, peso_livro_g, ativo, sku, ead_prazo_dias FROM disciplinas")
    conds = []
    params = []
    if ativo is not None:
        conds.append("ativo = %s")
        params.append(ativo)
    if curso_id:
        conds.append("curso_id = %s")
        params.append(curso_id)
    if semestre is not None:
        conds.append("semestre = %s")
        params.append(semestre)
    if conds:
        sql += " WHERE " + " AND ".join(conds)
    sql += " ORDER BY ordem ASC"
    with get_db_cursor() as cur:
        cur.execute(sql, tuple(params))
        return [dict(r) for r in cur.fetchall()]


@router.get(
    "/disciplinas/{disciplina_id}/professores",
    response_model=List[ProfessorVinculadoSchema],
    dependencies=[Depends(require_role(["admin"]))],
)
async def list_professores_disciplina(disciplina_id: uuid.UUID):
    uid = str(disciplina_id)
    if not settings.PG_DSN:
        if uid not in _disciplinas_db:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Disciplina não encontrada")
        return []

    with get_db_cursor() as cur:
        cur.execute("SELECT id FROM disciplinas WHERE id = %s LIMIT 1", (uid,))
        if cur.fetchone() is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Disciplina não encontrada")

        cur.execute(
            """
            WITH professores_vinculados AS (
                SELECT professor_id
                FROM professor_disciplinas
                WHERE disciplina_id = %s AND turma_id IS NULL
                UNION
                SELECT prof.id
                FROM professores prof
                JOIN disciplinas disc ON disc.id = %s
                CROSS JOIN LATERAL jsonb_array_elements_text(
                    CASE
                        WHEN jsonb_typeof(prof.materias) = 'array' THEN prof.materias
                        ELSE '[]'::jsonb
                    END
                ) AS materia(nome)
                WHERE lower(trim(materia.nome)) = lower(trim(disc.nome))
            )
            SELECT
                prof.id::text AS professor_id,
                prof.usuario_id::text AS usuario_id,
                concat_ws(' ', usuario.nome, usuario.sobrenome) AS nome,
                usuario.email,
                polo.nome AS polo_nome,
                escola.nome AS escola_nome,
                prof.valor_hora_aula,
                COALESCE(prof.quantidade_aulas, 0) AS quantidade_aulas
            FROM professores_vinculados vinculo
            JOIN professores prof ON prof.id = vinculo.professor_id
            LEFT JOIN usuarios usuario ON usuario.id = prof.usuario_id
            LEFT JOIN polos polo ON polo.id = prof.polo_id
            LEFT JOIN escolas escola ON escola.id = prof.escola_id
            ORDER BY usuario.nome, usuario.sobrenome, usuario.email
            """,
            (uid, uid),
        )
        return [dict(row) for row in cur.fetchall()]


@router.post(
    "/disciplinas",
    response_model=DisciplinaSchema,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_role(["admin"]))],
)
async def create_disciplina(dados: DisciplinaWriteSchema):
    new_id = str(uuid.uuid4())
    d_dict = dados.model_dump()
    d_dict["id"] = new_id
    d_dict["sku"] = dados.sku or sku_padrao(new_id)
    if not settings.PG_DSN:
        _exigir_sku_livre_memoria(d_dict["sku"], new_id)
        _disciplinas_db[new_id] = d_dict
        return d_dict

    sql = """
        INSERT INTO disciplinas (
            id, curso_id, semestre, nome, ordem, carga_horaria,
            qtd_aulas_prevista, tipo, eh_extra_grade, preco, peso_livro_g, ativo, sku, ead_prazo_dias,
            criado_em, atualizado_em
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, now(), now())
        RETURNING id, curso_id, semestre, nome, ordem, carga_horaria,
                  qtd_aulas_prevista, tipo, eh_extra_grade, preco, peso_livro_g, ativo, sku, ead_prazo_dias
    """
    params = (
        new_id,
        dados.curso_id,
        dados.semestre,
        dados.nome,
        dados.ordem,
        dados.carga_horaria,
        dados.qtd_aulas_prevista,
        dados.tipo,
        dados.eh_extra_grade,
        dados.preco,
        dados.peso_livro_g,
        dados.ativo,
        d_dict["sku"],
        dados.ead_prazo_dias,
    )
    with get_db_cursor() as cur:
        _exigir_sku_livre(cur, d_dict["sku"], new_id)
        cur.execute(sql, params)
        row = cur.fetchone()
        if row is None:
            raise RuntimeError("Não foi possível cadastrar a disciplina.")
        _sincronizar_kit(cur, dict(row))
        return dict(row)


@router.put(
    "/disciplinas/{disciplina_id}",
    response_model=DisciplinaSchema,
    dependencies=[Depends(require_role(["admin"]))],
)
async def update_disciplina(disciplina_id: uuid.UUID, dados: DisciplinaWriteSchema):
    uid = str(disciplina_id)
    updated = dados.model_dump()
    if not settings.PG_DSN:
        current = _disciplinas_db.get(uid)
        if current is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Disciplina não encontrada")
        updated["sku"] = dados.sku or current.get("sku") or sku_padrao(uid)
        _exigir_sku_livre_memoria(updated["sku"], uid)
        current.update(updated)
        return current

    sql = """
        UPDATE disciplinas
        SET curso_id = %s, semestre = %s, nome = %s, ordem = %s,
            carga_horaria = %s, qtd_aulas_prevista = %s, tipo = %s,
            eh_extra_grade = %s, preco = %s, peso_livro_g = %s, ativo = %s,
            sku = COALESCE(%s, sku), ead_prazo_dias = %s, atualizado_em = now()
        WHERE id = %s
        RETURNING id, curso_id, semestre, nome, ordem, carga_horaria,
                  qtd_aulas_prevista, tipo, eh_extra_grade, preco, peso_livro_g, ativo, sku, ead_prazo_dias
    """
    params = (
        dados.curso_id,
        dados.semestre,
        dados.nome,
        dados.ordem,
        dados.carga_horaria,
        dados.qtd_aulas_prevista,
        dados.tipo,
        dados.eh_extra_grade,
        dados.preco,
        dados.peso_livro_g,
        dados.ativo,
        dados.sku,
        dados.ead_prazo_dias,
        uid,
    )
    with get_db_cursor() as cur:
        if dados.sku:
            _exigir_sku_livre(cur, dados.sku, uid)
        cur.execute(sql, params)
        row = cur.fetchone()
        if row is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Disciplina não encontrada")
        _sincronizar_kit(cur, dict(row))
        return dict(row)


@router.delete(
    "/disciplinas/{disciplina_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_role(["admin"]))],
)
async def delete_disciplina(disciplina_id: uuid.UUID) -> Response:
    uid = str(disciplina_id)
    if not settings.PG_DSN:
        if uid not in _disciplinas_db:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Disciplina não encontrada")
        if any(content.get("disciplina_id") == uid for content in _conteudos_db.values()):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Não é possível excluir uma disciplina que possui conteúdos ou vínculos acadêmicos.",
            )
        del _disciplinas_db[uid]
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    references_sql = """
        SELECT
            EXISTS (SELECT 1 FROM disciplina_conteudos WHERE disciplina_id = %s)
            OR EXISTS (SELECT 1 FROM professor_disciplinas WHERE disciplina_id = %s)
            OR EXISTS (SELECT 1 FROM compras_disciplina_ead WHERE disciplina_id = %s)
            OR EXISTS (SELECT 1 FROM avisos_liberacao_ead WHERE disciplina_id = %s)
            OR EXISTS (SELECT 1 FROM notas WHERE disciplina_id = %s)
            OR EXISTS (SELECT 1 FROM historico_unificado WHERE disciplina_id = %s)
            OR EXISTS (SELECT 1 FROM licencas_estoque WHERE materia_id = %s)
            OR EXISTS (SELECT 1 FROM licencas_atribuidas WHERE disciplina_id = %s)
            OR EXISTS (SELECT 1 FROM pedidos_itens WHERE disciplina_id = %s)
            OR EXISTS (SELECT 1 FROM produtos WHERE disciplina_id = %s AND tipo <> 'kit')
            AS em_uso
    """
    with get_db_cursor() as cur:
        cur.execute("SELECT id FROM disciplinas WHERE id = %s FOR UPDATE", (uid,))
        if cur.fetchone() is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Disciplina não encontrada")

        cur.execute(references_sql, (uid,) * 10)
        row = cur.fetchone()
        if row is None or row["em_uso"]:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Não é possível excluir uma disciplina que possui conteúdos ou vínculos acadêmicos.",
            )

        # O kit da própria disciplina (nunca vendido, checado acima por pedidos_itens) sai junto.
        cur.execute("DELETE FROM produtos WHERE disciplina_id = %s AND tipo = 'kit'", (uid,))
        cur.execute("DELETE FROM disciplinas WHERE id = %s", (uid,))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def sku_padrao(disciplina_id: str) -> str:
    """SKU gerado quando o admin não informa um (mesmo formato usado desde a criação dos kits)."""
    return f"KIT-{str(disciplina_id).replace('-', '').upper()}"


SKU_EM_USO_DETAIL = "SKU já usado por outra disciplina ou produto."


def _exigir_sku_livre(cur: Any, sku: str, disciplina_id: str) -> None:
    """O SKU é único entre as Disciplinas e no catálogo interno de produtos (o kit é espelhado lá)."""
    cur.execute(
        """
        SELECT
            EXISTS (SELECT 1 FROM disciplinas WHERE sku = %s AND id <> %s)
            OR EXISTS (
                SELECT 1 FROM produtos
                WHERE sku = %s AND NOT (tipo = 'kit' AND disciplina_id = %s)
            ) AS em_uso
        """,
        (sku, disciplina_id, sku, disciplina_id),
    )
    row = cur.fetchone()
    if row and row["em_uso"]:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=SKU_EM_USO_DETAIL)


def _exigir_sku_livre_memoria(sku: str, disciplina_id: str) -> None:
    if any(d.get("sku") == sku and did != disciplina_id for did, d in _disciplinas_db.items()):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=SKU_EM_USO_DETAIL)


def _sincronizar_kit(cur: Any, disciplina: Dict[str, Any]) -> None:
    """Mantém o produto "kit" (1 livro + 1 licença) espelhando a Disciplina: fonte única do preço.

    Com preço e disciplina ativa: kit à venda na compra por Curso. Sem preço ou inativa: kit inativo.
    """
    disciplina_id = str(disciplina["id"])
    preco = disciplina.get("preco")
    nome = f"{disciplina['nome']} (livro + licença)"[:255]
    cur.execute(
        """
        INSERT INTO produtos (tipo, sku, nome, disciplina_id, preco, peso_g, ativo)
        VALUES ('kit', %s, %s, %s, %s, %s, %s)
        ON CONFLICT (disciplina_id) WHERE tipo = 'kit'
        DO UPDATE SET sku = EXCLUDED.sku, nome = EXCLUDED.nome, preco = EXCLUDED.preco,
                      peso_g = EXCLUDED.peso_g, ativo = EXCLUDED.ativo, atualizado_em = now()
        """,
        (disciplina.get("sku") or sku_padrao(disciplina_id), nome, disciplina_id, preco or 0, disciplina.get("peso_livro_g"),
         preco is not None and float(preco) > 0 and bool(disciplina.get("ativo", True))),
    )


@router.get(
    "/disciplinas/{disciplina_id}/conteudos",
    response_model=List[DisciplinaConteudoSchema],
    dependencies=[Depends(require_role(["admin", "polo", "escola", "professor", "aluno"]))],
)
async def list_disciplina_conteudos(
    disciplina_id: str,
    current_user: UserResponse = Depends(get_current_user),
):
    exigir_vinculo_disciplina(current_user, disciplina_id)
    if not settings.PG_DSN:
        return [c for c in _conteudos_db.values() if c.get("disciplina_id") == disciplina_id]

    with get_db_cursor() as cur:
        cur.execute(
            "SELECT id, disciplina_id, titulo, tipo_midia, url_arquivo, ordem "
            "FROM disciplina_conteudos WHERE disciplina_id = %s ORDER BY ordem ASC",
            (disciplina_id,),
        )
        return [dict(r) for r in cur.fetchall()]


@router.post(
    "/disciplinas/{disciplina_id}/conteudos",
    response_model=DisciplinaConteudoSchema,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_role(["admin", "professor"]))],
)
async def create_disciplina_conteudo(
    disciplina_id: str,
    dados: DisciplinaConteudoSchema,
    current_user: UserResponse = Depends(get_current_user),
):
    exigir_vinculo_disciplina(current_user, disciplina_id)
    new_id = str(uuid.uuid4())
    c_dict = dados.model_dump()
    c_dict["id"] = new_id
    c_dict["disciplina_id"] = disciplina_id
    if not settings.PG_DSN:
        _conteudos_db[new_id] = c_dict
        return c_dict

    sql = (
        "INSERT INTO disciplina_conteudos "
        "(id, disciplina_id, titulo, tipo_midia, url_arquivo, ordem, criado_em, atualizado_em) "
        "VALUES (%s, %s, %s, %s, %s, %s, now(), now())"
    )
    with get_db_cursor() as cur:
        cur.execute(
            sql,
            (new_id, disciplina_id, dados.titulo, dados.tipo_midia, dados.url_arquivo, dados.ordem),
        )
    return c_dict
