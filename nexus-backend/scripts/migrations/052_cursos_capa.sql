-- Capa do curso (URL do arquivo no armazenamento público), mostrada na página inicial e na página do curso.
ALTER TABLE public.cursos
    ADD COLUMN IF NOT EXISTS capa_url text;
