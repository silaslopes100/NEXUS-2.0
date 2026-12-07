-- Cupons de desconto na compra do aluno EAD: valor fixo em R$, limite de usos,
-- uso único por aluno e ativar/desativar. Os usos são contados pelos pedidos
-- (pedidos.cupom_id) que não foram cancelados.
ALTER TABLE public.cupons
    ADD COLUMN IF NOT EXISTS valor_desconto numeric(10,2),
    ADD COLUMN IF NOT EXISTS limite_usos integer,
    ADD COLUMN IF NOT EXISTS uma_vez_por_aluno boolean NOT NULL DEFAULT false,
    ADD COLUMN IF NOT EXISTS ativo boolean NOT NULL DEFAULT true;

CREATE INDEX IF NOT EXISTS idx_cupons_codigo_upper ON public.cupons (upper(codigo));
CREATE INDEX IF NOT EXISTS idx_pedidos_cupom ON public.pedidos (cupom_id) WHERE cupom_id IS NOT NULL;
