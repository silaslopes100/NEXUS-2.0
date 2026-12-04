-- Tipo do professor: 'polo' (presencial, padrão) ou 'ead' (pode editar o conteúdo do AVA).
-- Nomes qualificados com public.: roda mesmo em sessão sem search_path. Idempotente.

ALTER TABLE public.professores ADD COLUMN IF NOT EXISTS tipo character varying(8) NOT NULL DEFAULT 'polo';

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_catalog.pg_constraint WHERE conname = 'ck_professores_tipo') THEN
        ALTER TABLE public.professores ADD CONSTRAINT ck_professores_tipo CHECK (tipo IN ('polo', 'ead'));
    END IF;
END $$;
