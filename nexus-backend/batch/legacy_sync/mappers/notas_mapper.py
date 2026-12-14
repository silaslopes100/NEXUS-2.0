"""Notas (AVA) e Historico Unificado.

- `quiz` registra o resultado de avaliacoes do AVA -> `notas` (origem='ava').
- Varios cursos do legado viram uma disciplina (DISCIPLINA_POR_CURSO_LEGADO);
  so a maior nota de cada aluno em cada disciplina e carregada.
- Apos o mapper, `compute_historico` materializa a REGRA DA MAIOR NOTA:
  historico_unificado.nota_final = MAX(notas.valor) por (aluno, disciplina);
  status = 'aprovado' quando >= 6.0. Roda de novo a cada execucao (idempotente).
"""
from __future__ import annotations

from typing import ClassVar

from .base import BaseMapper
from .matriculas_mapper import _first_int

QUIZ_COLUMNS = [
    "id", "user_id", "course_id", "lesson_id", "result", "total", "percent",
    "section_id", "data",
]

# De-para definido pela equipe: disciplina do NEXUS -> `course.id` do legado.
# Cursos fora da lista nao sao carregados.
CURSOS_LEGADO_POR_DISCIPLINA: dict[str, tuple[int, ...]] = {
    "0aeb6073-c5c0-4814-9891-12c7d09ed31f": (41, 66),  # Atos dos Apostolos
    "128348f6-6c9a-41d6-a991-c36da77f41a4": (25, 91),  # Religioes Comparadas
    "3841f9e3-ac67-4718-989b-2459841148c9": (24, 74),  # Pneumatologia
    "3b5b58ed-99d3-4448-926a-279b9e1a23c9": (11, 85),  # Geografia Biblica
    "462843bd-f461-4b9b-b3fa-9cc3cf478c1b": (29, 80),  # Escatologia
    "661336dc-0045-4814-af05-bcbe593124ae": (23, 60),  # Pentateuco
    "7c9f82d0-da7e-4e48-b70f-f0357df76403": (15, 84),  # Homiletica
    "8b303ce8-4133-4cca-86dd-505d5938833c": (34, 70),  # Apocalipse
    "91a2e0fb-1a17-4440-8d0f-a820c757cc01": (43, 65),  # Panorama do NT
    "91f79aa6-be13-4621-9e35-a255ac3d781c": (113,),  # Teologia do Ministerio
    "93f5f67e-8ab1-408a-832f-7edd324a92c7": (21, 61),  # Livro Historico
    "95ba246d-68fa-4802-a447-02d268e08fda": (7, 72),  # Doutrina de Deus
    "9ac09606-3584-4de0-b8d6-bc8c768844cd": (26, 78),  # Soteriologia
    "baf59b67-25a0-4385-baf5-dd3ada67e167": (10, 30, 87, 88, 106),  # Etica Crista
    "c16063bd-4aa0-425b-94d1-6807a080e837": (19, 20, 67, 68),  # Epistolas Paulinas
    "cf916a87-bc6e-4a17-b710-51bbfaf1e3ee": (112, 116),  # Introducao a Teologia
    # 8 e 79 sao Eclesiologia no legado; a equipe confirmou Historia da Igreja
    "d163bb73-a79c-40f9-91c4-4803df6b08ec": (8, 14, 35, 79, 93, 101),  # Historia da Igreja
    "d226bea4-17d9-469b-b90d-dd209ab62840": (13, 83),  # Hermeneutica
    "ebd4eff8-bb4e-4504-bf26-a258be9249fa": (17, 69, 96),  # Epistolas Gerais
    "f4c0e31c-b60e-4afb-bc2d-68b8fef5e146": (4, 12, 76, 77),  # Antropologia & Hamartiologia
    "f63948d3-49f1-4791-b9ab-f59497527ae7": (9, 38, 50, 55, 81, 82),  # Missiologia & Evangelismo
    "f87f9887-d73b-4c5b-84b2-8e8aad4c4c21": (22, 62),  # Livros Poeticos
    "f9eb0edf-6ea5-4073-9bc6-27840cf7811f": (6, 73),  # Cristologia
}
DISCIPLINA_POR_CURSO_LEGADO: dict[int, str] = {
    curso: disciplina
    for disciplina, cursos in CURSOS_LEGADO_POR_DISCIPLINA.items()
    for curso in cursos
}


class NotaMapper(BaseMapper):
    source_table: ClassVar[str] = "quiz"
    source_columns: ClassVar[list[str]] = QUIZ_COLUMNS
    target_table: ClassVar[str] = "notas"
    order_by: ClassVar[str | None] = "id"
    # uma nova carga nunca baixa a nota ja gravada
    update_expressions: ClassVar[dict[str, str]] = {
        "valor": "GREATEST({table}.valor, EXCLUDED.valor)"
    }

    def iter_source(self, source, last_run=None):
        """Uma linha por (aluno, disciplina), com a maior nota.

        Mantem o menor quiz.id do grupo: a chave legada nao muda quando surge
        uma nota maior, e o re-upsert atualiza a mesma linha.
        """
        maiores: dict[tuple, dict] = {}
        for row in super().iter_source(source, last_run):
            disciplina_id = DISCIPLINA_POR_CURSO_LEGADO.get(_first_int(row.get("course_id")))
            valor = self.as_float(row.get("result"))
            if not disciplina_id or valor is None:
                continue
            chave = (row.get("user_id"), disciplina_id)
            atual = maiores.get(chave)
            if atual is None:
                maiores[chave] = row
            elif valor > self.as_float(atual["result"]):
                maiores[chave] = {**row, "id": atual["id"]}
        yield from maiores.values()

    def map(self, row: dict) -> dict | None:
        disciplina_id = DISCIPLINA_POR_CURSO_LEGADO.get(_first_int(row.get("course_id")))
        if not disciplina_id:
            return None
        aluno_id = (
            self.registry.resolve("alunos", "users", _first_int(row.get("user_id")))
            if self.registry
            else None
        )
        if not aluno_id:
            self.warn(f"quiz sem aluno migrado: quiz={row.get('id')} user={row.get('user_id')}")
            return None
        valor = self.as_float(row.get("result"))
        if valor is None:
            return None
        return {
            "aluno_id": aluno_id,
            "disciplina_id": disciplina_id,
            "turma_id": None,
            "origem": "ava",
            "valor": min(max(valor, 0.0), 10.0),
            "lancado_por": None,
            "lancado_em": self.parse_ts(self.as_int(row.get("data"))),  # unix em texto
        }


def compute_historico(target) -> None:
    """Materializa a regra da maior nota em historico_unificado (idempotente)."""
    target.execute(
        """
        INSERT INTO historico_unificado (aluno_id, disciplina_id, nota_final, status,
                                         eh_extra_grade, atualizado_em)
        SELECT n.aluno_id, n.disciplina_id, MAX(n.valor),
               CASE WHEN MAX(n.valor) >= 6 THEN 'aprovado' ELSE 'reprovado' END,
               false, now()
        FROM notas n
        WHERE n.disciplina_id IS NOT NULL
        GROUP BY n.aluno_id, n.disciplina_id
        ON CONFLICT (aluno_id, disciplina_id) DO UPDATE
        SET nota_final = EXCLUDED.nota_final,
            status = EXCLUDED.status,
            atualizado_em = now()
        """
    )
    target.commit()