-- Aulas ao vivo: mensagens do chat do YouTube espelhadas no NEXUS (uma sincronização por aula, compartilhada).
-- Nomes qualificados com public.: roda mesmo em sessão sem search_path. Idempotente.

-- Estado do polling: id do chat da live, nextPageToken e quando o Google foi consultado pela última vez.
ALTER TABLE public.aulas_ao_vivo ADD COLUMN IF NOT EXISTS youtube_chat_id character varying(100);
ALTER TABLE public.aulas_ao_vivo ADD COLUMN IF NOT EXISTS youtube_chat_token text;
ALTER TABLE public.aulas_ao_vivo ADD COLUMN IF NOT EXISTS youtube_chat_sync_em timestamp with time zone;

CREATE TABLE IF NOT EXISTS public.ao_vivo_chat_youtube (
    ordem bigserial PRIMARY KEY,
    aula_id uuid NOT NULL REFERENCES public.aulas_ao_vivo(id) ON DELETE CASCADE,
    yt_id character varying(200) NOT NULL,
    autor_nome character varying(200) NOT NULL,
    autor_imagem text,
    autor_e_dono boolean DEFAULT false NOT NULL,
    texto text NOT NULL,
    publicado_em timestamp with time zone NOT NULL,
    UNIQUE (aula_id, yt_id)
);

CREATE INDEX IF NOT EXISTS idx_ao_vivo_chat_youtube_aula ON public.ao_vivo_chat_youtube (aula_id, ordem);
