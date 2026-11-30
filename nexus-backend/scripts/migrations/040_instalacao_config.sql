-- Configuração white-label da instalação (marca, tema, logos, edição, módulos e perfis).
-- Gravada apenas pelo Console (PUT /instalacao/config assinado). Sem linha gravada, a API
-- usa o padrão embutido no código, idêntico ao comportamento anterior a esta migração.
-- Idempotente.

BEGIN;

CREATE TABLE IF NOT EXISTS instalacao_config (
    id SMALLINT PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    versao INTEGER NOT NULL CHECK (versao > 0),
    config JSONB NOT NULL,
    atualizado_em TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS instalacao_config_historico (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    versao INTEGER NOT NULL,
    config JSONB NOT NULL,
    origem VARCHAR(32) NOT NULL DEFAULT 'console',
    aplicada_em TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_instalacao_config_historico_aplicada
    ON instalacao_config_historico (aplicada_em DESC);

COMMIT;
