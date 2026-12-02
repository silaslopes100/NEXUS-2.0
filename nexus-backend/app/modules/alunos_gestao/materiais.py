"""Materiais de Sala de Aula: repositório dos materiais que os professores publicam para a turma.

São os arquivos/links de ``professor_materiais``: os anexados às atas (Diário de Aulas, com ``aula_id``)
e os avulsos publicados para a turma (sem aula). O aluno vê os das turmas presenciais em que está
matriculado, quando o professor deixou o material visível, a aula (se houver) está visível e o
material não expirou. Alunos EAD têm o AVA ("Cursos & Matrículas EAD") e não usam esta área.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from app.core.database import get_db_cursor

# Material liberado para o aluno (alias: pm = material, pd = vínculo, t = turma, ta = matrícula na turma).
_VISIVEL = """
    COALESCE(ta.status, 'ativo') = 'ativo'
    AND pd.ativo
    AND t.cancelada_em IS NULL
    AND COALESCE(t.modalidade, 'presencial') <> 'ead'
    AND pm.visivel_aluno
    AND (pm.expira_em IS NULL OR pm.expira_em > now())
    AND (pm.aula_id IS NULL OR EXISTS (
        SELECT 1 FROM aulas_ministradas am WHERE am.id = pm.aula_id AND am.visivel_aluno))
"""

_FROM = """
    FROM professor_materiais pm
    JOIN professor_disciplinas pd ON pd.id = pm.professor_disciplina_id
    JOIN turmas t ON t.id = pd.turma_id
    JOIN turma_alunos ta ON ta.turma_id = t.id AND ta.aluno_id = %s
"""


def tem_turma_presencial(aluno_id: str) -> bool:
    with get_db_cursor() as cur:
        cur.execute("""
            SELECT 1 FROM turma_alunos ta JOIN turmas t ON t.id = ta.turma_id
             WHERE ta.aluno_id = %s AND COALESCE(ta.status, 'ativo') = 'ativo'
               AND COALESCE(t.modalidade, 'presencial') <> 'ead' LIMIT 1""", (aluno_id,))
        return cur.fetchone() is not None


def listar(aluno_id: str) -> List[Dict[str, Any]]:
    with get_db_cursor() as cur:
        cur.execute(f"""
            SELECT pm.id::text AS id, pm.descricao, pm.arquivo_url, pm.arquivo_nome, pm.arquivo_mime_type,
                   pm.arquivo_tamanho_bytes, (pm.arquivo_storage_key IS NOT NULL) AS tem_arquivo,
                   COALESCE(pm.data_aula, am.data_aula) AS data_aula, am.numero_aula,
                   (pm.aula_id IS NULL) AS avulso, pm.expira_em, pm.criado_em,
                   d.id::text AS disciplina_id, d.nome AS disciplina_nome,
                   t.id::text AS turma_id, COALESCE(t.codigo, t.nome) AS turma_nome,
                   NULLIF(TRIM(CONCAT_WS(' ', u.nome, u.sobrenome)), '') AS professor_nome
              {_FROM}
              JOIN disciplinas d ON d.id = pd.disciplina_id
              LEFT JOIN aulas_ministradas am ON am.id = pm.aula_id
              LEFT JOIN professores pr ON pr.id = pd.professor_id
              LEFT JOIN usuarios u ON u.id = pr.usuario_id
             WHERE {_VISIVEL}
             ORDER BY d.nome, COALESCE(pm.data_aula, am.data_aula, pm.criado_em::date) DESC, pm.criado_em DESC
             LIMIT 1000""", (aluno_id,))
        return [dict(r) for r in cur.fetchall()]


def arquivo(aluno_id: str, material_id: str) -> Optional[Dict[str, Any]]:
    """Metadados do arquivo, só se o material estiver liberado para este aluno."""
    with get_db_cursor() as cur:
        cur.execute(f"""
            SELECT pm.arquivo_storage_key, pm.arquivo_nome, pm.arquivo_mime_type
              {_FROM}
             WHERE pm.id = %s AND {_VISIVEL}
             LIMIT 1""", (aluno_id, material_id))
        row = cur.fetchone()
    return dict(row) if row else None
