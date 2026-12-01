-- Licença de uso da plataforma, emitida e assinada pelo Console (PUT /instalacao/licenca).
-- Só tem efeito com LICENCA_OBRIGATORIA=1 na API; sem a variável, a instalação ignora a licença.
-- Apenas acrescenta tabelas. Idempotente.

CREATE TABLE IF NOT EXISTS instalacao_licenca (
    id SMALLINT PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    -- Token assinado pelo Console (payload + assinatura Ed25519); é a fonte da verdade.
    token TEXT NOT NULL,
    numero INTEGER NOT NULL CHECK (numero > 0),
    valida_ate DATE NOT NULL,
    recebida_em TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS instalacao_licenca_historico (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    numero INTEGER NOT NULL,
    valida_ate DATE NOT NULL,
    token TEXT NOT NULL,
    recebida_em TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_instalacao_licenca_historico_recebida
    ON instalacao_licenca_historico (recebida_em DESC);
