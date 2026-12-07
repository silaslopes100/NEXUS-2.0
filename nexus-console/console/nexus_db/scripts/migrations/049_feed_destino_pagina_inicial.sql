-- Publicações do feed na página inicial pública: o Admin escolhe onde o post aparece.
-- feed = só no feed interno (padrão); ambos = feed e página inicial; pagina_inicial = só na página inicial.
ALTER TABLE public.feed_publicacoes
    ADD COLUMN IF NOT EXISTS destino text NOT NULL DEFAULT 'feed';

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'feed_publicacoes_destino_check') THEN
        ALTER TABLE public.feed_publicacoes
            ADD CONSTRAINT feed_publicacoes_destino_check CHECK (destino IN ('feed', 'ambos', 'pagina_inicial'));
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS idx_feed_publicacoes_pagina_inicial
    ON public.feed_publicacoes (fixado DESC, criado_em DESC)
    WHERE destino <> 'feed' AND excluido_em IS NULL;
