-- Módulos do curso: a disciplina já guarda o módulo em disciplinas.semestre (1..cursos.semestres).
-- Cada módulo pode ter seu próprio Calendário Acadêmico (curso_modulos); sem linha aqui, vale o calendário do curso.
-- A turma passa a ter o módulo em andamento (modulo_atual): o cronograma lista só as disciplinas dele e as datas
-- da turma seguem a vigência do calendário desse módulo.
CREATE TABLE IF NOT EXISTS public.curso_modulos (
    curso_id      UUID NOT NULL REFERENCES public.cursos(id) ON DELETE CASCADE,
    modulo        INT  NOT NULL CHECK (modulo >= 1),
    calendario_id UUID NOT NULL REFERENCES public.calendarios_academicos(id) ON DELETE RESTRICT,
    PRIMARY KEY (curso_id, modulo)
);
CREATE INDEX IF NOT EXISTS idx_curso_modulos_calendario ON public.curso_modulos (calendario_id);

ALTER TABLE public.turmas ADD COLUMN IF NOT EXISTS modulo_atual INT NOT NULL DEFAULT 1;
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_turmas_modulo_atual') THEN
        ALTER TABLE public.turmas ADD CONSTRAINT ck_turmas_modulo_atual CHECK (modulo_atual >= 1);
    END IF;
END $$;

-- Calendário vigente de um módulo: o próprio do módulo ou, sem ele, o do curso.
CREATE OR REPLACE FUNCTION public.calendario_do_modulo(p_curso UUID, p_modulo INT) RETURNS UUID
LANGUAGE sql STABLE AS $$
    SELECT COALESCE(
        (SELECT cm.calendario_id FROM public.curso_modulos cm WHERE cm.curso_id = p_curso AND cm.modulo = p_modulo),
        (SELECT c.calendario_id FROM public.cursos c WHERE c.id = p_curso)
    )
$$;
