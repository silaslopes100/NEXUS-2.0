-- Layout pessoal das dashboards: quais blocos aparecem, em que ordem e tamanho.
-- Guarda só ids de blocos; os dados continuam vindo dos endpoints de cada dashboard, com as regras de acesso deles.
CREATE TABLE IF NOT EXISTS public.dashboard_layouts (
    usuario_id    UUID        NOT NULL REFERENCES public.usuarios(id) ON DELETE CASCADE,
    painel        TEXT        NOT NULL,
    layout        JSONB       NOT NULL,
    atualizado_em TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (usuario_id, painel)
);
