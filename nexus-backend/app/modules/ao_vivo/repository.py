"""Repositório do módulo `ao_vivo` (PostgreSQL + implementação em memória para testes)."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Protocol

from fastapi import HTTPException, status
from psycopg2.errors import UniqueViolation

from app.core.database import get_db_cursor

Linha = Dict[str, Any]

_JA_NO_AR = "Já existe uma aula ao vivo no ar nesta turma. Encerre-a antes de iniciar outra."

_SELECT_VINCULO = """
    SELECT pd.id::text AS vinculo_id, pd.professor_id::text AS professor_id,
           pr.usuario_id::text AS professor_usuario_id,
           t.id::text AS turma_id, t.nome AS turma_nome,
           d.id::text AS disciplina_id, d.nome AS disciplina_nome, c.nome AS curso_nome,
           TRIM(CONCAT_WS(' ', u.nome, u.sobrenome)) AS professor_nome
      FROM professor_disciplinas pd
      JOIN professores pr ON pr.id = pd.professor_id
      LEFT JOIN usuarios u ON u.id = pr.usuario_id
      JOIN turmas t ON t.id = pd.turma_id
      JOIN disciplinas d ON d.id = pd.disciplina_id
      LEFT JOIN cursos c ON c.id = d.curso_id
"""

_VINCULO_ATIVO = "pd.ativo AND t.cancelada_em IS NULL"

_SELECT_AULA = """
    SELECT a.id::text AS id, a.publico, a.professor_disciplina_id::text AS vinculo_id,
           a.turma_id::text AS turma_id, COALESCE(t.nome, 'Todos os alunos') AS turma_nome,
           a.disciplina_id::text AS disciplina_id, d.nome AS disciplina_nome,
           a.professor_id::text AS professor_id, pr.usuario_id::text AS professor_usuario_id,
           TRIM(CONCAT_WS(' ', u.nome, u.sobrenome)) AS professor_nome,
           a.titulo, a.status, a.youtube_url, a.iniciada_em, a.encerrada_em, a.criado_em,
<<<<<<< HEAD
           a.ava_aula_id::text AS ava_aula_id
=======
           a.descricao, a.agendada_para, a.visibilidade, a.capa_url, a.capa_pathname,
           a.youtube_broadcast_id, a.youtube_stream_id, a.youtube_aviso
>>>>>>> 2da4f1d1b7626be37f38cf151b145d94dae79947
      FROM aulas_ao_vivo a
      LEFT JOIN turmas t ON t.id = a.turma_id
      JOIN disciplinas d ON d.id = a.disciplina_id
      LEFT JOIN professores pr ON pr.id = a.professor_id
      LEFT JOIN usuarios u ON u.id = pr.usuario_id
"""

<<<<<<< HEAD
# Aula aberta ("Todos os alunos") no ar: qualquer usuário logado assiste.
_ABERTA_NO_AR = "(a.publico = 'todos' AND a.status = 'ao_vivo')"
=======
_SELECT_CANAL = """
    SELECT canal_id, canal_titulo, canal_imagem, refresh_token_cifrado, conectado_por::text AS conectado_por,
           conectado_em, erro
      FROM ao_vivo_youtube_canal WHERE id = 1
"""

_CAMPOS_NOVA_AULA = ("descricao", "agendada_para", "visibilidade", "capa_url", "capa_pathname")

_SELECT_SLIDE = """
    SELECT id::text AS id, turma_id::text AS turma_id, enviado_por::text AS enviado_por, nome,
           arquivo_url, arquivo_pathname, tamanho, paginas, criado_em
      FROM ao_vivo_slides
