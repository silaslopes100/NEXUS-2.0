-- Aulas ao vivo: agendamento no YouTube (canal da escola) com capa e descrição.
-- Nomes qualificados com public.: roda mesmo em sessão sem search_path. Idempotente.

-- Canal do YouTube conectado pelo admin (uma linha só). O refresh token fica cifrado (Fernet, YOUTUBE_TOKEN_KEY).
CREATE TABLE IF NOT EXISTS public.ao_vivo_youtube_canal (
    id smallint DEFAULT 1 NOT NULL PRIMARY KEY CHECK (id = 1),
    canal_id character varying(64) NOT NULL,
    canal_titulo character varying(200),
    canal_imagem text,
    refresh_token_cifrado text NOT NULL,
    conectado_por uuid REFERENCES public.usuarios(id) ON DELETE SET NULL,
    conectado_em timestamp with time zone DEFAULT now() NOT NULL,
    -- Preenchido quando o Google recusa o token (acesso revogado): pede reconexão.
    erro text,
    atualizado_em timestamp with time zone DEFAULT now() NOT NULL
);

ALTER TABLE public.aulas_ao_vivo ADD COLUMN IF NOT EXISTS descricao text;
ALTER TABLE public.aulas_ao_vivo ADD COLUMN IF NOT EXISTS agendada_para timestamp with time zone;
ALTER TABLE public.aulas_ao_vivo ADD COLUMN IF NOT EXISTS visibilidade character varying(10) NOT NULL DEFAULT 'unlisted';
ALTER TABLE public.aulas_ao_vivo ADD COLUMN IF NOT EXISTS capa_url text;
ALTER TABLE public.aulas_ao_vivo ADD COLUMN IF NOT EXISTS capa_pathname text;
ALTER TABLE public.aulas_ao_vivo ADD COLUMN IF NOT EXISTS youtube_broadcast_id character varying(32);
ALTER TABLE public.aulas_ao_vivo ADD COLUMN IF NOT EXISTS youtube_stream_id character varying(64);
-- Último aviso do YouTube que não impediu o agendamento (ex.: capa recusada por canal não verificado).
ALTER TABLE public.aulas_ao_vivo ADD COLUMN IF NOT EXISTS youtube_aviso text;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_catalog.pg_constraint WHERE conname = 'ck_aulas_ao_vivo_visibilidade') THEN
        ALTER TABLE public.aulas_ao_vivo ADD CONSTRAINT ck_aulas_ao_vivo_visibilidade
            CHECK (visibilidade IN ('public', 'unlisted', 'private'));
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS idx_aulas_ao_vivo_agendada ON public.aulas_ao_vivo (turma_id, agendada_para)
    WHERE status = 'preparando' AND agendada_para IS NOT NULL;
