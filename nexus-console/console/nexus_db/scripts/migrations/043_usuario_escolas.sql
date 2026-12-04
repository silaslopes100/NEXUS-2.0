-- Usuário Polo que também atua como Escola: escolas extras acessíveis no mesmo login.
-- usuarios.escola_id continua sendo a escola principal (perfil escola); esta tabela guarda as extras.
-- Nomes qualificados com public.: roda mesmo em sessão sem search_path. Idempotente.

CREATE TABLE IF NOT EXISTS public.usuario_escolas (
    id uuid DEFAULT gen_random_uuid() NOT NULL PRIMARY KEY,
    usuario_id uuid NOT NULL REFERENCES public.usuarios(id) ON DELETE CASCADE,
    escola_id uuid NOT NULL REFERENCES public.escolas(id) ON DELETE CASCADE,
    criado_por uuid REFERENCES public.usuarios(id) ON DELETE SET NULL,
    criado_em timestamp with time zone DEFAULT now(),
    CONSTRAINT uq_usuario_escolas UNIQUE (usuario_id, escola_id)
);

CREATE INDEX IF NOT EXISTS idx_usuario_escolas_escola ON public.usuario_escolas (escola_id);
