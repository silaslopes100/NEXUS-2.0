-- Banco do Console (ferramenta interna que gerencia as instalações do NEXUS de cada cliente).
-- Idempotente: `python -m console.cli preparar-banco` pode rodar a cada deploy.

CREATE TABLE IF NOT EXISTS operadores (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    nome VARCHAR(120) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    senha_hash TEXT NOT NULL,
    totp_segredo_cripto TEXT NOT NULL,
    -- Último passo TOTP aceito: o mesmo código não serve duas vezes.
    totp_ultimo_passo BIGINT NOT NULL DEFAULT 0,
    -- Incrementado ao sair de todas as sessões: tokens antigos param de valer.
    sessao_versao INTEGER NOT NULL DEFAULT 1,
    ativo BOOLEAN NOT NULL DEFAULT true,
    ultimo_login_em TIMESTAMPTZ,
    criado_em TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS tentativas_login (
    id BIGSERIAL PRIMARY KEY,
    email VARCHAR(255) NOT NULL,
    ip VARCHAR(64),
    sucesso BOOLEAN NOT NULL,
    criado_em TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_tentativas_login_email ON tentativas_login (email, criado_em DESC);

CREATE TABLE IF NOT EXISTS clientes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    nome VARCHAR(160) NOT NULL,
    slug VARCHAR(60) NOT NULL UNIQUE,
    status VARCHAR(16) NOT NULL DEFAULT 'ativo' CHECK (status IN ('ativo', 'suspenso')),
    observacoes TEXT,
    criado_em TIMESTAMPTZ NOT NULL DEFAULT now(),
    atualizado_em TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Onde roda a instalação do cliente (uma por cliente).
CREATE TABLE IF NOT EXISTS instalacoes (
    cliente_id UUID PRIMARY KEY REFERENCES clientes(id) ON DELETE CASCADE,
    instalacao_id VARCHAR(80) NOT NULL UNIQUE,
    api_url VARCHAR(300) NOT NULL,
    front_url VARCHAR(300),
    -- URL secreta do Deploy Hook da Vercel do frontend (gera novo build com a marca).
    deploy_hook_cripto TEXT,
    ultimo_status JSONB,
    ultimo_status_em TIMESTAMPTZ,
    atualizado_em TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Arquivos de marca enviados pelo operador (guardados para poder republicar).
CREATE TABLE IF NOT EXISTS assets (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    cliente_id UUID NOT NULL REFERENCES clientes(id) ON DELETE CASCADE,
    tipo VARCHAR(20) NOT NULL CHECK (tipo IN ('logo', 'logo_negativo', 'icone')),
    conteudo BYTEA NOT NULL,
    mime VARCHAR(60) NOT NULL,
    sha256 CHAR(64) NOT NULL,
    nome_original VARCHAR(255),
    criado_por UUID REFERENCES operadores(id),
    criado_em TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_assets_cliente ON assets (cliente_id, criado_em DESC);

-- Versões da configuração (marca, tema, logos, edição, módulos, perfis).
CREATE TABLE IF NOT EXISTS configuracoes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    cliente_id UUID NOT NULL REFERENCES clientes(id) ON DELETE CASCADE,
    versao INTEGER NOT NULL,
    dados JSONB NOT NULL,
    status VARCHAR(16) NOT NULL DEFAULT 'rascunho' CHECK (status IN ('rascunho', 'publicada', 'falhou')),
    -- Versão gravada na instalação (pode ser maior que `versao` se alguém publicou por fora).
    versao_instalacao INTEGER,
    erro TEXT,
    redeploy_disparado BOOLEAN NOT NULL DEFAULT false,
    criado_por UUID REFERENCES operadores(id),
    criado_em TIMESTAMPTZ NOT NULL DEFAULT now(),
    publicada_em TIMESTAMPTZ,
    publicada_por UUID REFERENCES operadores(id),
    UNIQUE (cliente_id, versao)
);

CREATE TABLE IF NOT EXISTS auditoria (
    id BIGSERIAL PRIMARY KEY,
    operador_id UUID REFERENCES operadores(id),
    acao VARCHAR(60) NOT NULL,
    cliente_id UUID REFERENCES clientes(id) ON DELETE SET NULL,
    detalhes JSONB,
    ip VARCHAR(64),
    criado_em TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_auditoria_criado ON auditoria (criado_em DESC);
CREATE INDEX IF NOT EXISTS idx_auditoria_cliente ON auditoria (cliente_id, criado_em DESC);

-- ---------------------------------------------------------------- Fase 4: provisionamento e atualizações

-- Recursos criados automaticamente para o cliente (vazios quando a instalação foi feita à mão).
ALTER TABLE instalacoes ADD COLUMN IF NOT EXISTS neon_projeto_id VARCHAR(80);
ALTER TABLE instalacoes ADD COLUMN IF NOT EXISTS vercel_api_projeto_id VARCHAR(80);
ALTER TABLE instalacoes ADD COLUMN IF NOT EXISTS vercel_front_projeto_id VARCHAR(80);
ALTER TABLE instalacoes ADD COLUMN IF NOT EXISTS vercel_api_nome VARCHAR(100);
ALTER TABLE instalacoes ADD COLUMN IF NOT EXISTS vercel_front_nome VARCHAR(100);
-- DSN direto do banco do cliente (cifrado): o Console aplica as migrações nas atualizações.
ALTER TABLE instalacoes ADD COLUMN IF NOT EXISTS dsn_cripto TEXT;
ALTER TABLE instalacoes ADD COLUMN IF NOT EXISTS versao_publicada VARCHAR(40);

-- Tarefas em passos (provisionamento de um cliente ou atualização de versão), retomáveis.
CREATE TABLE IF NOT EXISTS jobs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tipo VARCHAR(20) NOT NULL CHECK (tipo IN ('provisionamento', 'atualizacao', 'carga')),
    cliente_id UUID NOT NULL REFERENCES clientes(id) ON DELETE CASCADE,
    -- Atualizações em lote: um cliente por vez, na ordem, parando no primeiro erro.
    lote_id UUID,
    ordem INTEGER NOT NULL DEFAULT 0,
    status VARCHAR(20) NOT NULL DEFAULT 'pendente'
        CHECK (status IN ('pendente', 'em_andamento', 'aguardando_acao', 'concluido', 'falhou', 'cancelado')),
    passo VARCHAR(40),
    -- Parâmetros e ids criados a cada passo (permitem retomar sem recriar nada).
    dados JSONB NOT NULL DEFAULT '{}'::jsonb,
    -- Segredos gerados no caminho (DSN, token do convite do admin), cifrados com CONSOLE_SECRETS_KEY.
    segredos_cripto TEXT,
    erro TEXT,
    tentativas INTEGER NOT NULL DEFAULT 0,
    bloqueado_ate TIMESTAMPTZ,
    criado_por UUID REFERENCES operadores(id),
    criado_em TIMESTAMPTZ NOT NULL DEFAULT now(),
    atualizado_em TIMESTAMPTZ NOT NULL DEFAULT now(),
    concluido_em TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS idx_jobs_cliente ON jobs (cliente_id, criado_em DESC);
CREATE INDEX IF NOT EXISTS idx_jobs_lote ON jobs (lote_id, ordem) WHERE lote_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_jobs_ativos ON jobs (status) WHERE status IN ('pendente', 'em_andamento');
-- Um provisionamento ativo por cliente (cancelado/desfeito libera um novo).
CREATE UNIQUE INDEX IF NOT EXISTS uq_jobs_provisionamento_cliente ON jobs (cliente_id)
    WHERE tipo = 'provisionamento' AND status <> 'cancelado';
-- Tipo 'carga' (carga inicial executada depois da implantação): bancos criados antes dele têm o CHECK antigo.
ALTER TABLE jobs DROP CONSTRAINT IF EXISTS jobs_tipo_check;
ALTER TABLE jobs ADD CONSTRAINT jobs_tipo_check CHECK (tipo IN ('provisionamento', 'atualizacao', 'carga'));
-- Uma carga em execução por cliente.
CREATE UNIQUE INDEX IF NOT EXISTS uq_jobs_carga_ativa ON jobs (cliente_id)
    WHERE tipo = 'carga' AND status IN ('pendente', 'em_andamento');

CREATE TABLE IF NOT EXISTS job_eventos (
    id BIGSERIAL PRIMARY KEY,
    job_id UUID NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    passo VARCHAR(40),
    nivel VARCHAR(10) NOT NULL DEFAULT 'info' CHECK (nivel IN ('info', 'aviso', 'erro')),
    mensagem TEXT NOT NULL,
    criado_em TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_job_eventos_job ON job_eventos (job_id, id);

-- ---------------------------------------------------------------- Licença de uso e cobrança (Asaas)

-- Contrato do cliente: plano, valor e quem paga (a escola paga à equipe do NEXUS).
CREATE TABLE IF NOT EXISTS contratos (
    cliente_id UUID PRIMARY KEY REFERENCES clientes(id) ON DELETE CASCADE,
    plano VARCHAR(12) NOT NULL CHECK (plano IN ('mensal', 'trimestral', 'semestral', 'anual')),
    valor NUMERIC(12, 2) NOT NULL CHECK (valor > 0),
    meio VARCHAR(10) NOT NULL DEFAULT 'UNDEFINED' CHECK (meio IN ('BOLETO', 'PIX', 'UNDEFINED')),
    carencia_dias SMALLINT NOT NULL DEFAULT 7 CHECK (carencia_dias BETWEEN 0 AND 60),
    aviso_dias SMALLINT NOT NULL DEFAULT 15 CHECK (aviso_dias BETWEEN 0 AND 60),
    -- Quantos dias antes do vencimento da licença o Console gera a cobrança do próximo período.
    antecedencia_cobranca_dias SMALLINT NOT NULL DEFAULT 10 CHECK (antecedencia_cobranca_dias BETWEEN 1 AND 60),
    pagador_nome VARCHAR(160) NOT NULL,
    pagador_documento VARCHAR(14) NOT NULL,
    pagador_email VARCHAR(255) NOT NULL,
    pagador_telefone VARCHAR(20),
    asaas_cliente_id VARCHAR(60),
    -- Cobrança automática ligada (desligada = só ajustes manuais).
    ativo BOOLEAN NOT NULL DEFAULT true,
    criado_em TIMESTAMPTZ NOT NULL DEFAULT now(),
    atualizado_em TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS cobrancas (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    cliente_id UUID NOT NULL REFERENCES clientes(id) ON DELETE CASCADE,
    asaas_id VARCHAR(60) UNIQUE,
    status VARCHAR(12) NOT NULL DEFAULT 'pendente'
        CHECK (status IN ('pendente', 'pago', 'vencido', 'cancelado', 'estornado')),
    valor NUMERIC(12, 2) NOT NULL,
    vencimento DATE NOT NULL,
    -- Período da licença que esta cobrança paga.
    periodo_inicio DATE NOT NULL,
    periodo_fim DATE NOT NULL,
    meio VARCHAR(10),
    invoice_url TEXT,
    boleto_url TEXT,
    pix_copia_cola TEXT,
    pago_em TIMESTAMPTZ,
    forma_pagamento VARCHAR(20),
    -- Estorno/chargeback precisa de decisão do operador (a licença não é encurtada sozinha).
    alerta TEXT,
    criado_por UUID REFERENCES operadores(id),
    criado_em TIMESTAMPTZ NOT NULL DEFAULT now(),
    atualizado_em TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_cobrancas_cliente ON cobrancas (cliente_id, criado_em DESC);
-- Uma cobrança em aberto ou paga por período (o cron pode rodar duas vezes sem duplicar).
CREATE UNIQUE INDEX IF NOT EXISTS uq_cobrancas_periodo ON cobrancas (cliente_id, periodo_inicio)
    WHERE status IN ('pendente', 'vencido', 'pago');

CREATE TABLE IF NOT EXISTS licencas (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    cliente_id UUID NOT NULL REFERENCES clientes(id) ON DELETE CASCADE,
    numero INTEGER NOT NULL,
    valida_ate DATE NOT NULL,
    motivo VARCHAR(12) NOT NULL CHECK (motivo IN ('inicial', 'pagamento', 'manual', 'cortesia')),
    observacao TEXT,
    cobranca_id UUID REFERENCES cobrancas(id) ON DELETE SET NULL,
    -- Token assinado com CONSOLE_PRIVATE_KEY, exatamente o que a instalação recebe.
    token TEXT NOT NULL,
    emitida_por UUID REFERENCES operadores(id),
    emitida_em TIMESTAMPTZ NOT NULL DEFAULT now(),
    enviada_em TIMESTAMPTZ,
    erro_envio TEXT,
    UNIQUE (cliente_id, numero)
);

-- Eventos do webhook do Asaas já processados (o Asaas reenvia; cada evento vale uma vez).
CREATE TABLE IF NOT EXISTS webhook_eventos (
    evento_id VARCHAR(120) PRIMARY KEY,
    tipo VARCHAR(60) NOT NULL,
    asaas_id VARCHAR(60),
    resultado TEXT,
    recebido_em TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Parâmetros da carga inicial do cliente (o que vem da base atual do NEXUS na implantação).
-- {"polo": {"ativo", "polo_id", "tabelas"}, "cursos": {"ativo", "curso_ids", "tabelas"}}
CREATE TABLE IF NOT EXISTS cargas_iniciais (
    cliente_id UUID PRIMARY KEY REFERENCES clientes(id) ON DELETE CASCADE,
    parametros JSONB NOT NULL,
    atualizado_por UUID REFERENCES operadores(id) ON DELETE SET NULL,
    atualizado_em TIMESTAMPTZ NOT NULL DEFAULT now()
);
