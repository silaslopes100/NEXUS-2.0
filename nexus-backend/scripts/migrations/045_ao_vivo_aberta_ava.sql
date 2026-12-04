-- Aulas ao vivo abertas ("Todos os alunos", criadas pelo Admin), vínculo com a aula do AVA gerada ao finalizar
-- e histórico de disparos de Avisos Pop-up no Chat.
-- Nomes qualificados com public.: roda mesmo em sessão sem search_path. Idempotente.

ALTER TABLE public.aulas_ao_vivo ALTER COLUMN professor_disciplina_id DROP NOT NULL;
ALTER TABLE public.aulas_ao_vivo ALTER COLUMN turma_id DROP NOT NULL;
ALTER TABLE public.aulas_ao_vivo ALTER COLUMN professor_id DROP NOT NULL;
ALTER TABLE public.aulas_ao_vivo ADD COLUMN IF NOT EXISTS publico character varying(8) NOT NULL DEFAULT 'turma';
ALTER TABLE public.aulas_ao_vivo ADD COLUMN IF NOT EXISTS ava_aula_id uuid
    REFERENCES public.ava_aulas(id) ON DELETE SET NULL;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_catalog.pg_constraint WHERE conname = 'ck_aulas_ao_vivo_publico') THEN
        ALTER TABLE public.aulas_ao_vivo ADD CONSTRAINT ck_aulas_ao_vivo_publico CHECK (
            (publico = 'turma' AND professor_disciplina_id IS NOT NULL AND turma_id IS NOT NULL
                AND professor_id IS NOT NULL)
            OR publico = 'todos');
    END IF;
END $$;

-- No máximo uma aula aberta no ar por vez.
CREATE UNIQUE INDEX IF NOT EXISTS uq_aulas_ao_vivo_aberta_no_ar ON public.aulas_ao_vivo ((true))
    WHERE publico = 'todos' AND status = 'ao_vivo';

-- Slides de aula aberta não têm turma: ficam com quem enviou.
ALTER TABLE public.ao_vivo_slides ALTER COLUMN turma_id DROP NOT NULL;

CREATE TABLE IF NOT EXISTS public.avisos_popup_disparos_chat (
    id uuid DEFAULT gen_random_uuid() NOT NULL PRIMARY KEY,
    aviso_id uuid NOT NULL REFERENCES public.avisos_popup(id) ON DELETE CASCADE,
    enviado_por uuid REFERENCES public.usuarios(id) ON DELETE SET NULL,
    enviado_em timestamp with time zone NOT NULL DEFAULT now(),
    total integer NOT NULL DEFAULT 0,
    enviados integer NOT NULL DEFAULT 0,
    status character varying(12) NOT NULL DEFAULT 'processando',
    erro text,
    CONSTRAINT ck_avisos_disparos_status CHECK (status IN ('processando', 'concluido', 'erro'))
);

CREATE INDEX IF NOT EXISTS idx_avisos_disparos_chat_aviso
    ON public.avisos_popup_disparos_chat (aviso_id, enviado_em DESC);