"""


class AoVivoRepositoryInterface(Protocol):
    def vinculos(self, usuario_id: Optional[str], busca: Optional[str], limite: int) -> List[Linha]:
        """Vínculos ativos do professor (usuario_id) ou de todos (None, para o admin)."""
        ...

    def obter_vinculo(self, vinculo_id: str) -> Optional[Linha]: ...

    def leciona_na_turma(self, usuario_id: str, turma_id: str) -> bool: ...

    def disciplina_ativa(self, disciplina_id: str) -> Optional[Linha]: ...

    def criar_aula(self, dados: Linha) -> str: ...

    def obter_aula(self, aula_id: str) -> Optional[Linha]: ...

    def listar_aulas(self, usuario_id: Optional[str], limite: int) -> List[Linha]:
        """Aulas do professor (usuario_id) + abertas no ar; None (admin): todas."""
        ...

    def atualizar_aula(self, aula_id: str, campos: Linha) -> None:
        """Atualiza campos; 409 se a mudança puser no ar uma segunda aula da turma."""
        ...

<<<<<<< HEAD
    def aulas_no_ar(self, usuario_id: str, aluno: bool) -> List[Linha]:
        """Aulas abertas no ar + (aluno) as das turmas em que está matriculado."""
        ...

    def listar_slides(self, turma_id: Optional[str], enviado_por: str) -> List[Linha]:
        """Slides da turma; sem turma (aula aberta), os enviados por `enviado_por`."""
        ...
=======
    def excluir_aula(self, aula_id: str) -> None: ...

    def aulas_no_ar_do_aluno(self, usuario_id: str) -> List[Linha]: ...

    def aulas_agendadas_do_aluno(self, usuario_id: str, desde: datetime) -> List[Linha]:
        """Aulas ainda não iniciadas, com horário marcado a partir de ``desde``, das turmas do aluno."""
        ...

    def obter_canal(self) -> Optional[Linha]: ...

    def salvar_canal(self, dados: Linha) -> None: ...

    def marcar_erro_canal(self, erro: Optional[str]) -> None: ...

    def remover_canal(self) -> None: ...

    def listar_slides(self, turma_id: str) -> List[Linha]: ...
>>>>>>> 2da4f1d1b7626be37f38cf151b145d94dae79947

    def criar_slide(self, dados: Linha) -> str: ...

    def obter_slide(self, slide_id: str) -> Optional[Linha]: ...

    def excluir_slide(self, slide_id: str) -> None: ...


class PostgresAoVivoRepository:
    def vinculos(self, usuario_id: Optional[str], busca: Optional[str], limite: int) -> List[Linha]:
        filtros, params = [_VINCULO_ATIVO], []
        if usuario_id is not None:
            filtros.append("pr.usuario_id = %s")
            params.append(usuario_id)
        if busca and busca.strip():
            termo = f"%{busca.strip()}%"
            filtros.append("(t.nome ILIKE %s OR d.nome ILIKE %s OR c.nome ILIKE %s OR u.nome ILIKE %s)")
            params += [termo, termo, termo, termo]
        with get_db_cursor() as cur:
            cur.execute(f"{_SELECT_VINCULO} WHERE {' AND '.join(filtros)} "  # noqa: S608 — filtros fixos
                        "ORDER BY t.nome, d.nome LIMIT %s", (*params, limite))
            return [dict(r) for r in cur.fetchall()]

    def obter_vinculo(self, vinculo_id: str) -> Optional[Linha]:
        with get_db_cursor() as cur:
            cur.execute(f"{_SELECT_VINCULO} WHERE pd.id = %s AND {_VINCULO_ATIVO}", (vinculo_id,))
            r = cur.fetchone()
            return dict(r) if r else None

    def leciona_na_turma(self, usuario_id: str, turma_id: str) -> bool:
        with get_db_cursor() as cur:
            cur.execute("""SELECT 1 FROM professor_disciplinas pd JOIN professores pr ON pr.id = pd.professor_id
                            WHERE pd.turma_id = %s AND pd.ativo AND pr.usuario_id = %s LIMIT 1""",
                        (turma_id, usuario_id))
            return cur.fetchone() is not None

    def disciplina_ativa(self, disciplina_id: str) -> Optional[Linha]:
        with get_db_cursor() as cur:
            cur.execute("SELECT id::text AS id, nome FROM disciplinas WHERE id = %s AND ativo", (disciplina_id,))
            r = cur.fetchone()
            return dict(r) if r else None

    def criar_aula(self, dados: Linha) -> str:
        with get_db_cursor() as cur:
            cur.execute("""INSERT INTO aulas_ao_vivo (professor_disciplina_id, turma_id, disciplina_id, professor_id,
<<<<<<< HEAD
                                                      criado_por, titulo, publico)
                           VALUES (%(vinculo_id)s, %(turma_id)s, %(disciplina_id)s, %(professor_id)s,
                                   %(criado_por)s, %(titulo)s, %(publico)s)
                           RETURNING id::text AS id""", dados)
=======
                                                      criado_por, titulo, descricao, agendada_para, visibilidade,
                                                      capa_url, capa_pathname, youtube_url, youtube_broadcast_id,
                                                      youtube_stream_id, youtube_aviso)
                           VALUES (%(vinculo_id)s, %(turma_id)s, %(disciplina_id)s, %(professor_id)s,
                                   %(criado_por)s, %(titulo)s, %(descricao)s, %(agendada_para)s,
                                   COALESCE(%(visibilidade)s, 'unlisted'), %(capa_url)s, %(capa_pathname)s,
                                   %(youtube_url)s, %(youtube_broadcast_id)s, %(youtube_stream_id)s, %(youtube_aviso)s)
                           RETURNING id::text AS id""", {c: None for c in _CAMPOS_NOVA_AULA} | dados)
