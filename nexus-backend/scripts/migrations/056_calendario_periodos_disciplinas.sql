-- Período (início e fim) de cada disciplina no Calendário Acadêmico: {"<disciplina_id>": {"inicio": "AAAA-MM-DD", "fim": "AAAA-MM-DD"}}.
-- No cronograma, a disciplina com período usa as datas letivas desse período; as demais seguem a distribuição automática.
-- Substitui datas_disciplinas (055), que o código deixou de ler; a coluna antiga fica, sem uso.
ALTER TABLE public.calendarios_academicos
    ADD COLUMN IF NOT EXISTS periodos_disciplinas JSONB NOT NULL DEFAULT '{}'::jsonb;
