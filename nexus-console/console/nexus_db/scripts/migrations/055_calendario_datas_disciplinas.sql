-- Datas escolhidas à mão, por disciplina, no Calendário Acadêmico: {"<disciplina_id>": ["AAAA-MM-DD", ...]}.
-- Disciplina com datas aqui usa só elas no cronograma; as demais seguem a distribuição automática.
ALTER TABLE public.calendarios_academicos
    ADD COLUMN IF NOT EXISTS datas_disciplinas JSONB NOT NULL DEFAULT '{}'::jsonb;