>>>>>>> 2da4f1d1b7626be37f38cf151b145d94dae79947
            return cur.fetchone()["id"]

    def obter_aula(self, aula_id: str) -> Optional[Linha]:
        with get_db_cursor() as cur:
            cur.execute(f"{_SELECT_AULA} WHERE a.id = %s", (aula_id,))
            r = cur.fetchone()
            return dict(r) if r else None

    def listar_aulas(self, usuario_id: Optional[str], limite: int) -> List[Linha]:
        filtro, params = ((f"(pr.usuario_id = %s OR {_ABERTA_NO_AR})", [usuario_id]) if usuario_id is not None
                          else ("true", []))
        with get_db_cursor() as cur:
            cur.execute(f"{_SELECT_AULA} WHERE {filtro} "  # noqa: S608 — filtro fixo
                        "ORDER BY (a.status = 'encerrada'), a.criado_em DESC LIMIT %s", (*params, limite))
            return [dict(r) for r in cur.fetchall()]

    def atualizar_aula(self, aula_id: str, campos: Linha) -> None:
        if not campos:
            return
        colunas = ", ".join(f"{c} = %({c})s" for c in campos)
        try:
            with get_db_cursor() as cur:
                cur.execute(f"UPDATE aulas_ao_vivo SET {colunas}, atualizado_em = now() "  # noqa: S608 — colunas do service
                            "WHERE id = %(_id)s", {**campos, "_id": aula_id})
        except UniqueViolation as exc:
            raise HTTPException(status.HTTP_409_CONFLICT, detail=_JA_NO_AR) from exc

<<<<<<< HEAD
    def aulas_no_ar(self, usuario_id: str, aluno: bool) -> List[Linha]:
        da_turma = """(a.status = 'ao_vivo' AND t.cancelada_em IS NULL
                     AND EXISTS (SELECT 1 FROM turma_alunos ta JOIN alunos al ON al.id = ta.aluno_id
                                  WHERE ta.turma_id = a.turma_id AND COALESCE(ta.status, 'ativo') = 'ativo'
                                    AND al.usuario_id = %s))"""
        filtro, params = (f"({_ABERTA_NO_AR} OR {da_turma})", (usuario_id,)) if aluno else (_ABERTA_NO_AR, ())
=======
    def excluir_aula(self, aula_id: str) -> None:
        with get_db_cursor() as cur:
            cur.execute("DELETE FROM aulas_ao_vivo WHERE id = %s", (aula_id,))

    def aulas_no_ar_do_aluno(self, usuario_id: str) -> List[Linha]:
