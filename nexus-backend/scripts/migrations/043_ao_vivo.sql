-- Aulas ao vivo: o professor transmite do estúdio no navegador (relay -> YouTube) e os alunos da turma
-- assistem pelo embed do link público da live. Também guarda os PDFs de slides do professor por turma.
-- Apenas cria tabelas e índices. Idempotente.

CREATE TABLE IF NOT EXISTS aulas_ao_vivo (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    professor_disciplina_id uuid NOT NULL REFERENCES professor_disciplinas(id) ON DELETE CASCADE,
    turma_id uuid NOT NULL REFERENCES turmas(id) ON DELETE CASCADE,
    disciplina_id uuid NOT NULL REFERENCES disciplinas(id) ON DELETE CASCADE,
    professor_id uuid NOT NULL REFERENCES professores(id) ON DELETE CASCADE,
    criado_por uuid REFERENCES usuarios(id) ON DELETE SET NULL,
    titulo varchar(200) NOT NULL,
    status varchar(12) NOT NULL DEFAULT 'preparando'
        CONSTRAINT aulas_ao_vivo_status_check CHECK (status IN ('preparando', 'ao_vivo', 'encerrada')),
    youtube_url text,
    iniciada_em timestamptz,
    encerrada_em timestamptz,
    criado_em timestamptz NOT NULL DEFAULT now(),
    atualizado_em timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_aulas_ao_vivo_turma_status ON aulas_ao_vivo (turma_id, status);
CREATE INDEX IF NOT EXISTS idx_aulas_ao_vivo_professor ON aulas_ao_vivo (professor_id, criado_em DESC);
-- No máximo uma transmissão no ar por turma.
CREATE UNIQUE INDEX IF NOT EXISTS uq_aulas_ao_vivo_turma_no_ar ON aulas_ao_vivo (turma_id) WHERE status = 'ao_vivo';

CREATE TABLE IF NOT EXISTS ao_vivo_slides (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    turma_id uuid NOT NULL REFERENCES turmas(id) ON DELETE CASCADE,
    enviado_por uuid REFERENCES usuarios(id) ON DELETE SET NULL,
    nome varchar(255) NOT NULL,
    arquivo_url text NOT NULL,
    arquivo_pathname varchar(200) NOT NULL,
    tamanho integer NOT NULL,
    paginas integer,
    criado_em timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_ao_vivo_slides_turma ON ao_vivo_slides (turma_id, criado_em DESC);
