-- Materiais de Sala de Aula: o professor escolhe se cada material (da ata ou avulso) aparece para os alunos.
-- Padrão true: tudo o que já foi enviado continua disponível para a turma.
-- Apenas acrescenta coluna e índice. Idempotente.

ALTER TABLE professor_materiais ADD COLUMN IF NOT EXISTS visivel_aluno BOOLEAN NOT NULL DEFAULT true;

-- Listagem do aluno parte do vínculo professor×disciplina×turma.
CREATE INDEX IF NOT EXISTS idx_professor_materiais_vinculo ON professor_materiais (professor_disciplina_id);