>>>>>>> 2da4f1d1b7626be37f38cf151b145d94dae79947
        with get_db_cursor() as cur:
            cur.execute(f"{_SELECT_AULA} WHERE {filtro} ORDER BY a.iniciada_em DESC", params)  # noqa: S608
            return [dict(r) for r in cur.fetchall()]

<<<<<<< HEAD
    def listar_slides(self, turma_id: Optional[str], enviado_por: str) -> List[Linha]:
=======
    def aulas_agendadas_do_aluno(self, usuario_id: str, desde: datetime) -> List[Linha]:
        with get_db_cursor() as cur:
            cur.execute(f"""{_SELECT_AULA}
                            WHERE a.status = 'preparando' AND a.agendada_para >= %s AND t.cancelada_em IS NULL
                              AND EXISTS (SELECT 1 FROM turma_alunos ta JOIN alunos al ON al.id = ta.aluno_id
                                           WHERE ta.turma_id = a.turma_id AND COALESCE(ta.status, 'ativo') = 'ativo'
                                             AND al.usuario_id = %s)
                            ORDER BY a.agendada_para LIMIT 50""", (desde, usuario_id))
            return [dict(r) for r in cur.fetchall()]

    def obter_canal(self) -> Optional[Linha]:
        with get_db_cursor() as cur:
            cur.execute(_SELECT_CANAL)
            r = cur.fetchone()
            return dict(r) if r else None

    def salvar_canal(self, dados: Linha) -> None:
        with get_db_cursor() as cur:
            cur.execute("""INSERT INTO ao_vivo_youtube_canal (id, canal_id, canal_titulo, canal_imagem,
                                                              refresh_token_cifrado, conectado_por)
                           VALUES (1, %(canal_id)s, %(canal_titulo)s, %(canal_imagem)s, %(refresh_token_cifrado)s,
                                   %(conectado_por)s)
                           ON CONFLICT (id) DO UPDATE SET
                               canal_id = EXCLUDED.canal_id, canal_titulo = EXCLUDED.canal_titulo,
                               canal_imagem = EXCLUDED.canal_imagem,
                               refresh_token_cifrado = EXCLUDED.refresh_token_cifrado,
                               conectado_por = EXCLUDED.conectado_por, conectado_em = now(), erro = NULL,
                               atualizado_em = now()""", dados)

    def marcar_erro_canal(self, erro: Optional[str]) -> None:
        with get_db_cursor() as cur:
            cur.execute("UPDATE ao_vivo_youtube_canal SET erro = %s, atualizado_em = now() WHERE id = 1", (erro,))

    def remover_canal(self) -> None:
        with get_db_cursor() as cur:
            cur.execute("DELETE FROM ao_vivo_youtube_canal WHERE id = 1")

    def listar_slides(self, turma_id: str) -> List[Linha]:
>>>>>>> 2da4f1d1b7626be37f38cf151b145d94dae79947
        with get_db_cursor() as cur:
            if turma_id:
                cur.execute(f"{_SELECT_SLIDE} WHERE turma_id = %s ORDER BY criado_em DESC", (turma_id,))
            else:
                cur.execute(f"{_SELECT_SLIDE} WHERE turma_id IS NULL AND enviado_por = %s ORDER BY criado_em DESC",
                            (enviado_por,))
            return [dict(r) for r in cur.fetchall()]

    def criar_slide(self, dados: Linha) -> str:
        with get_db_cursor() as cur:
            cur.execute("""INSERT INTO ao_vivo_slides (turma_id, enviado_por, nome, arquivo_url, arquivo_pathname,
                                                       tamanho, paginas)
                           VALUES (%(turma_id)s, %(enviado_por)s, %(nome)s, %(arquivo_url)s, %(arquivo_pathname)s,
                                   %(tamanho)s, %(paginas)s)
                           RETURNING id::text AS id""", dados)
            return cur.fetchone()["id"]

    def obter_slide(self, slide_id: str) -> Optional[Linha]:
        with get_db_cursor() as cur:
            cur.execute(f"{_SELECT_SLIDE} WHERE id = %s", (slide_id,))
            r = cur.fetchone()
            return dict(r) if r else None

    def excluir_slide(self, slide_id: str) -> None:
        with get_db_cursor() as cur:
            cur.execute("DELETE FROM ao_vivo_slides WHERE id = %s", (slide_id,))


class InMemoryAoVivoRepository:
    """Implementação em memória para testes.

    ``vinculos_``: vinculo_id -> linha no formato de ``_SELECT_VINCULO`` (+ ``ativo``).
    ``alunos_turma``: turma_id -> usuario_ids dos alunos ativos.
    """

    def __init__(self) -> None:
        self.vinculos_: Dict[str, Linha] = {}
        self.alunos_turma: Dict[str, List[str]] = {}
        self.aulas: Dict[str, Linha] = {}
        self.slides: Dict[str, Linha] = {}
<<<<<<< HEAD
        self.disciplinas: Dict[str, Linha] = {}
=======
        self.canal: Optional[Linha] = None
>>>>>>> 2da4f1d1b7626be37f38cf151b145d94dae79947

    def vinculos(self, usuario_id: Optional[str], busca: Optional[str], limite: int) -> List[Linha]:
        termo = (busca or "").strip().lower()
        achados = [dict(v) for v in self.vinculos_.values()
                   if v.get("ativo", True) and (usuario_id is None or v["professor_usuario_id"] == usuario_id)
                   and (not termo or termo in f"{v['turma_nome']} {v['disciplina_nome']}".lower())]
        return sorted(achados, key=lambda v: (v["turma_nome"], v["disciplina_nome"]))[:limite]

    def obter_vinculo(self, vinculo_id: str) -> Optional[Linha]:
        v = self.vinculos_.get(str(vinculo_id))
        return dict(v) if v and v.get("ativo", True) else None

    def leciona_na_turma(self, usuario_id: str, turma_id: str) -> bool:
        return any(v["turma_id"] == turma_id and v["professor_usuario_id"] == usuario_id and v.get("ativo", True)
                   for v in self.vinculos_.values())

    def disciplina_ativa(self, disciplina_id: str) -> Optional[Linha]:
        d = self.disciplinas.get(str(disciplina_id))
        return dict(d) if d else None

    def _completar(self, aula: Linha) -> Linha:
        if not aula.get("vinculo_id"):
            d = self.disciplinas.get(aula["disciplina_id"], {})
            return {**aula, "turma_nome": "Todos os alunos", "disciplina_nome": d.get("nome"),
                    "professor_usuario_id": None, "professor_nome": None}
        v = self.vinculos_[aula["vinculo_id"]]
        return {**aula, "turma_nome": v["turma_nome"], "disciplina_nome": v["disciplina_nome"],
                "professor_usuario_id": v["professor_usuario_id"], "professor_nome": v.get("professor_nome")}

    def criar_aula(self, dados: Linha) -> str:
        aula_id = str(uuid.uuid4())
        self.aulas[aula_id] = {
            "id": aula_id, "publico": dados.get("publico", "turma"), "ava_aula_id": None,
            "vinculo_id": dados["vinculo_id"], "turma_id": dados["turma_id"],
            "disciplina_id": dados["disciplina_id"], "professor_id": dados["professor_id"],
            "titulo": dados["titulo"], "status": "preparando",
            "iniciada_em": None, "encerrada_em": None, "criado_em": datetime.now(timezone.utc),
            **{c: dados.get(c) for c in _CAMPOS_NOVA_AULA},
        }
        self.aulas[aula_id]["visibilidade"] = dados.get("visibilidade") or "unlisted"
        return aula_id

    def obter_aula(self, aula_id: str) -> Optional[Linha]:
        aula = self.aulas.get(str(aula_id))
        return self._completar(aula) if aula else None

    def listar_aulas(self, usuario_id: Optional[str], limite: int) -> List[Linha]:
        todas = [self._completar(a) for a in self.aulas.values()]
        if usuario_id is not None:
            todas = [a for a in todas if a["professor_usuario_id"] == usuario_id
                     or (a["publico"] == "todos" and a["status"] == "ao_vivo")]
        return sorted(todas, key=lambda a: (a["status"] == "encerrada", -a["criado_em"].timestamp()))[:limite]

    def atualizar_aula(self, aula_id: str, campos: Linha) -> None:
        aula = self.aulas[str(aula_id)]
        if campos.get("status") == "ao_vivo" and any(
                a["turma_id"] == aula["turma_id"] and a["publico"] == aula["publico"]
                and a["status"] == "ao_vivo" and a["id"] != aula["id"]
                for a in self.aulas.values()):
            raise HTTPException(status.HTTP_409_CONFLICT, detail=_JA_NO_AR)
        aula.update(campos)

<<<<<<< HEAD
    def aulas_no_ar(self, usuario_id: str, aluno: bool) -> List[Linha]:
=======
    def excluir_aula(self, aula_id: str) -> None:
        self.aulas.pop(str(aula_id), None)

    def aulas_no_ar_do_aluno(self, usuario_id: str) -> List[Linha]:
>>>>>>> 2da4f1d1b7626be37f38cf151b145d94dae79947
        return [self._completar(a) for a in self.aulas.values()
                if a["status"] == "ao_vivo" and (
                    a["publico"] == "todos"
                    or (aluno and usuario_id in self.alunos_turma.get(a["turma_id"] or "", [])))]

<<<<<<< HEAD
    def listar_slides(self, turma_id: Optional[str], enviado_por: str) -> List[Linha]:
        return sorted((dict(s) for s in self.slides.values()
                       if (s["turma_id"] == turma_id if turma_id
                           else s["turma_id"] is None and s.get("enviado_por") == enviado_por)),
=======
    def aulas_agendadas_do_aluno(self, usuario_id: str, desde: datetime) -> List[Linha]:
        achadas = [self._completar(a) for a in self.aulas.values()
                   if a["status"] == "preparando" and a.get("agendada_para") and a["agendada_para"] >= desde
                   and usuario_id in self.alunos_turma.get(a["turma_id"], [])]
        return sorted(achadas, key=lambda a: a["agendada_para"])

    def obter_canal(self) -> Optional[Linha]:
        return dict(self.canal) if self.canal else None

    def salvar_canal(self, dados: Linha) -> None:
        self.canal = {**dados, "conectado_em": datetime.now(timezone.utc), "erro": None}

    def marcar_erro_canal(self, erro: Optional[str]) -> None:
        if self.canal:
            self.canal["erro"] = erro

    def remover_canal(self) -> None:
        self.canal = None

    def listar_slides(self, turma_id: str) -> List[Linha]:
        return sorted((dict(s) for s in self.slides.values() if s["turma_id"] == turma_id),
>>>>>>> 2da4f1d1b7626be37f38cf151b145d94dae79947
                      key=lambda s: s["criado_em"], reverse=True)

    def criar_slide(self, dados: Linha) -> str:
        slide_id = str(uuid.uuid4())
        self.slides[slide_id] = {**dados, "id": slide_id, "criado_em": datetime.now(timezone.utc)}
        return slide_id

    def obter_slide(self, slide_id: str) -> Optional[Linha]:
        s = self.slides.get(str(slide_id))
        return dict(s) if s else None

    def excluir_slide(self, slide_id: str) -> None:
        self.slides.pop(str(slide_id), None)


_repo_instance: Optional[AoVivoRepositoryInterface] = None


def get_ao_vivo_repository() -> AoVivoRepositoryInterface:
    global _repo_instance
    if _repo_instance is None:
        _repo_instance = PostgresAoVivoRepository()
    return _repo_instance


def set_ao_vivo_repository(repo: Optional[AoVivoRepositoryInterface]) -> None:
    global _repo_instance
    _repo_instance = repo
