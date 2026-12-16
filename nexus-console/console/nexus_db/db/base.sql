-- Esquema base de uma escola nova do NEXUS (gerado por scripts/gerar_base.py; não edite à mão).
-- Aplicado por: python scripts/migrar.py --novo
-- inclui-migracoes-ate: 040_instalacao_config.sql
-- Migrações com nome maior que a acima são aplicadas depois, por scripts/migrar.py.

--
-- PostgreSQL database dump
--

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Name: atualizar_totais_por_disciplina(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.atualizar_totais_por_disciplina() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
    IF OLD.carga_horaria IS DISTINCT FROM NEW.carga_horaria
       OR OLD.qtd_aulas_prevista IS DISTINCT FROM NEW.qtd_aulas_prevista THEN
        UPDATE professores SET horas_totais = 0
         WHERE id IN (
             SELECT professor_id FROM professor_disciplinas
             WHERE disciplina_id = NEW.id AND turma_id IS NULL
         );
    END IF;
    RETURN NEW;
END;
$$;

--
-- Name: atualizar_totais_por_vinculo(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.atualizar_totais_por_vinculo() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
    IF TG_OP = 'DELETE' OR TG_OP = 'UPDATE' THEN
        IF OLD.turma_id IS NULL THEN
            UPDATE professores SET horas_totais = 0 WHERE id = OLD.professor_id;
        END IF;
    END IF;
    IF TG_OP = 'INSERT' OR TG_OP = 'UPDATE' THEN
        IF NEW.turma_id IS NULL
           AND (TG_OP = 'INSERT' OR OLD.turma_id IS NOT NULL
                OR OLD.professor_id IS DISTINCT FROM NEW.professor_id) THEN
            UPDATE professores SET horas_totais = 0 WHERE id = NEW.professor_id;
        END IF;
    END IF;
    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    RETURN NEW;
END;
$$;

--
-- Name: calcular_totais_professor(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.calcular_totais_professor() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
    SELECT COALESCE(SUM(d.carga_horaria), 0),
           COALESCE(SUM(d.qtd_aulas_prevista), 0)
      INTO NEW.horas_totais, NEW.quantidade_aulas
      FROM professor_disciplinas v
      JOIN disciplinas d ON d.id = v.disciplina_id
     WHERE v.professor_id = NEW.id AND v.turma_id IS NULL;
    RETURN NEW;
END;
$$;

--
-- Name: fn_recalcular_carga_curso(uuid); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.fn_recalcular_carga_curso(p_curso_id uuid) RETURNS void
    LANGUAGE plpgsql
    AS $$
BEGIN
    IF p_curso_id IS NULL THEN
        RETURN;
    END IF;
    UPDATE cursos c
       SET carga_horaria_total = COALESCE(s.carga, 0),
           aulas_previstas_total = COALESCE(s.aulas, 0)
      FROM (SELECT SUM(COALESCE(carga_horaria, 0)) AS carga, SUM(COALESCE(qtd_aulas_prevista, 0)) AS aulas
              FROM disciplinas WHERE curso_id = p_curso_id AND COALESCE(ativo, true)) s
     WHERE c.id = p_curso_id;
END;
$$;

--
-- Name: tg_disciplinas_recalcular_curso(); Type: FUNCTION; Schema: public; Owner: -
--

CREATE FUNCTION public.tg_disciplinas_recalcular_curso() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
    IF TG_OP IN ('UPDATE', 'DELETE') THEN
        PERFORM fn_recalcular_carga_curso(OLD.curso_id);
    END IF;
    IF TG_OP IN ('INSERT', 'UPDATE') AND (TG_OP = 'INSERT' OR NEW.curso_id IS DISTINCT FROM OLD.curso_id
                                           OR NEW.carga_horaria IS DISTINCT FROM OLD.carga_horaria
                                           OR NEW.qtd_aulas_prevista IS DISTINCT FROM OLD.qtd_aulas_prevista
                                           OR NEW.ativo IS DISTINCT FROM OLD.ativo) THEN
        PERFORM fn_recalcular_carga_curso(NEW.curso_id);
    END IF;
    RETURN NULL;
END;
$$;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: alunos; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.alunos (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    usuario_id uuid NOT NULL,
    polo_id uuid,
    escola_id uuid,
    modalidade character varying(16) DEFAULT 'polo'::character varying,
    numero_matricula character varying(32),
    data_nascimento date,
    status character varying(16) DEFAULT 'ativo'::character varying,
    ultima_movimentacao_em timestamp with time zone,
    legacy_table character varying(64),
    legacy_id bigint,
    synced_at timestamp with time zone DEFAULT now(),
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now(),
    revalidado_em timestamp with time zone,
    ranking_visivel boolean DEFAULT true NOT NULL
);

--
-- Name: alunos_desistentes; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.alunos_desistentes (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    aluno_id uuid NOT NULL,
    motivo text,
    data_marcacao timestamp with time zone DEFAULT now(),
    taxa_regularizacao_paga boolean DEFAULT false,
    legacy_table character varying(64),
    legacy_id bigint,
    synced_at timestamp with time zone DEFAULT now(),
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now(),
    reingresso_em timestamp with time zone,
    matricula_anterior character varying(32)
);

--
-- Name: anexos_aula; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.anexos_aula (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    aula_id uuid NOT NULL,
    nome character varying(255),
    url text NOT NULL,
    tipo character varying(50),
    criado_em timestamp with time zone DEFAULT now()
);

--
-- Name: atas; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.atas (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    aula_id uuid CONSTRAINT atas_aula_id_not_null1 NOT NULL,
    professor_id uuid NOT NULL,
    conteudo text,
    url_pdf text,
    criado_em timestamp with time zone DEFAULT now()
);

--
-- Name: atas_aula; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.atas_aula (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    professor_disciplina_id uuid,
    numero_aula integer,
    data_aula date,
    conteudo_ata text,
    legacy_table character varying(64),
    legacy_id bigint,
    synced_at timestamp with time zone DEFAULT now(),
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now()
);

--
-- Name: aulas; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.aulas (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    professor_id uuid NOT NULL,
    materia_id uuid,
    escola_id uuid,
    polo_id uuid,
    data_aula date NOT NULL,
    conteudo text,
    total_aulas_previstas integer,
    criado_em timestamp with time zone DEFAULT now()
);

--
-- Name: aulas_ministradas; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.aulas_ministradas (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    professor_disciplina_id uuid NOT NULL,
    data_aula date NOT NULL,
    numero_aula integer DEFAULT 1 NOT NULL,
    conteudo_ministrado text,
    observacoes text,
    visivel_aluno boolean DEFAULT true NOT NULL,
    criado_por uuid,
    criado_em timestamp with time zone DEFAULT now() NOT NULL,
    atualizado_em timestamp with time zone DEFAULT now() NOT NULL,
    tipo character varying(16) DEFAULT 'prevista'::character varying NOT NULL,
    aula_prevista_id uuid,
    horas numeric(6,2),
    justificativa text,
    CONSTRAINT aulas_ministradas_numero_aula_check CHECK ((numero_aula >= 1)),
    CONSTRAINT ck_aulas_ministradas_tipo CHECK (((tipo)::text = ANY ((ARRAY['prevista'::character varying, 'reposicao'::character varying, 'extra'::character varying, 'reforco'::character varying, 'complemento'::character varying, 'revisao'::character varying])::text[])))
);

--
-- Name: aulas_previstas; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.aulas_previstas (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    turma_id uuid NOT NULL,
    disciplina_id uuid NOT NULL,
    numero integer NOT NULL,
    data_prevista date NOT NULL,
    horas_previstas numeric(6,2) NOT NULL,
    criado_em timestamp with time zone DEFAULT now() NOT NULL,
    atualizado_em timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT aulas_previstas_horas_previstas_check CHECK ((horas_previstas > (0)::numeric)),
    CONSTRAINT aulas_previstas_numero_check CHECK ((numero >= 1))
);

--
-- Name: ava_anotacoes; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.ava_anotacoes (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    usuario_id uuid NOT NULL,
    aula_id uuid NOT NULL,
    texto text NOT NULL,
    posicao_seg integer,
    criado_em timestamp with time zone DEFAULT now() NOT NULL,
    atualizado_em timestamp with time zone DEFAULT now() NOT NULL
);

--
-- Name: ava_aula_avaliacoes; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.ava_aula_avaliacoes (
    usuario_id uuid NOT NULL,
    aula_id uuid NOT NULL,
    nota smallint NOT NULL,
    criado_em timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_ava_aula_avaliacao_nota CHECK (((nota >= 1) AND (nota <= 5)))
);

--
-- Name: ava_aula_itens; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.ava_aula_itens (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    aula_id uuid NOT NULL,
    tipo character varying(16) NOT NULL,
    titulo character varying(255),
    url text,
    provedor character varying(16),
    embed_id character varying(128),
    conteudo_html text,
    arquivo_pathname character varying(200),
    arquivo_nome character varying(255),
    arquivo_mime character varying(127),
    arquivo_tamanho bigint,
    permite_download boolean DEFAULT true NOT NULL,
    ordem integer DEFAULT 0 NOT NULL,
    criado_em timestamp with time zone DEFAULT now() NOT NULL,
    atualizado_em timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_ava_item_tipo CHECK (((tipo)::text = ANY ((ARRAY['video_embed'::character varying, 'arquivo'::character varying, 'imagem'::character varying, 'link'::character varying, 'texto'::character varying])::text[])))
);

--
-- Name: ava_aulas; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.ava_aulas (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    capitulo_id uuid NOT NULL,
    titulo character varying(255) NOT NULL,
    descricao text,
    tipo character varying(16) DEFAULT 'conteudo'::character varying NOT NULL,
    avaliacao_id uuid,
    duracao_min integer,
    ordem integer DEFAULT 0 NOT NULL,
    publicado boolean DEFAULT true NOT NULL,
    obrigatoria boolean DEFAULT true NOT NULL,
    liberar_apos_dias integer,
    capa_url text,
    criado_em timestamp with time zone DEFAULT now() NOT NULL,
    atualizado_em timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_ava_aula_tipo CHECK (((tipo)::text = ANY ((ARRAY['conteudo'::character varying, 'avaliacao'::character varying])::text[])))
);

--
-- Name: ava_capitulos; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.ava_capitulos (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    disciplina_id uuid,
    treinamento_id uuid,
    titulo character varying(255) NOT NULL,
    descricao text,
    ordem integer DEFAULT 0 NOT NULL,
    publicado boolean DEFAULT true NOT NULL,
    criado_em timestamp with time zone DEFAULT now() NOT NULL,
    atualizado_em timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_ava_capitulo_dono CHECK (((disciplina_id IS NULL) <> (treinamento_id IS NULL)))
);

--
-- Name: ava_disciplina_config; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.ava_disciplina_config (
    disciplina_id uuid NOT NULL,
    capa_url text,
    descricao_ava text,
    sequencial boolean DEFAULT false NOT NULL,
    publicado boolean DEFAULT false NOT NULL,
    criado_em timestamp with time zone DEFAULT now() NOT NULL,
    atualizado_em timestamp with time zone DEFAULT now() NOT NULL,
    valor_ead numeric(10,2) DEFAULT 45.00 NOT NULL,
    livro_disponivel boolean DEFAULT false NOT NULL,
    valor_livro_ead numeric(10,2) DEFAULT 25.00 NOT NULL,
    CONSTRAINT ck_ava_config_valores CHECK (((valor_ead >= (0)::numeric) AND (valor_livro_ead >= (0)::numeric)))
);

--
-- Name: ava_progresso; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.ava_progresso (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    usuario_id uuid NOT NULL,
    aula_id uuid NOT NULL,
    status character varying(16) DEFAULT 'iniciada'::character varying NOT NULL,
    percentual integer DEFAULT 0 NOT NULL,
    posicao_seg integer,
    ultimo_acesso_em timestamp with time zone DEFAULT now() NOT NULL,
    concluido_em timestamp with time zone,
    CONSTRAINT ck_ava_progresso_status CHECK (((status)::text = ANY ((ARRAY['iniciada'::character varying, 'concluida'::character varying])::text[])))
);

--
-- Name: ava_treinamento_conclusoes; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.ava_treinamento_conclusoes (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    treinamento_id uuid NOT NULL,
    usuario_id uuid NOT NULL,
    concluido_em timestamp with time zone DEFAULT now() NOT NULL,
    codigo_validacao character varying(16) NOT NULL
);

--
-- Name: ava_treinamento_unidades; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.ava_treinamento_unidades (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    treinamento_id uuid NOT NULL,
    polo_id uuid,
    escola_id uuid,
    CONSTRAINT ck_ava_treinamento_unidade CHECK (((polo_id IS NULL) <> (escola_id IS NULL)))
);

--
-- Name: ava_treinamentos; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.ava_treinamentos (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    titulo character varying(255) NOT NULL,
    descricao text,
    capa_url text,
    categoria character varying(16) DEFAULT 'treinamento'::character varying NOT NULL,
    carga_horaria integer,
    perfis_alvo text[] DEFAULT ARRAY['polo'::text, 'escola'::text, 'professor'::text] NOT NULL,
    certificado_ativo boolean DEFAULT true NOT NULL,
    sequencial boolean DEFAULT false NOT NULL,
    data_inicio date,
    data_fim date,
    publicado boolean DEFAULT false NOT NULL,
    criado_por uuid,
    criado_em timestamp with time zone DEFAULT now() NOT NULL,
    atualizado_em timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_ava_treinamento_categoria CHECK (((categoria)::text = ANY ((ARRAY['treinamento'::character varying, 'workshop'::character varying, 'capacitacao'::character varying])::text[])))
);

--
-- Name: avaliacao_alternativas; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.avaliacao_alternativas (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    questao_id uuid NOT NULL,
    texto text NOT NULL,
    correta boolean DEFAULT false NOT NULL,
    ordem integer DEFAULT 0 NOT NULL
);

--
-- Name: avaliacao_questoes; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.avaliacao_questoes (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    avaliacao_id uuid NOT NULL,
    enunciado text NOT NULL,
    ordem integer DEFAULT 0 NOT NULL,
    peso numeric(5,2) DEFAULT 1 NOT NULL,
    CONSTRAINT avaliacao_questoes_peso_check CHECK ((peso > (0)::numeric))
);

--
-- Name: avaliacao_tentativas; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.avaliacao_tentativas (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    avaliacao_id uuid NOT NULL,
    aluno_id uuid NOT NULL,
    licenca_id uuid,
    contexto character varying(16) DEFAULT 'prova_licenca'::character varying NOT NULL,
    status character varying(16) DEFAULT 'em_andamento'::character varying NOT NULL,
    ordem_questoes jsonb,
    respostas jsonb DEFAULT '{}'::jsonb NOT NULL,
    nota numeric(4,2),
    nota_id uuid,
    iniciada_em timestamp with time zone DEFAULT now() NOT NULL,
    expira_em timestamp with time zone,
    finalizada_em timestamp with time zone,
    CONSTRAINT avaliacao_tentativas_contexto_check CHECK (((contexto)::text = ANY ((ARRAY['prova_licenca'::character varying, 'ava'::character varying])::text[]))),
    CONSTRAINT avaliacao_tentativas_status_check CHECK (((status)::text = ANY ((ARRAY['em_andamento'::character varying, 'finalizada'::character varying, 'expirada'::character varying])::text[])))
);

--
-- Name: avaliacoes; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.avaliacoes (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    disciplina_id uuid NOT NULL,
    titulo character varying(255) NOT NULL,
    instrucoes text,
    tempo_limite_min integer,
    tentativas_max integer DEFAULT 2 NOT NULL,
    nota_minima numeric(4,2) DEFAULT 6.0 NOT NULL,
    embaralhar boolean DEFAULT false NOT NULL,
    ativo boolean DEFAULT false NOT NULL,
    origem character varying(16) DEFAULT 'manual'::character varying NOT NULL,
    criado_por uuid,
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now(),
    CONSTRAINT avaliacoes_nota_minima_check CHECK (((nota_minima >= (0)::numeric) AND (nota_minima <= (10)::numeric))),
    CONSTRAINT avaliacoes_origem_check CHECK (((origem)::text = ANY ((ARRAY['manual'::character varying, 'demo'::character varying])::text[]))),
    CONSTRAINT avaliacoes_tempo_limite_min_check CHECK (((tempo_limite_min IS NULL) OR ((tempo_limite_min >= 1) AND (tempo_limite_min <= 600)))),
    CONSTRAINT avaliacoes_tentativas_max_check CHECK (((tentativas_max >= 1) AND (tentativas_max <= 20)))
);

--
-- Name: avisos_liberacao_ead; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.avisos_liberacao_ead (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    disciplina_id uuid,
    data_liberacao date,
    notificado_em timestamp with time zone,
    legacy_table character varying(64),
    legacy_id bigint,
    synced_at timestamp with time zone DEFAULT now(),
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now()
);

--
-- Name: avisos_popup; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.avisos_popup (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    titulo character varying(200) NOT NULL,
    conteudo_html text DEFAULT ''::text NOT NULL,
    criado_por uuid,
    publico_tipo character varying(16) DEFAULT 'todos'::character varying NOT NULL,
    perfis text[],
    polo_id uuid,
    escola_id uuid,
    inicio_em timestamp with time zone NOT NULL,
    fim_em timestamp with time zone NOT NULL,
    frequencia character varying(16) DEFAULT 'uma_vez'::character varying NOT NULL,
    exige_confirmacao boolean DEFAULT false NOT NULL,
    prioridade integer DEFAULT 0 NOT NULL,
    ativo boolean DEFAULT true NOT NULL,
    cor_destaque character varying(16),
    largura character varying(16) DEFAULT 'media'::character varying NOT NULL,
    criado_em timestamp with time zone DEFAULT now() NOT NULL,
    atualizado_em timestamp with time zone DEFAULT now() NOT NULL,
    excluido_em timestamp with time zone,
    CONSTRAINT ck_aviso_frequencia CHECK (((frequencia)::text = ANY ((ARRAY['uma_vez'::character varying, 'ate_confirmar'::character varying, 'toda_sessao'::character varying])::text[]))),
    CONSTRAINT ck_aviso_largura CHECK (((largura)::text = ANY ((ARRAY['pequena'::character varying, 'media'::character varying, 'grande'::character varying])::text[]))),
    CONSTRAINT ck_aviso_periodo CHECK ((fim_em > inicio_em)),
    CONSTRAINT ck_aviso_publico CHECK (((publico_tipo)::text = ANY ((ARRAY['todos'::character varying, 'perfis'::character varying, 'usuarios'::character varying])::text[])))
);

--
-- Name: avisos_popup_midias; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.avisos_popup_midias (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    aviso_id uuid NOT NULL,
    tipo character varying(16) NOT NULL,
    url text NOT NULL,
    storage_key character varying(200),
    nome character varying(255),
    mime character varying(127),
    tamanho bigint,
    embed_tipo character varying(16),
    embed_id character varying(64),
    ordem integer DEFAULT 0 NOT NULL,
    CONSTRAINT ck_aviso_midia_tipo CHECK (((tipo)::text = ANY ((ARRAY['imagem'::character varying, 'video'::character varying, 'arquivo'::character varying, 'video_link'::character varying])::text[])))
);

--
-- Name: avisos_popup_usuarios; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.avisos_popup_usuarios (
    aviso_id uuid NOT NULL,
    usuario_id uuid NOT NULL
);

--
-- Name: avisos_popup_visualizacoes; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.avisos_popup_visualizacoes (
    aviso_id uuid NOT NULL,
    usuario_id uuid NOT NULL,
    primeira_vez_em timestamp with time zone DEFAULT now() NOT NULL,
    ultima_vez_em timestamp with time zone DEFAULT now() NOT NULL,
    vezes integer DEFAULT 1 NOT NULL,
    confirmado_em timestamp with time zone
);

--
-- Name: calendario_ead; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.calendario_ead (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    materia_id uuid NOT NULL,
    data_liberacao date NOT NULL,
    semestre integer,
    ano integer,
    criado_por uuid,
    criado_em timestamp with time zone DEFAULT now()
);

--
-- Name: calendarios_academicos; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.calendarios_academicos (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    nome character varying(255) NOT NULL,
    descricao text,
    data_inicio date NOT NULL,
    data_fim date NOT NULL,
    dias_semana integer[] NOT NULL,
    meses_recesso integer[] DEFAULT '{7,12}'::integer[] NOT NULL,
    feriados jsonb DEFAULT '[]'::jsonb NOT NULL,
    datas_excluidas date[] DEFAULT '{}'::date[] NOT NULL,
    datas_extras date[] DEFAULT '{}'::date[] NOT NULL,
    regras jsonb DEFAULT '{}'::jsonb NOT NULL,
    ativo boolean DEFAULT true NOT NULL,
    criado_em timestamp with time zone DEFAULT now() NOT NULL,
    atualizado_em timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_calendario_dias CHECK ((cardinality(dias_semana) > 0)),
    CONSTRAINT ck_calendario_periodo CHECK ((data_fim >= data_inicio))
);

--
-- Name: certificados; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.certificados (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    aluno_id uuid,
    curso_id uuid,
    data_estagio_teologia_ministerio date,
    data_estagio_homiletica date,
    emitido_em timestamp with time zone,
    url_arquivo character varying(500),
    legacy_table character varying(64),
    legacy_id bigint,
    synced_at timestamp with time zone DEFAULT now(),
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now()
);

--
-- Name: chat_conversas; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.chat_conversas (
    id uuid NOT NULL,
    chave character varying(200) NOT NULL,
    tipo character varying(16) NOT NULL,
    titulo character varying(255),
    turma_id uuid,
    criado_por uuid,
    status character varying(16) DEFAULT 'ativa'::character varying NOT NULL,
    encerrada_em timestamp with time zone,
    encerrada_por uuid,
    ultima_mensagem_em timestamp with time zone,
    criado_em timestamp with time zone DEFAULT now() NOT NULL,
    atualizado_em timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT chat_conversas_status_check CHECK (((status)::text = ANY ((ARRAY['ativa'::character varying, 'encerrada'::character varying])::text[]))),
    CONSTRAINT chat_conversas_tipo_check CHECK (((tipo)::text = ANY ((ARRAY['individual'::character varying, 'grupo'::character varying])::text[])))
);

--
-- Name: chat_membros; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.chat_membros (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    conversa_id uuid NOT NULL,
    usuario_id uuid NOT NULL,
    papel character varying(16) DEFAULT 'membro'::character varying NOT NULL,
    ultima_leitura_em timestamp with time zone,
    oculta_em timestamp with time zone,
    entrou_em timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT chat_membros_papel_check CHECK (((papel)::text = ANY ((ARRAY['membro'::character varying, 'moderador'::character varying])::text[])))
);

--
-- Name: chat_mensagens; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.chat_mensagens (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    conversa_id uuid NOT NULL,
    remetente_id uuid,
    tipo character varying(16) DEFAULT 'texto'::character varying NOT NULL,
    texto text,
    anexo_url character varying(1000),
    anexo_storage_key character varying(500),
    anexo_nome character varying(255),
    anexo_mime character varying(127),
    anexo_tamanho bigint,
    criado_em timestamp with time zone DEFAULT now() NOT NULL,
    ref_tipo character varying(16),
    ref_id uuid,
    CONSTRAINT chat_mensagens_tipo_check CHECK (((tipo)::text = ANY ((ARRAY['texto'::character varying, 'anexo'::character varying, 'sistema'::character varying])::text[])))
);

--
-- Name: chat_mensagens_historico; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.chat_mensagens_historico (
    id uuid NOT NULL,
    conversa_id uuid NOT NULL,
    remetente_id uuid,
    tipo character varying(16) DEFAULT 'texto'::character varying NOT NULL,
    texto text,
    anexo_url character varying(1000),
    anexo_storage_key character varying(500),
    anexo_nome character varying(255),
    anexo_mime character varying(127),
    anexo_tamanho bigint,
    criado_em timestamp with time zone NOT NULL,
    arquivada_em timestamp with time zone DEFAULT now() NOT NULL,
    ref_tipo character varying(16),
    ref_id uuid
);

--
-- Name: compras_disciplina_ead; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.compras_disciplina_ead (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    aluno_id uuid NOT NULL,
    disciplina_id uuid,
    valor_pago numeric(10,2),
    status_pagamento character varying(32) DEFAULT 'pendente'::character varying,
    liberada_em timestamp with time zone,
    prazo_conclusao timestamp with time zone,
    reprovado_por_prazo boolean DEFAULT false,
    legacy_table character varying(64),
    legacy_id bigint,
    synced_at timestamp with time zone DEFAULT now(),
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now(),
    pedido_id uuid,
    turma_id uuid,
    com_livro boolean DEFAULT false NOT NULL,
    origem character varying(12) DEFAULT 'legado'::character varying NOT NULL,
    liberada_por uuid,
    motivo character varying(32),
    motivo_texto text,
    cancelada_em timestamp with time zone,
    cancelada_por uuid,
    CONSTRAINT ck_compras_ead_origem CHECK (((origem)::text = ANY ((ARRAY['loja'::character varying, 'manual'::character varying, 'bolsa'::character varying, 'legado'::character varying])::text[])))
);

--
-- Name: config_ranking_polos; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.config_ranking_polos (
    id smallint DEFAULT 1 NOT NULL,
    peso_notas numeric(6,2) DEFAULT 40 NOT NULL,
    peso_frequencia numeric(6,2) DEFAULT 30 NOT NULL,
    peso_compras numeric(6,2) DEFAULT 30 NOT NULL,
    atualizado_por uuid,
    atualizado_em timestamp with time zone DEFAULT now(),
    CONSTRAINT ck_config_ranking_pesos CHECK (((peso_notas >= (0)::numeric) AND (peso_frequencia >= (0)::numeric) AND (peso_compras >= (0)::numeric) AND (((peso_notas + peso_frequencia) + peso_compras) > (0)::numeric))),
    CONSTRAINT config_ranking_polos_id_check CHECK ((id = 1))
);

--
-- Name: configuracoes; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.configuracoes (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    chave character varying(255) NOT NULL,
    valor jsonb,
    legacy_table character varying(64),
    legacy_id bigint,
    synced_at timestamp with time zone DEFAULT now(),
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now()
);

--
-- Name: conteudo_progresso; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.conteudo_progresso (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    aluno_id uuid NOT NULL,
    conteudo_id uuid NOT NULL,
    concluido_em timestamp with time zone DEFAULT now() NOT NULL
);

--
-- Name: conversa_membros; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.conversa_membros (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    conversa_id uuid NOT NULL,
    usuario_id uuid NOT NULL,
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now()
);

--
-- Name: conversas; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.conversas (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tipo character varying(16) DEFAULT 'individual'::character varying,
    criada_em timestamp with time zone DEFAULT now(),
    encerrada_em timestamp with time zone,
    legacy_table character varying(64),
    legacy_id bigint,
    synced_at timestamp with time zone DEFAULT now(),
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now()
);

--
-- Name: cupons; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.cupons (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    codigo character varying(64),
    percentual_desconto numeric(5,2),
    valido_de date,
    valido_ate date,
    legacy_table character varying(64),
    legacy_id bigint,
    synced_at timestamp with time zone DEFAULT now(),
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now()
);

--
-- Name: cursos; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.cursos (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    nome character varying(255) NOT NULL,
    descricao text,
    modalidade character varying(16) DEFAULT 'hibrido'::character varying,
    carga_horaria_total integer,
    semestres integer DEFAULT 3,
    status character varying(16) DEFAULT 'ativo'::character varying,
    synced_at timestamp with time zone DEFAULT now(),
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now(),
    nivel_academico character varying(32),
    calendario_id uuid,
    aulas_previstas_total integer DEFAULT 0 NOT NULL,
    valor_ead numeric(10,2),
    modo_venda_ead character varying(20) DEFAULT 'curso'::character varying NOT NULL,
    capa_url text,
    CONSTRAINT ck_cursos_valor_ead CHECK (((valor_ead IS NULL) OR (valor_ead > (0)::numeric))),
    CONSTRAINT ck_cursos_modo_venda_ead CHECK (((modo_venda_ead)::text = ANY ((ARRAY['curso'::character varying, 'disciplina'::character varying, 'turma'::character varying])::text[]))),
    CONSTRAINT ck_cursos_nivel_academico CHECK (((nivel_academico IS NULL) OR ((nivel_academico)::text = ANY ((ARRAY['bacharelado'::character varying, 'licenciatura'::character varying, 'tecnologo'::character varying, 'pos_graduacao'::character varying, 'mestrado'::character varying, 'curso_livre'::character varying])::text[]))))
);

--
-- Name: disciplina_conteudos; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.disciplina_conteudos (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    disciplina_id uuid,
    titulo character varying(255),
    tipo_midia character varying(32),
    url_arquivo character varying(500),
    ordem integer DEFAULT 0,
    legacy_table character varying(64),
    legacy_id bigint,
    synced_at timestamp with time zone DEFAULT now(),
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now(),
    arquivo_storage_key character varying(500),
    arquivo_nome character varying(255),
    arquivo_mime_type character varying(127),
    arquivo_tamanho_bytes bigint
);

--
-- Name: disciplinas; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.disciplinas (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    curso_id uuid,
    semestre integer,
    nome character varying(255) NOT NULL,
    ordem integer DEFAULT 0,
    carga_horaria integer,
    qtd_aulas_prevista integer,
    tipo character varying(16) DEFAULT 'presencial'::character varying,
    eh_extra_grade boolean DEFAULT false,
    legacy_table character varying(64),
    legacy_id bigint,
    synced_at timestamp with time zone DEFAULT now(),
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now(),
    preco numeric(12,2),
    peso_livro_g integer,
    ativo boolean DEFAULT true NOT NULL,
    sku character varying(64) NOT NULL,
    ead_prazo_dias integer,
    CONSTRAINT ck_disciplinas_ead_prazo CHECK (((ead_prazo_dias IS NULL) OR (ead_prazo_dias > 0))),
    CONSTRAINT ck_disciplinas_peso_livro CHECK (((peso_livro_g IS NULL) OR (peso_livro_g >= 0))),
    CONSTRAINT ck_disciplinas_preco_nao_negativo CHECK (((preco IS NULL) OR (preco >= (0)::numeric)))
);

--
-- Name: COLUMN disciplinas.preco; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.disciplinas.preco IS 'Preco informativo (R$); nao usado em pedidos/cobrancas';

--
-- Name: COLUMN disciplinas.sku; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.disciplinas.sku IS 'SKU do kit da disciplina (livro + licença); espelhado em produtos.sku';

--
-- Name: envios; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.envios (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    pedido_id uuid NOT NULL,
    transportadora character varying(64),
    codigo_rastreio character varying(64),
    volumes integer DEFAULT 1 NOT NULL,
    peso_total_g integer,
    etiqueta_gerada_em timestamp with time zone,
    enviado_por uuid,
    enviado_em timestamp with time zone,
    observacao text,
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now(),
    CONSTRAINT envios_volumes_check CHECK ((volumes > 0))
);

--
-- Name: escolas; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.escolas (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    polo_id uuid,
    nome character varying(255) NOT NULL,
    cep character varying(16),
    logradouro character varying(255),
    numero character varying(32),
    bairro character varying(255),
    cidade character varying(255),
    uf character varying(2),
    complemento character varying(255),
    status character varying(16) DEFAULT 'ativo'::character varying,
    legacy_table character varying(64),
    legacy_id bigint,
    synced_at timestamp with time zone DEFAULT now(),
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now(),
    secretario_usuario_id uuid
);

--
-- Name: estagio_arquivos; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.estagio_arquivos (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    submissao_id uuid NOT NULL,
    tipo character varying(16) NOT NULL,
    nome character varying(255) NOT NULL,
    mime character varying(127) NOT NULL,
    tamanho bigint NOT NULL,
    url text NOT NULL,
    storage_key character varying(200) NOT NULL,
    criado_em timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_estagio_arquivo_tipo CHECK (((tipo)::text = ANY ((ARRAY['carta'::character varying, 'relatorio'::character varying, 'foto'::character varying])::text[])))
);

--
-- Name: estagio_arquivos_base; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.estagio_arquivos_base (
    chave character varying(32) NOT NULL,
    nome character varying(255) NOT NULL,
    mime character varying(127) NOT NULL,
    tamanho bigint NOT NULL,
    url text NOT NULL,
    storage_key character varying(200) NOT NULL,
    atualizado_em timestamp with time zone DEFAULT now() NOT NULL,
    atualizado_por uuid,
    CONSTRAINT ck_estagio_base_chave CHECK (((chave)::text = ANY ((ARRAY['manual'::character varying, 'carta_modelo'::character varying, 'relatorio_modelo'::character varying])::text[])))
);

--
-- Name: estagio_config; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.estagio_config (
    id smallint DEFAULT 1 NOT NULL,
    video_url text,
    atualizado_em timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_estagio_config_unica CHECK ((id = 1))
);

--
-- Name: estagio_eventos; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.estagio_eventos (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    submissao_id uuid NOT NULL,
    acao character varying(16) NOT NULL,
    comentario text,
    usuario_id uuid,
    criado_em timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_estagio_evento_acao CHECK (((acao)::text = ANY ((ARRAY['enviado'::character varying, 'reenviado'::character varying, 'aprovado'::character varying, 'negado'::character varying])::text[])))
);

--
-- Name: estagio_submissoes; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.estagio_submissoes (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    aluno_id uuid NOT NULL,
    etapa character varying(32) NOT NULL,
    status character varying(16) DEFAULT 'em_analise'::character varying NOT NULL,
    horas integer DEFAULT 50 NOT NULL,
    comentario_feedback text,
    avaliado_por uuid,
    avaliado_em timestamp with time zone,
    visto_pelo_aluno boolean DEFAULT true NOT NULL,
    codigo_comprovante character varying(20),
    enviado_em timestamp with time zone DEFAULT now() NOT NULL,
    atualizado_em timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_estagio_etapa CHECK (((etapa)::text = ANY ((ARRAY['teologia_ministerio'::character varying, 'homiletica'::character varying])::text[]))),
    CONSTRAINT ck_estagio_status CHECK (((status)::text = ANY ((ARRAY['em_analise'::character varying, 'aprovado'::character varying, 'negado'::character varying])::text[])))
);

--
-- Name: estoque_livros; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.estoque_livros (
    disciplina_id uuid NOT NULL,
    quantidade integer DEFAULT 0 NOT NULL,
    atualizado_em timestamp with time zone DEFAULT now() NOT NULL,
    atualizado_por uuid
);

--
-- Name: COLUMN estoque_livros.quantidade; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.estoque_livros.quantidade IS 'Saldo de livros no Estoque Central; negativo = enviado sem estoque';

--
-- Name: estoque_movimentacoes; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.estoque_movimentacoes (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    disciplina_id uuid NOT NULL,
    tipo character varying(16) NOT NULL,
    quantidade integer NOT NULL,
    saldo_apos integer NOT NULL,
    pedido_id uuid,
    usuario_id uuid,
    observacao text,
    criado_em timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_estoque_mov_tipo CHECK (((tipo)::text = ANY ((ARRAY['entrada'::character varying, 'ajuste'::character varying, 'baixa_envio'::character varying, 'troca_entrada'::character varying, 'troca_saida'::character varying])::text[])))
);

--
-- Name: COLUMN estoque_movimentacoes.quantidade; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.estoque_movimentacoes.quantidade IS 'Variação com sinal (+entrada, -baixa; ajuste = novo saldo - saldo anterior)';

--
-- Name: etl_erros; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.etl_erros (
    id bigint NOT NULL,
    execucao_id bigint,
    tabela_origem character varying(64),
    id_origem character varying(255),
    erro text,
    linha_raw jsonb,
    criado_em timestamp with time zone DEFAULT now()
);

--
-- Name: etl_erros_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.etl_erros_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

--
-- Name: etl_erros_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.etl_erros_id_seq OWNED BY public.etl_erros.id;

--
-- Name: etl_sync_runs; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.etl_sync_runs (
    id bigint NOT NULL,
    modo character varying(16) NOT NULL,
    iniciado_em timestamp with time zone DEFAULT now() NOT NULL,
    finalizado_em timestamp with time zone,
    total_lido bigint DEFAULT 0,
    total_inserido bigint DEFAULT 0,
    total_atualizado bigint DEFAULT 0,
    total_erro bigint DEFAULT 0,
    status character varying(16) DEFAULT 'rodando'::character varying
);

--
-- Name: etl_sync_runs_id_seq; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.etl_sync_runs_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

--
-- Name: etl_sync_runs_id_seq; Type: SEQUENCE OWNED BY; Schema: public; Owner: -
--

ALTER SEQUENCE public.etl_sync_runs_id_seq OWNED BY public.etl_sync_runs.id;

--
-- Name: feed_comentarios; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.feed_comentarios (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    post_id uuid NOT NULL,
    autor_id uuid NOT NULL,
    parent_id uuid,
    texto character varying(2000) NOT NULL,
    status character varying(16) DEFAULT 'pendente'::character varying NOT NULL,
    moderado_por uuid,
    moderado_em timestamp with time zone,
    motivo_rejeicao character varying(500),
    criado_em timestamp with time zone DEFAULT now() NOT NULL,
    excluido_em timestamp with time zone,
    CONSTRAINT ck_feed_comentario_status CHECK (((status)::text = ANY ((ARRAY['pendente'::character varying, 'aprovado'::character varying, 'rejeitado'::character varying])::text[])))
);

--
-- Name: feed_curtidas; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.feed_curtidas (
    post_id uuid NOT NULL,
    usuario_id uuid NOT NULL,
    criado_em timestamp with time zone DEFAULT now() NOT NULL
);

--
-- Name: feed_link_cache; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.feed_link_cache (
    url_hash character varying(64) NOT NULL,
    url text NOT NULL,
    dados jsonb NOT NULL,
    buscado_em timestamp with time zone DEFAULT now() NOT NULL
);

--
-- Name: feed_links; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.feed_links (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    post_id uuid NOT NULL,
    url text NOT NULL,
    titulo character varying(500),
    descricao text,
    imagem_url text,
    site_nome character varying(255),
    embed_tipo character varying(16),
    embed_id character varying(64),
    ordem integer DEFAULT 0 NOT NULL,
    CONSTRAINT ck_feed_link_embed CHECK (((embed_tipo IS NULL) OR ((embed_tipo)::text = ANY ((ARRAY['youtube'::character varying, 'vimeo'::character varying])::text[]))))
);

--
-- Name: feed_midias; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.feed_midias (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    post_id uuid NOT NULL,
    tipo character varying(16) NOT NULL,
    url text NOT NULL,
    storage_key character varying(200) NOT NULL,
    nome character varying(255) NOT NULL,
    mime character varying(127) NOT NULL,
    tamanho bigint NOT NULL,
    ordem integer DEFAULT 0 NOT NULL,
    criado_em timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_feed_midia_tipo CHECK (((tipo)::text = ANY ((ARRAY['imagem'::character varying, 'video'::character varying, 'arquivo'::character varying])::text[])))
);

--
-- Name: feed_noticias; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.feed_noticias (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    autor_id uuid NOT NULL,
    titulo character varying(255) NOT NULL,
    conteudo text NOT NULL,
    tags jsonb DEFAULT '[]'::jsonb,
    polo_id uuid,
    criado_em timestamp with time zone DEFAULT now()
);

--
-- Name: feed_posts; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.feed_posts (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    autor_id uuid,
    titulo character varying(255),
    conteudo text,
    legacy_table character varying(64),
    legacy_id bigint,
    synced_at timestamp with time zone DEFAULT now(),
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now()
);

--
-- Name: feed_publicacoes; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.feed_publicacoes (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    autor_id uuid NOT NULL,
    conteudo_html text DEFAULT ''::text NOT NULL,
    conteudo_texto text DEFAULT ''::text NOT NULL,
    publico_perfis text[],
    polo_id uuid,
    escola_id uuid,
    fixado boolean DEFAULT false NOT NULL,
    permite_comentarios boolean DEFAULT true NOT NULL,
    total_curtidas integer DEFAULT 0 NOT NULL,
    total_comentarios_aprovados integer DEFAULT 0 NOT NULL,
    editado boolean DEFAULT false NOT NULL,
    criado_em timestamp with time zone DEFAULT now() NOT NULL,
    atualizado_em timestamp with time zone DEFAULT now() NOT NULL,
    excluido_em timestamp with time zone
);

--
-- Name: gam_conquistas; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.gam_conquistas (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    codigo character varying(48) NOT NULL,
    nome character varying(120) NOT NULL,
    descricao character varying(255) NOT NULL,
    icone character varying(32) DEFAULT 'medal'::character varying NOT NULL,
    cor character varying(16) DEFAULT '#FFB800'::character varying NOT NULL,
    regra jsonb NOT NULL,
    xp_bonus integer DEFAULT 0 NOT NULL,
    ordem integer DEFAULT 0 NOT NULL,
    ativo boolean DEFAULT true NOT NULL,
    criado_em timestamp with time zone DEFAULT now() NOT NULL
);

--
-- Name: gam_conquistas_usuario; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.gam_conquistas_usuario (
    usuario_id uuid NOT NULL,
    conquista_id uuid NOT NULL,
    obtida_em timestamp with time zone DEFAULT now() NOT NULL
);

--
-- Name: gam_eventos_xp; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.gam_eventos_xp (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    usuario_id uuid NOT NULL,
    tipo character varying(32) NOT NULL,
    referencia_id character varying(64) NOT NULL,
    xp integer NOT NULL,
    curso_id uuid,
    descricao character varying(255),
    criado_em timestamp with time zone DEFAULT now() NOT NULL
);

--
-- Name: gam_streak; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.gam_streak (
    usuario_id uuid NOT NULL,
    atual integer DEFAULT 0 NOT NULL,
    recorde integer DEFAULT 0 NOT NULL,
    ultimo_dia date
);

--
-- Name: gateway_clientes; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.gateway_clientes (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    gateway character varying(32) NOT NULL,
    ambiente character varying(16) NOT NULL,
    polo_id uuid,
    customer_id character varying(128) NOT NULL,
    documento_fiscal character varying(18),
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now(),
    aluno_id uuid,
    CONSTRAINT ck_gateway_clientes_dono CHECK (((polo_id IS NULL) <> (aluno_id IS NULL)))
);

--
-- Name: gateways_config; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.gateways_config (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    gateway character varying(32) NOT NULL,
    ambiente character varying(16) NOT NULL,
    credenciais_cripto text,
    webhook_token_cripto text,
    ativo boolean DEFAULT false NOT NULL,
    padrao boolean DEFAULT false NOT NULL,
    atualizado_por uuid,
    ultimo_teste_em timestamp with time zone,
    ultimo_teste_ok boolean,
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now(),
    CONSTRAINT ck_gateways_ambiente CHECK (((ambiente)::text = ANY ((ARRAY['sandbox'::character varying, 'producao'::character varying])::text[]))),
    CONSTRAINT ck_gateways_gateway CHECK (((gateway)::text = ANY ((ARRAY['asaas'::character varying, 'pagbank'::character varying, 'mercadopago'::character varying, 'fake'::character varying])::text[])))
);

--
-- Name: historico_unificado; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.historico_unificado (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    aluno_id uuid NOT NULL,
    disciplina_id uuid,
    nota_final numeric(4,2),
    status character varying(16) DEFAULT 'cursando'::character varying,
    eh_extra_grade boolean DEFAULT false,
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now()
);

--
-- Name: instalacao_config; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.instalacao_config (
    id smallint DEFAULT 1 NOT NULL,
    versao integer NOT NULL,
    config jsonb NOT NULL,
    atualizado_em timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT instalacao_config_id_check CHECK ((id = 1)),
    CONSTRAINT instalacao_config_versao_check CHECK ((versao > 0))
);

--
-- Name: instalacao_config_historico; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.instalacao_config_historico (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    versao integer NOT NULL,
    config jsonb NOT NULL,
    origem character varying(32) DEFAULT 'console'::character varying NOT NULL,
    aplicada_em timestamp with time zone DEFAULT now() NOT NULL
);

--
-- Name: lembretes; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.lembretes (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    usuario_destino_id uuid,
    perfil_destino uuid,
    titulo character varying(255),
    mensagem text,
    exibir_de date,
    exibir_ate date,
    legacy_table character varying(64),
    legacy_id bigint,
    synced_at timestamp with time zone DEFAULT now(),
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now()
);

--
-- Name: licencas_alunos; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.licencas_alunos (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    aluno_id uuid NOT NULL,
    escola_id uuid,
    polo_id uuid,
    materia_id uuid,
    movimentacao_id uuid,
    status character varying(30) DEFAULT 'ativa'::character varying NOT NULL,
    ativada_em timestamp with time zone DEFAULT now(),
    expirada_em timestamp with time zone,
    cancelada_em timestamp with time zone,
    numero_licenca character varying(16)
);

--
-- Name: COLUMN licencas_alunos.numero_licenca; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.licencas_alunos.numero_licenca IS 'Código de acesso do aluno (login por licença)';

--
-- Name: licencas_atribuidas; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.licencas_atribuidas (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    disciplina_id uuid,
    polo_id uuid,
    escola_id uuid,
    aluno_id uuid,
    quantidade integer DEFAULT 0,
    atribuido_por uuid,
    atribuido_em timestamp with time zone,
    legacy_table character varying(64),
    legacy_id bigint,
    synced_at timestamp with time zone DEFAULT now(),
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now()
);

--
-- Name: licencas_estoque; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.licencas_estoque (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    polo_id uuid,
    escola_id uuid,
    materia_id uuid,
    quantidade_disponivel integer DEFAULT 0 NOT NULL,
    quantidade_vendida integer DEFAULT 0 NOT NULL,
    atualizado_em timestamp with time zone DEFAULT now(),
    CONSTRAINT licencas_estoque_check CHECK (((polo_id IS NOT NULL) OR (escola_id IS NOT NULL))),
    CONSTRAINT licencas_estoque_check1 CHECK (((polo_id IS NULL) <> (escola_id IS NULL))),
    CONSTRAINT licencas_estoque_quantidade_disponivel_check CHECK ((quantidade_disponivel >= 0)),
    CONSTRAINT licencas_estoque_quantidade_vendida_check CHECK ((quantidade_vendida >= 0))
);

--
-- Name: COLUMN licencas_estoque.materia_id; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.licencas_estoque.materia_id IS 'Disciplina do saldo; NULL = "Sem disciplina"';

--
-- Name: licencas_movimentacoes; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.licencas_movimentacoes (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tipo character varying(30) NOT NULL,
    polo_id uuid,
    escola_id uuid,
    aluno_id uuid,
    materia_id uuid,
    quantidade integer NOT NULL,
    valor_unitario numeric(10,2),
    status character varying(30) DEFAULT 'ativa'::character varying NOT NULL,
    actor_id uuid,
    observacao text,
    criado_em timestamp with time zone DEFAULT now(),
    CONSTRAINT licencas_movimentacoes_quantidade_check CHECK ((quantidade > 0))
);

--
-- Name: COLUMN licencas_movimentacoes.tipo; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.licencas_movimentacoes.tipo IS 'compra_fornecedor, distribuicao_polo_escola, distribuicao_polo_aluno, venda_aluno, devolucao_escola_polo, devolucao_aluno_escola, reingresso_churn, reclassificacao, liberacao_admin';

--
-- Name: login_tentativas; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.login_tentativas (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    usuario_id uuid,
    email character varying(255),
    ip character varying(64),
    sucesso boolean DEFAULT false,
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now()
);

--
-- Name: logs_auditoria; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.logs_auditoria (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    usuario_id uuid,
    acao character varying(64) NOT NULL,
    entidade character varying(64),
    entidade_id character varying(64),
    dados_antes jsonb,
    dados_depois jsonb,
    ip inet,
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now()
);

--
-- Name: matriculas_ead; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.matriculas_ead (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    aluno_id uuid NOT NULL,
    curso_id uuid,
    ativa_automaticamente boolean DEFAULT false,
    data_matricula timestamp with time zone,
    legacy_table character varying(64),
    legacy_id bigint,
    synced_at timestamp with time zone DEFAULT now(),
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now(),
    tipo character varying(12) DEFAULT 'regular'::character varying NOT NULL,
    origem character varying(12) DEFAULT 'legado'::character varying NOT NULL,
    status character varying(12) DEFAULT 'ativa'::character varying NOT NULL,
    turma_id uuid,
    observacao text,
    criado_por uuid,
    cancelada_em timestamp with time zone,
    cancelada_por uuid,
    motivo_cancelamento text,
    CONSTRAINT ck_matriculas_ead_origem CHECK (((origem)::text = ANY ((ARRAY['site'::character varying, 'manual'::character varying, 'legado'::character varying])::text[]))),
    CONSTRAINT ck_matriculas_ead_status CHECK (((status)::text = ANY ((ARRAY['ativa'::character varying, 'cancelada'::character varying])::text[]))),
    CONSTRAINT ck_matriculas_ead_tipo CHECK (((tipo)::text = ANY ((ARRAY['regular'::character varying, 'bolsista'::character varying])::text[])))
);

--
-- Name: mensagens; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.mensagens (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    conversa_id uuid NOT NULL,
    remetente_id uuid,
    texto text,
    lida_em timestamp with time zone,
    legacy_table character varying(64),
    legacy_id bigint,
    synced_at timestamp with time zone DEFAULT now(),
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now()
);

--
-- Name: notas; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.notas (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    aluno_id uuid NOT NULL,
    disciplina_id uuid,
    turma_id uuid,
    origem character varying(16) DEFAULT 'ava'::character varying,
    valor numeric(4,2),
    lancado_por uuid,
    lancado_em timestamp with time zone,
    legacy_table character varying(64),
    legacy_id bigint,
    synced_at timestamp with time zone DEFAULT now(),
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now()
);

--
-- Name: COLUMN notas.origem; Type: COMMENT; Schema: public; Owner: -
--

COMMENT ON COLUMN public.notas.origem IS 'manual, ava, prova (avaliação online) ou legado (ETL)';

--
-- Name: seq_nota_prestacao; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.seq_nota_prestacao
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

--
-- Name: notas_prestacao_contas; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.notas_prestacao_contas (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    numero character varying(32) DEFAULT ((('NPC-'::text || to_char(now(), 'YYYY'::text)) || '-'::text) || lpad((nextval('public.seq_nota_prestacao'::regclass))::text, 6, '0'::text)) NOT NULL,
    solicitacao_id uuid NOT NULL,
    polo_id uuid NOT NULL,
    escola_id uuid NOT NULL,
    valor_total numeric(12,2) DEFAULT 0 NOT NULL,
    vencimento date,
    status character varying(20) DEFAULT 'emitida'::character varying NOT NULL,
    emitida_por uuid,
    repasse_confirmado_por uuid,
    repasse_em timestamp with time zone,
    criado_em timestamp with time zone DEFAULT now(),
    CONSTRAINT notas_prestacao_contas_status_check CHECK (((status)::text = ANY ((ARRAY['emitida'::character varying, 'repasse_recebido'::character varying, 'cancelada'::character varying])::text[])))
);

--
-- Name: notificacoes; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.notificacoes (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    usuario_id uuid,
    titulo character varying(255),
    mensagem text,
    lida boolean DEFAULT false,
    legacy_table character varying(64),
    legacy_id bigint,
    synced_at timestamp with time zone DEFAULT now(),
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now(),
    destino_polo_id uuid,
    destino_escola_id uuid,
    link character varying(500),
    lida_em timestamp with time zone
);

--
-- Name: pagamentos; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.pagamentos (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    pedido_licenca_id uuid,
    compra_disciplina_ead_id uuid,
    gateway character varying(32) DEFAULT 'legado'::character varying,
    asaas_customer_id character varying(64),
    asaas_payment_id character varying(64),
    billing_type character varying(32),
    valor numeric(12,2),
    status character varying(32),
    boleto_url character varying(500),
    vencimento_em date,
    pago_em timestamp with time zone,
    legacy_table character varying(64),
    legacy_id bigint,
    synced_at timestamp with time zone DEFAULT now(),
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now(),
    pedido_id uuid,
    polo_id uuid,
    escola_id uuid,
    aluno_id uuid,
    ambiente character varying(16),
    gateway_customer_id character varying(128),
    gateway_payment_id character varying(128),
    linha_digitavel character varying(128),
    nosso_numero character varying(64),
    pix_copia_cola text,
    pix_qrcode_base64 text,
    invoice_url character varying(500),
    parcelas integer DEFAULT 1,
    valor_liquido numeric(12,2),
    descricao character varying(255),
    cancelado_em timestamp with time zone
);

--
-- Name: password_reset; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.password_reset (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    usuario_id uuid NOT NULL,
    token_hash character varying(255) NOT NULL,
    expira_em timestamp with time zone NOT NULL,
    usado_em timestamp with time zone,
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now()
);

--
-- Name: seq_pedido; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.seq_pedido
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

--
-- Name: pedidos; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.pedidos (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    numero character varying(32) DEFAULT ((('PED-'::text || to_char(now(), 'YYYY'::text)) || '-'::text) || lpad((nextval('public.seq_pedido'::regclass))::text, 6, '0'::text)) NOT NULL,
    tipo character varying(16) NOT NULL,
    polo_id uuid,
    escola_id uuid,
    solicitante_id uuid,
    status character varying(32) DEFAULT 'aguardando_pagamento'::character varying NOT NULL,
    valor_bruto numeric(12,2) DEFAULT 0 NOT NULL,
    desconto numeric(12,2) DEFAULT 0 NOT NULL,
    valor_total numeric(12,2) DEFAULT 0 NOT NULL,
    cupom_id uuid,
    fornecedor character varying(255),
    entrega_nome character varying(255),
    entrega_cep character varying(16),
    entrega_logradouro character varying(255),
    entrega_numero character varying(32),
    entrega_complemento character varying(255),
    entrega_bairro character varying(255),
    entrega_cidade character varying(255),
    entrega_uf character varying(2),
    entrega_telefone character varying(32),
    observacao text,
    pago_em timestamp with time zone,
    cancelado_em timestamp with time zone,
    motivo_cancelamento text,
    enviado_em timestamp with time zone,
    entregue_em timestamp with time zone,
    legacy_table character varying(64),
    legacy_id bigint,
    synced_at timestamp with time zone,
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now(),
    troca_motivo character varying(32),
    troca_descricao text,
    aluno_id uuid,
    licencas_creditadas_em timestamp with time zone,
    CONSTRAINT ck_pedidos_status CHECK (((status)::text = ANY ((ARRAY['aguardando_pagamento'::character varying, 'pago_aguardando_envio'::character varying, 'enviado'::character varying, 'entregue'::character varying, 'concluido'::character varying, 'cancelado'::character varying, 'troca_solicitada'::character varying, 'troca'::character varying])::text[]))),
    CONSTRAINT ck_pedidos_tipo CHECK (((tipo)::text = ANY ((ARRAY['livro'::character varying, 'licenca'::character varying, 'kit'::character varying, 'troca'::character varying, 'ead'::character varying, 'ead_livro'::character varying])::text[])))
);

--
-- Name: pedidos_itens; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.pedidos_itens (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    pedido_id uuid NOT NULL,
    produto_id uuid,
    disciplina_id uuid,
    descricao character varying(255),
    quantidade integer DEFAULT 1 NOT NULL,
    valor_unitario numeric(12,2) DEFAULT 0 NOT NULL,
    valor_total numeric(12,2) DEFAULT 0 NOT NULL,
    legacy_table character varying(64),
    legacy_id bigint,
    synced_at timestamp with time zone,
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now(),
    CONSTRAINT pedidos_itens_quantidade_check CHECK ((quantidade > 0))
);

--
-- Name: pedidos_status_historico; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.pedidos_status_historico (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    pedido_id uuid NOT NULL,
    status_de character varying(32),
    status_para character varying(32) NOT NULL,
    usuario_id uuid,
    origem character varying(32) DEFAULT 'usuario'::character varying NOT NULL,
    observacao text,
    criado_em timestamp with time zone DEFAULT now()
);

--
-- Name: pedidos_troca_itens; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.pedidos_troca_itens (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    pedido_id uuid NOT NULL,
    disciplina_devolver_id uuid NOT NULL,
    disciplina_receber_id uuid NOT NULL,
    quantidade integer NOT NULL,
    criado_em timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT ck_troca_disciplinas_distintas CHECK ((disciplina_devolver_id <> disciplina_receber_id)),
    CONSTRAINT pedidos_troca_itens_quantidade_check CHECK ((quantidade > 0))
);

--
-- Name: perfis; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.perfis (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    nome character varying(32) NOT NULL,
    descricao text,
    legacy_table character varying(64),
    legacy_id bigint,
    synced_at timestamp with time zone DEFAULT now(),
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now()
);

--
-- Name: permissoes; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.permissoes (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    chave character varying(64) NOT NULL,
    descricao text,
    legacy_table character varying(64),
    legacy_id bigint,
    synced_at timestamp with time zone DEFAULT now(),
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now()
);

--
-- Name: polos; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.polos (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    nome character varying(255) NOT NULL,
    cep character varying(16),
    logradouro character varying(255),
    numero character varying(32),
    bairro character varying(255),
    cidade character varying(255),
    uf character varying(2),
    complemento character varying(255),
    status character varying(16) DEFAULT 'ativo'::character varying,
    legacy_table character varying(64),
    legacy_id bigint,
    synced_at timestamp with time zone DEFAULT now(),
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now(),
    coordenador_usuario_id uuid,
    documento_fiscal character varying(18),
    razao_social character varying(255),
    email_financeiro character varying(255),
    telefone_financeiro character varying(32)
);

--
-- Name: presencas; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.presencas (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    aluno_id uuid NOT NULL,
    professor_disciplina_id uuid,
    numero_aula integer,
    data_aula date,
    presente boolean DEFAULT false,
    legacy_table character varying(64),
    legacy_id bigint,
    synced_at timestamp with time zone DEFAULT now(),
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now()
);

--
-- Name: produtos; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.produtos (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tipo character varying(16) NOT NULL,
    sku character varying(64) NOT NULL,
    nome character varying(255) NOT NULL,
    descricao text,
    disciplina_id uuid,
    preco numeric(12,2) DEFAULT 0 NOT NULL,
    peso_g integer,
    altura_cm numeric(6,1),
    largura_cm numeric(6,1),
    comprimento_cm numeric(6,1),
    ativo boolean DEFAULT true NOT NULL,
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now(),
    CONSTRAINT ck_produtos_tipo CHECK (((tipo)::text = ANY ((ARRAY['livro'::character varying, 'licenca'::character varying, 'kit'::character varying])::text[]))),
    CONSTRAINT produtos_peso_g_check CHECK (((peso_g IS NULL) OR (peso_g >= 0))),
    CONSTRAINT produtos_preco_check CHECK ((preco >= (0)::numeric))
);

--
-- Name: professor_disciplina_vinculos; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.professor_disciplina_vinculos (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    professor_id uuid NOT NULL,
    disciplina_id uuid NOT NULL,
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now()
);

--
-- Name: professor_disciplinas; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.professor_disciplinas (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    professor_id uuid,
    disciplina_id uuid,
    turma_id uuid,
    qtd_aulas_prevista integer,
    carga_horaria_total integer,
    conteudo_programatico text,
    legacy_table character varying(64),
    legacy_id bigint,
    synced_at timestamp with time zone DEFAULT now(),
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now(),
    ativo boolean DEFAULT true NOT NULL
);

--
-- Name: professor_lotacoes; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.professor_lotacoes (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    professor_id uuid NOT NULL,
    polo_id uuid NOT NULL,
    escola_id uuid,
    criado_por uuid,
    criado_em timestamp with time zone DEFAULT now() NOT NULL
);

--
-- Name: professor_materiais; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.professor_materiais (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    professor_disciplina_id uuid,
    arquivo_url character varying(500),
    data_aula date,
    descricao text,
    expira_em timestamp with time zone,
    legacy_table character varying(64),
    legacy_id bigint,
    synced_at timestamp with time zone DEFAULT now(),
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now(),
    arquivo_storage_key character varying(500),
    arquivo_nome character varying(255),
    arquivo_mime_type character varying(127),
    arquivo_tamanho_bytes bigint,
    aula_id uuid
);

--
-- Name: professores; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.professores (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    usuario_id uuid NOT NULL,
    polo_id uuid,
    escola_id uuid,
    chave_pix character varying(255),
    valor_hora_aula numeric(10,2),
    data_inicio_aulas timestamp with time zone,
    legacy_table character varying(64),
    legacy_id bigint,
    synced_at timestamp with time zone DEFAULT now(),
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now(),
    materias jsonb DEFAULT '[]'::jsonb NOT NULL,
    data_inicio date,
    quantidade_aulas integer DEFAULT 0 NOT NULL,
    horas_totais integer DEFAULT 0 NOT NULL,
    conteudo_programatico text,
    pix character varying(255),
    status character varying(20) DEFAULT 'ativo'::character varying NOT NULL,
    tipo character varying(8) DEFAULT 'polo'::character varying NOT NULL,
    CONSTRAINT ck_professores_tipo CHECK (((tipo)::text = ANY ((ARRAY['polo'::character varying, 'ead'::character varying])::text[])))
);

--
-- Name: refresh_tokens; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.refresh_tokens (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    usuario_id uuid NOT NULL,
    token_hash character varying(255) NOT NULL,
    expira_em timestamp with time zone NOT NULL,
    revogado_em timestamp with time zone,
    criado_por_ip inet,
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now()
);

--
-- Name: regras_pagamento; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.regras_pagamento (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    nome character varying(128) NOT NULL,
    aplica_tipo_pedido character varying(16),
    aplica_polo_id uuid,
    meios_permitidos text[] DEFAULT ARRAY['BOLETO'::text, 'PIX'::text] NOT NULL,
    gateway_preferido character varying(32),
    max_parcelas integer DEFAULT 1 NOT NULL,
    dias_vencimento integer DEFAULT 3 NOT NULL,
    multa_pct numeric(5,2) DEFAULT 0 NOT NULL,
    juros_mes_pct numeric(5,2) DEFAULT 0 NOT NULL,
    desconto_antecipado_pct numeric(5,2) DEFAULT 0 NOT NULL,
    valor_minimo numeric(12,2) DEFAULT 0 NOT NULL,
    prioridade integer DEFAULT 100 NOT NULL,
    ativo boolean DEFAULT true NOT NULL,
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now(),
    CONSTRAINT ck_regras_meios CHECK ((meios_permitidos <@ ARRAY['BOLETO'::text, 'PIX'::text, 'CREDIT_CARD'::text])),
    CONSTRAINT ck_regras_tipo CHECK (((aplica_tipo_pedido IS NULL) OR ((aplica_tipo_pedido)::text = ANY ((ARRAY['livro'::character varying, 'licenca'::character varying])::text[])))),
    CONSTRAINT regras_pagamento_dias_vencimento_check CHECK (((dias_vencimento >= 0) AND (dias_vencimento <= 90))),
    CONSTRAINT regras_pagamento_max_parcelas_check CHECK (((max_parcelas >= 1) AND (max_parcelas <= 24)))
);

--
-- Name: requisicoes_troca; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.requisicoes_troca (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    aluno_id uuid NOT NULL,
    tipo character varying(30) NOT NULL,
    polo_origem_id uuid,
    polo_destino_id uuid,
    modalidade_destino character varying(20),
    status character varying(20) DEFAULT 'pendente'::character varying NOT NULL,
    solicitado_por uuid,
    criado_em timestamp with time zone DEFAULT now()
);

--
-- Name: seq_matricula_aluno; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.seq_matricula_aluno
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

--
-- Name: seq_solicitacao_unidade; Type: SEQUENCE; Schema: public; Owner: -
--

CREATE SEQUENCE public.seq_solicitacao_unidade
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1;

--
-- Name: solicitacoes_transferencia; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.solicitacoes_transferencia (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    aluno_id uuid,
    tipo character varying(32) NOT NULL,
    polo_origem_id uuid,
    polo_destino_id uuid,
    solicitado_por uuid,
    status character varying(16) DEFAULT 'pendente'::character varying,
    resolvido_em timestamp with time zone,
    legacy_table character varying(64),
    legacy_id bigint,
    synced_at timestamp with time zone DEFAULT now(),
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now(),
    modalidade_origem character varying(16),
    modalidade_destino character varying(16),
    escola_origem_id uuid,
    escola_destino_id uuid,
    observacao text,
    motivo_rejeicao text,
    resolvido_por uuid
);

--
-- Name: solicitacoes_unidade; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.solicitacoes_unidade (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    numero character varying(32) DEFAULT ((('SOL-'::text || to_char(now(), 'YYYY'::text)) || '-'::text) || lpad((nextval('public.seq_solicitacao_unidade'::regclass))::text, 6, '0'::text)) NOT NULL,
    escola_id uuid NOT NULL,
    polo_id uuid NOT NULL,
    solicitante_id uuid,
    status character varying(20) DEFAULT 'pendente'::character varying NOT NULL,
    observacao text,
    motivo_recusa text,
    resolvido_por uuid,
    resolvido_em timestamp with time zone,
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now(),
    CONSTRAINT solicitacoes_unidade_status_check CHECK (((status)::text = ANY ((ARRAY['pendente'::character varying, 'atendida'::character varying, 'atendida_parcial'::character varying, 'recusada'::character varying])::text[])))
);

--
-- Name: solicitacoes_unidade_itens; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.solicitacoes_unidade_itens (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    solicitacao_id uuid NOT NULL,
    disciplina_id uuid NOT NULL,
    quantidade integer NOT NULL,
    quantidade_atendida integer DEFAULT 0 NOT NULL,
    valor_unitario numeric(12,2) DEFAULT 0 NOT NULL,
    CONSTRAINT solicitacoes_unidade_itens_quantidade_atendida_check CHECK ((quantidade_atendida >= 0)),
    CONSTRAINT solicitacoes_unidade_itens_quantidade_check CHECK ((quantidade > 0))
);

--
-- Name: treinamentos; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.treinamentos (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    titulo character varying(255) NOT NULL,
    descricao text,
    url_conteudo text,
    carga_horaria integer,
    criado_em timestamp with time zone DEFAULT now()
);

--
-- Name: treinamentos_inscricoes; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.treinamentos_inscricoes (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    treinamento_id uuid NOT NULL,
    professor_id uuid NOT NULL,
    status character varying(20) DEFAULT 'inscrito'::character varying NOT NULL,
    concluido_em timestamp with time zone,
    criado_em timestamp with time zone DEFAULT now()
);

--
-- Name: turma_alunos; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.turma_alunos (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    turma_id uuid NOT NULL,
    aluno_id uuid NOT NULL,
    data_matricula timestamp with time zone,
    status character varying(16) DEFAULT 'ativo'::character varying,
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now()
);

--
-- Name: turmas; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.turmas (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    curso_id uuid,
    polo_id uuid,
    nome character varying(255) NOT NULL,
    data_inicio date,
    data_fim date,
    legacy_table character varying(64),
    legacy_id bigint,
    synced_at timestamp with time zone DEFAULT now(),
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now(),
    escola_id uuid,
    concluida_em timestamp with time zone,
    concluida_por uuid,
    codigo character varying(30),
    modalidade character varying(12) DEFAULT 'presencial'::character varying NOT NULL,
    turno character varying(10),
    horario_inicio time without time zone,
    horario_fim time without time zone,
    vagas integer,
    local_aulas text,
    responsavel_id uuid,
    cancelada_em timestamp with time zone,
    cancelada_por uuid,
    motivo_cancelamento text,
    CONSTRAINT ck_turmas_horario CHECK (((horario_inicio IS NULL) OR (horario_fim IS NULL) OR (horario_fim > horario_inicio))),
    CONSTRAINT ck_turmas_modalidade CHECK (((modalidade)::text = ANY ((ARRAY['presencial'::character varying, 'ead'::character varying])::text[]))),
    CONSTRAINT ck_turmas_turno CHECK (((turno IS NULL) OR ((turno)::text = ANY ((ARRAY['manha'::character varying, 'tarde'::character varying, 'noite'::character varying, 'integral'::character varying])::text[])))),
    CONSTRAINT ck_turmas_vagas CHECK (((vagas IS NULL) OR (vagas > 0)))
);

--
-- Name: usuario_permissoes; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.usuario_permissoes (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    usuario_id uuid NOT NULL,
    permissao_id uuid NOT NULL,
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now()
);

--
-- Name: usuarios; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.usuarios (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    nome character varying(255) DEFAULT ''::character varying NOT NULL,
    sobrenome character varying(255) DEFAULT ''::character varying,
    email character varying(255),
    cpf character varying(20),
    senha_hash character varying(255),
    senha_algoritmo character varying(16) DEFAULT 'legacy_bcrypt'::character varying,
    telefone character varying(64),
    celular character varying(64),
    foto_url character varying(500),
    perfil_id uuid,
    polo_id uuid,
    escola_id uuid,
    status character varying(16) DEFAULT 'ativo'::character varying,
    ultimo_login_em timestamp with time zone,
    legacy_table character varying(64),
    legacy_id bigint,
    synced_at timestamp with time zone DEFAULT now(),
    criado_em timestamp with time zone DEFAULT now(),
    atualizado_em timestamp with time zone DEFAULT now(),
    cep character varying(16),
    logradouro character varying(255),
    numero character varying(32),
    complemento character varying(255),
    bairro character varying(255),
    cidade character varying(255),
    uf character varying(2),
    data_nascimento date,
    rg character varying(20),
    rg_orgao_emissor character varying(20),
    rg_uf character(2),
    sexo character varying(20),
    estado_civil character varying(20),
    naturalidade_cidade character varying(120),
    naturalidade_uf character(2),
    nacionalidade character varying(60) DEFAULT 'brasileira'::character varying,
    contato_emergencia_nome character varying(255),
    contato_emergencia_parentesco character varying(60),
    contato_emergencia_telefone character varying(20),
    inativado_em timestamp with time zone,
    inativado_por uuid,
    motivo_inativacao text
);

--
-- Name: webhook_eventos; Type: TABLE; Schema: public; Owner: -
--

CREATE TABLE public.webhook_eventos (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    gateway character varying(32) NOT NULL,
    ambiente character varying(16) NOT NULL,
    evento_id character varying(128) NOT NULL,
    tipo_evento character varying(64),
    gateway_payment_id character varying(128),
    payload jsonb NOT NULL,
    status character varying(16) DEFAULT 'recebido'::character varying NOT NULL,
    tentativas integer DEFAULT 0 NOT NULL,
    erro text,
    recebido_em timestamp with time zone DEFAULT now(),
    processado_em timestamp with time zone,
    CONSTRAINT ck_webhook_status CHECK (((status)::text = ANY ((ARRAY['recebido'::character varying, 'processado'::character varying, 'erro'::character varying, 'ignorado'::character varying])::text[])))
);

--
-- Name: etl_erros id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.etl_erros ALTER COLUMN id SET DEFAULT nextval('public.etl_erros_id_seq'::regclass);

--
-- Name: etl_sync_runs id; Type: DEFAULT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.etl_sync_runs ALTER COLUMN id SET DEFAULT nextval('public.etl_sync_runs_id_seq'::regclass);

--
-- Name: alunos_desistentes alunos_desistentes_legacy_table_legacy_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.alunos_desistentes
    ADD CONSTRAINT alunos_desistentes_legacy_table_legacy_id_key UNIQUE (legacy_table, legacy_id);

--
-- Name: alunos_desistentes alunos_desistentes_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.alunos_desistentes
    ADD CONSTRAINT alunos_desistentes_pkey PRIMARY KEY (id);

--
-- Name: alunos alunos_legacy_table_legacy_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.alunos
    ADD CONSTRAINT alunos_legacy_table_legacy_id_key UNIQUE (legacy_table, legacy_id);

--
-- Name: alunos alunos_numero_matricula_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.alunos
    ADD CONSTRAINT alunos_numero_matricula_key UNIQUE (numero_matricula);

--
-- Name: alunos alunos_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.alunos
    ADD CONSTRAINT alunos_pkey PRIMARY KEY (id);

--
-- Name: alunos alunos_usuario_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.alunos
    ADD CONSTRAINT alunos_usuario_id_key UNIQUE (usuario_id);

--
-- Name: anexos_aula anexos_aula_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.anexos_aula
    ADD CONSTRAINT anexos_aula_pkey PRIMARY KEY (id);

--
-- Name: atas_aula atas_aula_legacy_table_legacy_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.atas_aula
    ADD CONSTRAINT atas_aula_legacy_table_legacy_id_key UNIQUE (legacy_table, legacy_id);

--
-- Name: atas_aula atas_aula_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.atas_aula
    ADD CONSTRAINT atas_aula_pkey PRIMARY KEY (id);

--
-- Name: atas atas_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.atas
    ADD CONSTRAINT atas_pkey PRIMARY KEY (id);

--
-- Name: aulas_ministradas aulas_ministradas_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.aulas_ministradas
    ADD CONSTRAINT aulas_ministradas_pkey PRIMARY KEY (id);

--
-- Name: aulas aulas_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.aulas
    ADD CONSTRAINT aulas_pkey PRIMARY KEY (id);

--
-- Name: aulas_previstas aulas_previstas_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.aulas_previstas
    ADD CONSTRAINT aulas_previstas_pkey PRIMARY KEY (id);

--
-- Name: ava_anotacoes ava_anotacoes_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ava_anotacoes
    ADD CONSTRAINT ava_anotacoes_pkey PRIMARY KEY (id);

--
-- Name: ava_aula_avaliacoes ava_aula_avaliacoes_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ava_aula_avaliacoes
    ADD CONSTRAINT ava_aula_avaliacoes_pkey PRIMARY KEY (usuario_id, aula_id);

--
-- Name: ava_aula_itens ava_aula_itens_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ava_aula_itens
    ADD CONSTRAINT ava_aula_itens_pkey PRIMARY KEY (id);

--
-- Name: ava_aulas ava_aulas_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ava_aulas
    ADD CONSTRAINT ava_aulas_pkey PRIMARY KEY (id);

--
-- Name: ava_capitulos ava_capitulos_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ava_capitulos
    ADD CONSTRAINT ava_capitulos_pkey PRIMARY KEY (id);

--
-- Name: ava_disciplina_config ava_disciplina_config_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ava_disciplina_config
    ADD CONSTRAINT ava_disciplina_config_pkey PRIMARY KEY (disciplina_id);

--
-- Name: ava_progresso ava_progresso_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ava_progresso
    ADD CONSTRAINT ava_progresso_pkey PRIMARY KEY (id);

--
-- Name: ava_treinamento_conclusoes ava_treinamento_conclusoes_codigo_validacao_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ava_treinamento_conclusoes
    ADD CONSTRAINT ava_treinamento_conclusoes_codigo_validacao_key UNIQUE (codigo_validacao);

--
-- Name: ava_treinamento_conclusoes ava_treinamento_conclusoes_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ava_treinamento_conclusoes
    ADD CONSTRAINT ava_treinamento_conclusoes_pkey PRIMARY KEY (id);

--
-- Name: ava_treinamento_unidades ava_treinamento_unidades_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ava_treinamento_unidades
    ADD CONSTRAINT ava_treinamento_unidades_pkey PRIMARY KEY (id);

--
-- Name: ava_treinamentos ava_treinamentos_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ava_treinamentos
    ADD CONSTRAINT ava_treinamentos_pkey PRIMARY KEY (id);

--
-- Name: avaliacao_alternativas avaliacao_alternativas_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.avaliacao_alternativas
    ADD CONSTRAINT avaliacao_alternativas_pkey PRIMARY KEY (id);

--
-- Name: avaliacao_questoes avaliacao_questoes_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.avaliacao_questoes
    ADD CONSTRAINT avaliacao_questoes_pkey PRIMARY KEY (id);

--
-- Name: avaliacao_tentativas avaliacao_tentativas_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.avaliacao_tentativas
    ADD CONSTRAINT avaliacao_tentativas_pkey PRIMARY KEY (id);

--
-- Name: avaliacoes avaliacoes_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.avaliacoes
    ADD CONSTRAINT avaliacoes_pkey PRIMARY KEY (id);

--
-- Name: avisos_liberacao_ead avisos_liberacao_ead_legacy_table_legacy_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.avisos_liberacao_ead
    ADD CONSTRAINT avisos_liberacao_ead_legacy_table_legacy_id_key UNIQUE (legacy_table, legacy_id);

--
-- Name: avisos_liberacao_ead avisos_liberacao_ead_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.avisos_liberacao_ead
    ADD CONSTRAINT avisos_liberacao_ead_pkey PRIMARY KEY (id);

--
-- Name: avisos_popup_midias avisos_popup_midias_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.avisos_popup_midias
    ADD CONSTRAINT avisos_popup_midias_pkey PRIMARY KEY (id);

--
-- Name: avisos_popup avisos_popup_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.avisos_popup
    ADD CONSTRAINT avisos_popup_pkey PRIMARY KEY (id);

--
-- Name: avisos_popup_usuarios avisos_popup_usuarios_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.avisos_popup_usuarios
    ADD CONSTRAINT avisos_popup_usuarios_pkey PRIMARY KEY (aviso_id, usuario_id);

--
-- Name: avisos_popup_visualizacoes avisos_popup_visualizacoes_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.avisos_popup_visualizacoes
    ADD CONSTRAINT avisos_popup_visualizacoes_pkey PRIMARY KEY (aviso_id, usuario_id);

--
-- Name: calendario_ead calendario_ead_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.calendario_ead
    ADD CONSTRAINT calendario_ead_pkey PRIMARY KEY (id);

--
-- Name: calendarios_academicos calendarios_academicos_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.calendarios_academicos
    ADD CONSTRAINT calendarios_academicos_pkey PRIMARY KEY (id);

--
-- Name: certificados certificados_legacy_table_legacy_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.certificados
    ADD CONSTRAINT certificados_legacy_table_legacy_id_key UNIQUE (legacy_table, legacy_id);

--
-- Name: certificados certificados_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.certificados
    ADD CONSTRAINT certificados_pkey PRIMARY KEY (id);

--
-- Name: chat_conversas chat_conversas_chave_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.chat_conversas
    ADD CONSTRAINT chat_conversas_chave_key UNIQUE (chave);

--
-- Name: chat_conversas chat_conversas_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.chat_conversas
    ADD CONSTRAINT chat_conversas_pkey PRIMARY KEY (id);

--
-- Name: chat_membros chat_membros_conversa_id_usuario_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.chat_membros
    ADD CONSTRAINT chat_membros_conversa_id_usuario_id_key UNIQUE (conversa_id, usuario_id);

--
-- Name: chat_membros chat_membros_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.chat_membros
    ADD CONSTRAINT chat_membros_pkey PRIMARY KEY (id);

--
-- Name: chat_mensagens_historico chat_mensagens_historico_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.chat_mensagens_historico
    ADD CONSTRAINT chat_mensagens_historico_pkey PRIMARY KEY (id);

--
-- Name: chat_mensagens chat_mensagens_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.chat_mensagens
    ADD CONSTRAINT chat_mensagens_pkey PRIMARY KEY (id);

--
-- Name: notificacoes ck_notificacoes_destino; Type: CHECK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE public.notificacoes
    ADD CONSTRAINT ck_notificacoes_destino CHECK (((usuario_id IS NOT NULL) OR (destino_polo_id IS NOT NULL) OR (destino_escola_id IS NOT NULL))) NOT VALID;

--
-- Name: compras_disciplina_ead compras_disciplina_ead_legacy_table_legacy_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.compras_disciplina_ead
    ADD CONSTRAINT compras_disciplina_ead_legacy_table_legacy_id_key UNIQUE (legacy_table, legacy_id);

--
-- Name: compras_disciplina_ead compras_disciplina_ead_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.compras_disciplina_ead
    ADD CONSTRAINT compras_disciplina_ead_pkey PRIMARY KEY (id);

--
-- Name: config_ranking_polos config_ranking_polos_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.config_ranking_polos
    ADD CONSTRAINT config_ranking_polos_pkey PRIMARY KEY (id);

--
-- Name: configuracoes configuracoes_chave_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.configuracoes
    ADD CONSTRAINT configuracoes_chave_key UNIQUE (chave);

--
-- Name: configuracoes configuracoes_legacy_table_legacy_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.configuracoes
    ADD CONSTRAINT configuracoes_legacy_table_legacy_id_key UNIQUE (legacy_table, legacy_id);

--
-- Name: configuracoes configuracoes_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.configuracoes
    ADD CONSTRAINT configuracoes_pkey PRIMARY KEY (id);

--
-- Name: conteudo_progresso conteudo_progresso_aluno_id_conteudo_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.conteudo_progresso
    ADD CONSTRAINT conteudo_progresso_aluno_id_conteudo_id_key UNIQUE (aluno_id, conteudo_id);

--
-- Name: conteudo_progresso conteudo_progresso_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.conteudo_progresso
    ADD CONSTRAINT conteudo_progresso_pkey PRIMARY KEY (id);

--
-- Name: conversa_membros conversa_membros_conversa_id_usuario_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.conversa_membros
    ADD CONSTRAINT conversa_membros_conversa_id_usuario_id_key UNIQUE (conversa_id, usuario_id);

--
-- Name: conversa_membros conversa_membros_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.conversa_membros
    ADD CONSTRAINT conversa_membros_pkey PRIMARY KEY (id);

--
-- Name: conversas conversas_legacy_table_legacy_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.conversas
    ADD CONSTRAINT conversas_legacy_table_legacy_id_key UNIQUE (legacy_table, legacy_id);

--
-- Name: conversas conversas_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.conversas
    ADD CONSTRAINT conversas_pkey PRIMARY KEY (id);

--
-- Name: cupons cupons_codigo_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.cupons
    ADD CONSTRAINT cupons_codigo_key UNIQUE (codigo);

--
-- Name: cupons cupons_legacy_table_legacy_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.cupons
    ADD CONSTRAINT cupons_legacy_table_legacy_id_key UNIQUE (legacy_table, legacy_id);

--
-- Name: cupons cupons_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.cupons
    ADD CONSTRAINT cupons_pkey PRIMARY KEY (id);

--
-- Name: cursos cursos_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.cursos
    ADD CONSTRAINT cursos_pkey PRIMARY KEY (id);

--
-- Name: disciplina_conteudos disciplina_conteudos_legacy_table_legacy_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.disciplina_conteudos
    ADD CONSTRAINT disciplina_conteudos_legacy_table_legacy_id_key UNIQUE (legacy_table, legacy_id);

--
-- Name: disciplina_conteudos disciplina_conteudos_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.disciplina_conteudos
    ADD CONSTRAINT disciplina_conteudos_pkey PRIMARY KEY (id);

--
-- Name: disciplinas disciplinas_legacy_table_legacy_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.disciplinas
    ADD CONSTRAINT disciplinas_legacy_table_legacy_id_key UNIQUE (legacy_table, legacy_id);

--
-- Name: disciplinas disciplinas_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.disciplinas
    ADD CONSTRAINT disciplinas_pkey PRIMARY KEY (id);

--
-- Name: envios envios_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.envios
    ADD CONSTRAINT envios_pkey PRIMARY KEY (id);

--
-- Name: escolas escolas_legacy_table_legacy_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.escolas
    ADD CONSTRAINT escolas_legacy_table_legacy_id_key UNIQUE (legacy_table, legacy_id);

--
-- Name: escolas escolas_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.escolas
    ADD CONSTRAINT escolas_pkey PRIMARY KEY (id);

--
-- Name: estagio_arquivos_base estagio_arquivos_base_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.estagio_arquivos_base
    ADD CONSTRAINT estagio_arquivos_base_pkey PRIMARY KEY (chave);

--
-- Name: estagio_arquivos estagio_arquivos_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.estagio_arquivos
    ADD CONSTRAINT estagio_arquivos_pkey PRIMARY KEY (id);

--
-- Name: estagio_config estagio_config_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.estagio_config
    ADD CONSTRAINT estagio_config_pkey PRIMARY KEY (id);

--
-- Name: estagio_eventos estagio_eventos_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.estagio_eventos
    ADD CONSTRAINT estagio_eventos_pkey PRIMARY KEY (id);

--
-- Name: estagio_submissoes estagio_submissoes_codigo_comprovante_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.estagio_submissoes
    ADD CONSTRAINT estagio_submissoes_codigo_comprovante_key UNIQUE (codigo_comprovante);

--
-- Name: estagio_submissoes estagio_submissoes_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.estagio_submissoes
    ADD CONSTRAINT estagio_submissoes_pkey PRIMARY KEY (id);

--
-- Name: estoque_livros estoque_livros_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.estoque_livros
    ADD CONSTRAINT estoque_livros_pkey PRIMARY KEY (disciplina_id);

--
-- Name: estoque_movimentacoes estoque_movimentacoes_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.estoque_movimentacoes
    ADD CONSTRAINT estoque_movimentacoes_pkey PRIMARY KEY (id);

--
-- Name: etl_erros etl_erros_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.etl_erros
    ADD CONSTRAINT etl_erros_pkey PRIMARY KEY (id);

--
-- Name: etl_sync_runs etl_sync_runs_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.etl_sync_runs
    ADD CONSTRAINT etl_sync_runs_pkey PRIMARY KEY (id);

--
-- Name: feed_comentarios feed_comentarios_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.feed_comentarios
    ADD CONSTRAINT feed_comentarios_pkey PRIMARY KEY (id);

--
-- Name: feed_curtidas feed_curtidas_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.feed_curtidas
    ADD CONSTRAINT feed_curtidas_pkey PRIMARY KEY (post_id, usuario_id);

--
-- Name: feed_link_cache feed_link_cache_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.feed_link_cache
    ADD CONSTRAINT feed_link_cache_pkey PRIMARY KEY (url_hash);

--
-- Name: feed_links feed_links_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.feed_links
    ADD CONSTRAINT feed_links_pkey PRIMARY KEY (id);

--
-- Name: feed_midias feed_midias_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.feed_midias
    ADD CONSTRAINT feed_midias_pkey PRIMARY KEY (id);

--
-- Name: feed_noticias feed_noticias_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.feed_noticias
    ADD CONSTRAINT feed_noticias_pkey PRIMARY KEY (id);

--
-- Name: feed_posts feed_posts_legacy_table_legacy_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.feed_posts
    ADD CONSTRAINT feed_posts_legacy_table_legacy_id_key UNIQUE (legacy_table, legacy_id);

--
-- Name: feed_posts feed_posts_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.feed_posts
    ADD CONSTRAINT feed_posts_pkey PRIMARY KEY (id);

--
-- Name: feed_publicacoes feed_publicacoes_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.feed_publicacoes
    ADD CONSTRAINT feed_publicacoes_pkey PRIMARY KEY (id);

--
-- Name: gam_conquistas gam_conquistas_codigo_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.gam_conquistas
    ADD CONSTRAINT gam_conquistas_codigo_key UNIQUE (codigo);

--
-- Name: gam_conquistas gam_conquistas_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.gam_conquistas
    ADD CONSTRAINT gam_conquistas_pkey PRIMARY KEY (id);

--
-- Name: gam_conquistas_usuario gam_conquistas_usuario_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.gam_conquistas_usuario
    ADD CONSTRAINT gam_conquistas_usuario_pkey PRIMARY KEY (usuario_id, conquista_id);

--
-- Name: gam_eventos_xp gam_eventos_xp_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.gam_eventos_xp
    ADD CONSTRAINT gam_eventos_xp_pkey PRIMARY KEY (id);

--
-- Name: gam_streak gam_streak_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.gam_streak
    ADD CONSTRAINT gam_streak_pkey PRIMARY KEY (usuario_id);

--
-- Name: gateway_clientes gateway_clientes_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.gateway_clientes
    ADD CONSTRAINT gateway_clientes_pkey PRIMARY KEY (id);

--
-- Name: gateways_config gateways_config_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.gateways_config
    ADD CONSTRAINT gateways_config_pkey PRIMARY KEY (id);

--
-- Name: historico_unificado historico_unificado_aluno_id_disciplina_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.historico_unificado
    ADD CONSTRAINT historico_unificado_aluno_id_disciplina_id_key UNIQUE (aluno_id, disciplina_id);

--
-- Name: historico_unificado historico_unificado_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.historico_unificado
    ADD CONSTRAINT historico_unificado_pkey PRIMARY KEY (id);

--
-- Name: instalacao_config_historico instalacao_config_historico_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.instalacao_config_historico
    ADD CONSTRAINT instalacao_config_historico_pkey PRIMARY KEY (id);

--
-- Name: instalacao_config instalacao_config_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.instalacao_config
    ADD CONSTRAINT instalacao_config_pkey PRIMARY KEY (id);

--
-- Name: lembretes lembretes_legacy_table_legacy_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.lembretes
    ADD CONSTRAINT lembretes_legacy_table_legacy_id_key UNIQUE (legacy_table, legacy_id);

--
-- Name: lembretes lembretes_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.lembretes
    ADD CONSTRAINT lembretes_pkey PRIMARY KEY (id);

--
-- Name: licencas_alunos licencas_alunos_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.licencas_alunos
    ADD CONSTRAINT licencas_alunos_pkey PRIMARY KEY (id);

--
-- Name: licencas_atribuidas licencas_atribuidas_legacy_table_legacy_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.licencas_atribuidas
    ADD CONSTRAINT licencas_atribuidas_legacy_table_legacy_id_key UNIQUE (legacy_table, legacy_id);

--
-- Name: licencas_atribuidas licencas_atribuidas_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.licencas_atribuidas
    ADD CONSTRAINT licencas_atribuidas_pkey PRIMARY KEY (id);

--
-- Name: licencas_estoque licencas_estoque_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.licencas_estoque
    ADD CONSTRAINT licencas_estoque_pkey PRIMARY KEY (id);

--
-- Name: licencas_movimentacoes licencas_movimentacoes_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.licencas_movimentacoes
    ADD CONSTRAINT licencas_movimentacoes_pkey PRIMARY KEY (id);

--
-- Name: login_tentativas login_tentativas_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.login_tentativas
    ADD CONSTRAINT login_tentativas_pkey PRIMARY KEY (id);

--
-- Name: logs_auditoria logs_auditoria_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.logs_auditoria
    ADD CONSTRAINT logs_auditoria_pkey PRIMARY KEY (id);

--
-- Name: matriculas_ead matriculas_ead_legacy_table_legacy_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.matriculas_ead
    ADD CONSTRAINT matriculas_ead_legacy_table_legacy_id_key UNIQUE (legacy_table, legacy_id);

--
-- Name: matriculas_ead matriculas_ead_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.matriculas_ead
    ADD CONSTRAINT matriculas_ead_pkey PRIMARY KEY (id);

--
-- Name: mensagens mensagens_legacy_table_legacy_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.mensagens
    ADD CONSTRAINT mensagens_legacy_table_legacy_id_key UNIQUE (legacy_table, legacy_id);

--
-- Name: mensagens mensagens_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.mensagens
    ADD CONSTRAINT mensagens_pkey PRIMARY KEY (id);

--
-- Name: notas notas_legacy_table_legacy_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notas
    ADD CONSTRAINT notas_legacy_table_legacy_id_key UNIQUE (legacy_table, legacy_id);

--
-- Name: notas notas_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notas
    ADD CONSTRAINT notas_pkey PRIMARY KEY (id);

--
-- Name: notas_prestacao_contas notas_prestacao_contas_numero_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notas_prestacao_contas
    ADD CONSTRAINT notas_prestacao_contas_numero_key UNIQUE (numero);

--
-- Name: notas_prestacao_contas notas_prestacao_contas_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notas_prestacao_contas
    ADD CONSTRAINT notas_prestacao_contas_pkey PRIMARY KEY (id);

--
-- Name: notificacoes notificacoes_legacy_table_legacy_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notificacoes
    ADD CONSTRAINT notificacoes_legacy_table_legacy_id_key UNIQUE (legacy_table, legacy_id);

--
-- Name: notificacoes notificacoes_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notificacoes
    ADD CONSTRAINT notificacoes_pkey PRIMARY KEY (id);

--
-- Name: pagamentos pagamentos_legacy_table_legacy_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.pagamentos
    ADD CONSTRAINT pagamentos_legacy_table_legacy_id_key UNIQUE (legacy_table, legacy_id);

--
-- Name: pagamentos pagamentos_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.pagamentos
    ADD CONSTRAINT pagamentos_pkey PRIMARY KEY (id);

--
-- Name: password_reset password_reset_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.password_reset
    ADD CONSTRAINT password_reset_pkey PRIMARY KEY (id);

--
-- Name: pedidos_itens pedidos_itens_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.pedidos_itens
    ADD CONSTRAINT pedidos_itens_pkey PRIMARY KEY (id);

--
-- Name: pedidos pedidos_numero_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.pedidos
    ADD CONSTRAINT pedidos_numero_key UNIQUE (numero);

--
-- Name: pedidos pedidos_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.pedidos
    ADD CONSTRAINT pedidos_pkey PRIMARY KEY (id);

--
-- Name: pedidos_status_historico pedidos_status_historico_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.pedidos_status_historico
    ADD CONSTRAINT pedidos_status_historico_pkey PRIMARY KEY (id);

--
-- Name: pedidos_troca_itens pedidos_troca_itens_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.pedidos_troca_itens
    ADD CONSTRAINT pedidos_troca_itens_pkey PRIMARY KEY (id);

--
-- Name: perfis perfis_legacy_table_legacy_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.perfis
    ADD CONSTRAINT perfis_legacy_table_legacy_id_key UNIQUE (legacy_table, legacy_id);

--
-- Name: perfis perfis_nome_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.perfis
    ADD CONSTRAINT perfis_nome_key UNIQUE (nome);

--
-- Name: perfis perfis_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.perfis
    ADD CONSTRAINT perfis_pkey PRIMARY KEY (id);

--
-- Name: permissoes permissoes_chave_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.permissoes
    ADD CONSTRAINT permissoes_chave_key UNIQUE (chave);

--
-- Name: permissoes permissoes_legacy_table_legacy_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.permissoes
    ADD CONSTRAINT permissoes_legacy_table_legacy_id_key UNIQUE (legacy_table, legacy_id);

--
-- Name: permissoes permissoes_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.permissoes
    ADD CONSTRAINT permissoes_pkey PRIMARY KEY (id);

--
-- Name: polos polos_legacy_table_legacy_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.polos
    ADD CONSTRAINT polos_legacy_table_legacy_id_key UNIQUE (legacy_table, legacy_id);

--
-- Name: polos polos_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.polos
    ADD CONSTRAINT polos_pkey PRIMARY KEY (id);

--
-- Name: presencas presencas_legacy_table_legacy_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.presencas
    ADD CONSTRAINT presencas_legacy_table_legacy_id_key UNIQUE (legacy_table, legacy_id);

--
-- Name: presencas presencas_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.presencas
    ADD CONSTRAINT presencas_pkey PRIMARY KEY (id);

--
-- Name: produtos produtos_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.produtos
    ADD CONSTRAINT produtos_pkey PRIMARY KEY (id);

--
-- Name: produtos produtos_sku_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.produtos
    ADD CONSTRAINT produtos_sku_key UNIQUE (sku);

--
-- Name: professor_disciplina_vinculos professor_disciplina_vinculos_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.professor_disciplina_vinculos
    ADD CONSTRAINT professor_disciplina_vinculos_pkey PRIMARY KEY (id);

--
-- Name: professor_disciplina_vinculos professor_disciplina_vinculos_professor_id_disciplina_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.professor_disciplina_vinculos
    ADD CONSTRAINT professor_disciplina_vinculos_professor_id_disciplina_id_key UNIQUE (professor_id, disciplina_id);

--
-- Name: professor_disciplinas professor_disciplinas_legacy_table_legacy_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.professor_disciplinas
    ADD CONSTRAINT professor_disciplinas_legacy_table_legacy_id_key UNIQUE (legacy_table, legacy_id);

--
-- Name: professor_disciplinas professor_disciplinas_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.professor_disciplinas
    ADD CONSTRAINT professor_disciplinas_pkey PRIMARY KEY (id);

--
-- Name: professor_lotacoes professor_lotacoes_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.professor_lotacoes
    ADD CONSTRAINT professor_lotacoes_pkey PRIMARY KEY (id);

--
-- Name: professor_materiais professor_materiais_legacy_table_legacy_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.professor_materiais
    ADD CONSTRAINT professor_materiais_legacy_table_legacy_id_key UNIQUE (legacy_table, legacy_id);

--
-- Name: professor_materiais professor_materiais_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.professor_materiais
    ADD CONSTRAINT professor_materiais_pkey PRIMARY KEY (id);

--
-- Name: professores professores_legacy_table_legacy_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.professores
    ADD CONSTRAINT professores_legacy_table_legacy_id_key UNIQUE (legacy_table, legacy_id);

--
-- Name: professores professores_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.professores
    ADD CONSTRAINT professores_pkey PRIMARY KEY (id);

--
-- Name: professores professores_usuario_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.professores
    ADD CONSTRAINT professores_usuario_id_key UNIQUE (usuario_id);

--
-- Name: refresh_tokens refresh_tokens_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.refresh_tokens
    ADD CONSTRAINT refresh_tokens_pkey PRIMARY KEY (id);

--
-- Name: regras_pagamento regras_pagamento_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.regras_pagamento
    ADD CONSTRAINT regras_pagamento_pkey PRIMARY KEY (id);

--
-- Name: requisicoes_troca requisicoes_troca_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.requisicoes_troca
    ADD CONSTRAINT requisicoes_troca_pkey PRIMARY KEY (id);

--
-- Name: solicitacoes_transferencia solicitacoes_transferencia_legacy_table_legacy_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.solicitacoes_transferencia
    ADD CONSTRAINT solicitacoes_transferencia_legacy_table_legacy_id_key UNIQUE (legacy_table, legacy_id);

--
-- Name: solicitacoes_transferencia solicitacoes_transferencia_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.solicitacoes_transferencia
    ADD CONSTRAINT solicitacoes_transferencia_pkey PRIMARY KEY (id);

--
-- Name: solicitacoes_unidade_itens solicitacoes_unidade_itens_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.solicitacoes_unidade_itens
    ADD CONSTRAINT solicitacoes_unidade_itens_pkey PRIMARY KEY (id);

--
-- Name: solicitacoes_unidade solicitacoes_unidade_numero_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.solicitacoes_unidade
    ADD CONSTRAINT solicitacoes_unidade_numero_key UNIQUE (numero);

--
-- Name: solicitacoes_unidade solicitacoes_unidade_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.solicitacoes_unidade
    ADD CONSTRAINT solicitacoes_unidade_pkey PRIMARY KEY (id);

--
-- Name: treinamentos_inscricoes treinamentos_inscricoes_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.treinamentos_inscricoes
    ADD CONSTRAINT treinamentos_inscricoes_pkey PRIMARY KEY (id);

--
-- Name: treinamentos treinamentos_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.treinamentos
    ADD CONSTRAINT treinamentos_pkey PRIMARY KEY (id);

--
-- Name: turma_alunos turma_alunos_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.turma_alunos
    ADD CONSTRAINT turma_alunos_pkey PRIMARY KEY (id);

--
-- Name: turma_alunos turma_alunos_turma_id_aluno_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.turma_alunos
    ADD CONSTRAINT turma_alunos_turma_id_aluno_id_key UNIQUE (turma_id, aluno_id);

--
-- Name: turmas turmas_legacy_table_legacy_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.turmas
    ADD CONSTRAINT turmas_legacy_table_legacy_id_key UNIQUE (legacy_table, legacy_id);

--
-- Name: turmas turmas_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.turmas
    ADD CONSTRAINT turmas_pkey PRIMARY KEY (id);

--
-- Name: aulas_previstas uq_aula_prevista; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.aulas_previstas
    ADD CONSTRAINT uq_aula_prevista UNIQUE (turma_id, disciplina_id, numero);

--
-- Name: aulas_ministradas uq_aulas_ministradas_vinculo_data_numero; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.aulas_ministradas
    ADD CONSTRAINT uq_aulas_ministradas_vinculo_data_numero UNIQUE (professor_disciplina_id, data_aula, numero_aula);

--
-- Name: ava_progresso uq_ava_progresso; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ava_progresso
    ADD CONSTRAINT uq_ava_progresso UNIQUE (usuario_id, aula_id);

--
-- Name: ava_treinamento_conclusoes uq_ava_treinamento_conclusao; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ava_treinamento_conclusoes
    ADD CONSTRAINT uq_ava_treinamento_conclusao UNIQUE (treinamento_id, usuario_id);

--
-- Name: estagio_submissoes uq_estagio_aluno_etapa; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.estagio_submissoes
    ADD CONSTRAINT uq_estagio_aluno_etapa UNIQUE (aluno_id, etapa);

--
-- Name: gam_eventos_xp uq_gam_evento; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.gam_eventos_xp
    ADD CONSTRAINT uq_gam_evento UNIQUE (usuario_id, tipo, referencia_id);

--
-- Name: gateway_clientes uq_gateway_clientes; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.gateway_clientes
    ADD CONSTRAINT uq_gateway_clientes UNIQUE (gateway, ambiente, polo_id);

--
-- Name: gateways_config uq_gateways_config; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.gateways_config
    ADD CONSTRAINT uq_gateways_config UNIQUE (gateway, ambiente);

--
-- Name: pedidos_itens uq_pedidos_itens_legacy; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.pedidos_itens
    ADD CONSTRAINT uq_pedidos_itens_legacy UNIQUE (legacy_table, legacy_id);

--
-- Name: pedidos uq_pedidos_legacy; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.pedidos
    ADD CONSTRAINT uq_pedidos_legacy UNIQUE (legacy_table, legacy_id);

--
-- Name: webhook_eventos uq_webhook_eventos; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.webhook_eventos
    ADD CONSTRAINT uq_webhook_eventos UNIQUE (gateway, evento_id);

--
-- Name: usuario_permissoes usuario_permissoes_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.usuario_permissoes
    ADD CONSTRAINT usuario_permissoes_pkey PRIMARY KEY (id);

--
-- Name: usuario_permissoes usuario_permissoes_usuario_id_permissao_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.usuario_permissoes
    ADD CONSTRAINT usuario_permissoes_usuario_id_permissao_id_key UNIQUE (usuario_id, permissao_id);

--
-- Name: usuarios usuarios_legacy_table_legacy_id_key; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.usuarios
    ADD CONSTRAINT usuarios_legacy_table_legacy_id_key UNIQUE (legacy_table, legacy_id);

--
-- Name: usuarios usuarios_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.usuarios
    ADD CONSTRAINT usuarios_pkey PRIMARY KEY (id);

--
-- Name: webhook_eventos webhook_eventos_pkey; Type: CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.webhook_eventos
    ADD CONSTRAINT webhook_eventos_pkey PRIMARY KEY (id);

--
-- Name: idx_alunos_cpf; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_alunos_cpf ON public.usuarios USING btree (cpf);

--
-- Name: idx_alunos_escola_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_alunos_escola_id ON public.alunos USING btree (escola_id);

--
-- Name: idx_alunos_polo_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_alunos_polo_id ON public.alunos USING btree (polo_id);

--
-- Name: idx_alunos_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_alunos_status ON public.alunos USING btree (status);

--
-- Name: idx_aulas_data; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_aulas_data ON public.aulas USING btree (data_aula);

--
-- Name: idx_aulas_ministradas_data; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_aulas_ministradas_data ON public.aulas_ministradas USING btree (data_aula DESC);

--
-- Name: idx_aulas_ministradas_prevista; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_aulas_ministradas_prevista ON public.aulas_ministradas USING btree (aula_prevista_id);

--
-- Name: idx_aulas_previstas_turma_data; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_aulas_previstas_turma_data ON public.aulas_previstas USING btree (turma_id, data_prevista);

--
-- Name: idx_aulas_professor; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_aulas_professor ON public.aulas USING btree (professor_id);

--
-- Name: idx_ava_anotacoes_usuario_aula; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_ava_anotacoes_usuario_aula ON public.ava_anotacoes USING btree (usuario_id, aula_id);

--
-- Name: idx_ava_aula_itens_aula; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_ava_aula_itens_aula ON public.ava_aula_itens USING btree (aula_id, ordem);

--
-- Name: idx_ava_aulas_capitulo; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_ava_aulas_capitulo ON public.ava_aulas USING btree (capitulo_id, ordem);

--
-- Name: idx_ava_capitulos_disciplina; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_ava_capitulos_disciplina ON public.ava_capitulos USING btree (disciplina_id, ordem);

--
-- Name: idx_ava_capitulos_treinamento; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_ava_capitulos_treinamento ON public.ava_capitulos USING btree (treinamento_id, ordem);

--
-- Name: idx_ava_progresso_aula; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_ava_progresso_aula ON public.ava_progresso USING btree (aula_id);

--
-- Name: idx_ava_progresso_recente; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_ava_progresso_recente ON public.ava_progresso USING btree (usuario_id, ultimo_acesso_em DESC);

--
-- Name: idx_ava_treinamento_unidades; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_ava_treinamento_unidades ON public.ava_treinamento_unidades USING btree (treinamento_id);

--
-- Name: idx_ava_treinamentos_publicados; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_ava_treinamentos_publicados ON public.ava_treinamentos USING btree (publicado, criado_em DESC);

--
-- Name: idx_avaliacao_alternativas_questao; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_avaliacao_alternativas_questao ON public.avaliacao_alternativas USING btree (questao_id, ordem);

--
-- Name: idx_avaliacao_questoes_avaliacao; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_avaliacao_questoes_avaliacao ON public.avaliacao_questoes USING btree (avaliacao_id, ordem);

--
-- Name: idx_avaliacao_tentativas_aluno; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_avaliacao_tentativas_aluno ON public.avaliacao_tentativas USING btree (aluno_id, avaliacao_id);

--
-- Name: idx_avaliacoes_disciplina; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_avaliacoes_disciplina ON public.avaliacoes USING btree (disciplina_id);

--
-- Name: idx_avisos_popup_midias_aviso; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_avisos_popup_midias_aviso ON public.avisos_popup_midias USING btree (aviso_id, ordem);

--
-- Name: idx_avisos_popup_usuarios_usuario; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_avisos_popup_usuarios_usuario ON public.avisos_popup_usuarios USING btree (usuario_id);

--
-- Name: idx_avisos_popup_vigencia; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_avisos_popup_vigencia ON public.avisos_popup USING btree (ativo, inicio_em, fim_em) WHERE (excluido_em IS NULL);

--
-- Name: idx_chat_conversas_turma; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_chat_conversas_turma ON public.chat_conversas USING btree (turma_id) WHERE (turma_id IS NOT NULL);

--
-- Name: idx_chat_conversas_ultima; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_chat_conversas_ultima ON public.chat_conversas USING btree (ultima_mensagem_em DESC NULLS LAST);

--
-- Name: idx_chat_historico_conversa; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_chat_historico_conversa ON public.chat_mensagens_historico USING btree (conversa_id, criado_em);

--
-- Name: idx_chat_historico_criado; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_chat_historico_criado ON public.chat_mensagens_historico USING btree (criado_em);

--
-- Name: idx_chat_membros_usuario; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_chat_membros_usuario ON public.chat_membros USING btree (usuario_id);

--
-- Name: idx_chat_mensagens_conversa; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_chat_mensagens_conversa ON public.chat_mensagens USING btree (conversa_id, criado_em);

--
-- Name: idx_chat_mensagens_criado; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_chat_mensagens_criado ON public.chat_mensagens USING btree (criado_em);

--
-- Name: idx_compras_ead_aluno; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_compras_ead_aluno ON public.compras_disciplina_ead USING btree (aluno_id, disciplina_id);

--
-- Name: idx_compras_ead_pedido; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_compras_ead_pedido ON public.compras_disciplina_ead USING btree (pedido_id) WHERE (pedido_id IS NOT NULL);

--
-- Name: idx_cursos_calendario; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_cursos_calendario ON public.cursos USING btree (calendario_id);

--
-- Name: idx_disciplinas_curso_ativas; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_disciplinas_curso_ativas ON public.disciplinas USING btree (curso_id) WHERE ativo;

--
-- Name: idx_envios_pedido; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_envios_pedido ON public.envios USING btree (pedido_id);

--
-- Name: idx_estagio_arquivos_submissao; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_estagio_arquivos_submissao ON public.estagio_arquivos USING btree (submissao_id);

--
-- Name: idx_estagio_eventos_submissao; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_estagio_eventos_submissao ON public.estagio_eventos USING btree (submissao_id, criado_em);

--
-- Name: idx_estagio_submissoes_aluno; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_estagio_submissoes_aluno ON public.estagio_submissoes USING btree (aluno_id);

--
-- Name: idx_estagio_submissoes_enviado; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_estagio_submissoes_enviado ON public.estagio_submissoes USING btree (enviado_em);

--
-- Name: idx_estagio_submissoes_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_estagio_submissoes_status ON public.estagio_submissoes USING btree (status);

--
-- Name: idx_feed_comentarios_pendentes; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_feed_comentarios_pendentes ON public.feed_comentarios USING btree (criado_em) WHERE (((status)::text = 'pendente'::text) AND (excluido_em IS NULL));

--
-- Name: idx_feed_comentarios_post; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_feed_comentarios_post ON public.feed_comentarios USING btree (post_id, status, criado_em);

--
-- Name: idx_feed_links_post; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_feed_links_post ON public.feed_links USING btree (post_id, ordem);

--
-- Name: idx_feed_midias_post; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_feed_midias_post ON public.feed_midias USING btree (post_id, ordem);

--
-- Name: idx_feed_publicacoes_autor; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_feed_publicacoes_autor ON public.feed_publicacoes USING btree (autor_id);

--
-- Name: idx_feed_publicacoes_ordem; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_feed_publicacoes_ordem ON public.feed_publicacoes USING btree (fixado DESC, criado_em DESC, id DESC) WHERE (excluido_em IS NULL);

--
-- Name: idx_gam_eventos_ranking; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_gam_eventos_ranking ON public.gam_eventos_xp USING btree (curso_id, criado_em);

--
-- Name: idx_gam_eventos_usuario; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_gam_eventos_usuario ON public.gam_eventos_xp USING btree (usuario_id, criado_em DESC);

--
-- Name: idx_instalacao_config_historico_aplicada; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_instalacao_config_historico_aplicada ON public.instalacao_config_historico USING btree (aplicada_em DESC);

--
-- Name: idx_licencas_alunos_aluno; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_licencas_alunos_aluno ON public.licencas_alunos USING btree (aluno_id);

--
-- Name: idx_licencas_alunos_escola; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_licencas_alunos_escola ON public.licencas_alunos USING btree (escola_id);

--
-- Name: idx_licencas_alunos_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_licencas_alunos_status ON public.licencas_alunos USING btree (status);

--
-- Name: idx_licencas_estoque_escola; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_licencas_estoque_escola ON public.licencas_estoque USING btree (escola_id);

--
-- Name: idx_licencas_estoque_polo; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_licencas_estoque_polo ON public.licencas_estoque USING btree (polo_id);

--
-- Name: idx_licencas_mov_criado_em; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_licencas_mov_criado_em ON public.licencas_movimentacoes USING btree (criado_em);

--
-- Name: idx_licencas_mov_escola; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_licencas_mov_escola ON public.licencas_movimentacoes USING btree (escola_id);

--
-- Name: idx_licencas_mov_materia; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_licencas_mov_materia ON public.licencas_movimentacoes USING btree (materia_id);

--
-- Name: idx_licencas_mov_polo; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_licencas_mov_polo ON public.licencas_movimentacoes USING btree (polo_id);

--
-- Name: idx_licencas_mov_tipo; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_licencas_mov_tipo ON public.licencas_movimentacoes USING btree (tipo);

--
-- Name: idx_matriculas_ead_aluno; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_matriculas_ead_aluno ON public.matriculas_ead USING btree (aluno_id, curso_id);

--
-- Name: idx_matriculas_ead_turma; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_matriculas_ead_turma ON public.matriculas_ead USING btree (turma_id) WHERE (turma_id IS NOT NULL);

--
-- Name: idx_notas_atualizado_em_desc; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_notas_atualizado_em_desc ON public.notas USING btree (atualizado_em DESC NULLS LAST, id DESC);

--
-- Name: idx_notificacoes_escola; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_notificacoes_escola ON public.notificacoes USING btree (destino_escola_id, lida_em, criado_em DESC);

--
-- Name: idx_notificacoes_polo; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_notificacoes_polo ON public.notificacoes USING btree (destino_polo_id, lida_em, criado_em DESC);

--
-- Name: idx_notificacoes_usuario; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_notificacoes_usuario ON public.notificacoes USING btree (usuario_id, lida_em, criado_em DESC);

--
-- Name: idx_pagamentos_gateway_payment; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_pagamentos_gateway_payment ON public.pagamentos USING btree (gateway, gateway_payment_id);

--
-- Name: idx_pagamentos_pedido; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_pagamentos_pedido ON public.pagamentos USING btree (pedido_id);

--
-- Name: idx_pagamentos_polo_criado; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_pagamentos_polo_criado ON public.pagamentos USING btree (polo_id, criado_em DESC);

--
-- Name: idx_pagamentos_status_criado; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_pagamentos_status_criado ON public.pagamentos USING btree (status, criado_em DESC);

--
-- Name: idx_pagamentos_vencimento; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_pagamentos_vencimento ON public.pagamentos USING btree (vencimento_em) WHERE ((status)::text = 'pendente'::text);

--
-- Name: idx_pedidos_aluno_criado; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_pedidos_aluno_criado ON public.pedidos USING btree (aluno_id, criado_em DESC) WHERE (aluno_id IS NOT NULL);

--
-- Name: idx_pedidos_escola_criado; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_pedidos_escola_criado ON public.pedidos USING btree (escola_id, criado_em DESC);

--
-- Name: idx_pedidos_hist_pedido; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_pedidos_hist_pedido ON public.pedidos_status_historico USING btree (pedido_id, criado_em);

--
-- Name: idx_pedidos_itens_pedido; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_pedidos_itens_pedido ON public.pedidos_itens USING btree (pedido_id);

--
-- Name: idx_pedidos_polo_criado; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_pedidos_polo_criado ON public.pedidos USING btree (polo_id, criado_em DESC);

--
-- Name: idx_pedidos_status_criado; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_pedidos_status_criado ON public.pedidos USING btree (status, criado_em DESC);

--
-- Name: idx_pedidos_tipo_criado; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_pedidos_tipo_criado ON public.pedidos USING btree (tipo, criado_em DESC);

--
-- Name: idx_pedidos_troca_itens_pedido; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_pedidos_troca_itens_pedido ON public.pedidos_troca_itens USING btree (pedido_id);

--
-- Name: idx_polos_cidade; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_polos_cidade ON public.polos USING btree (cidade);

--
-- Name: idx_polos_nome; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_polos_nome ON public.polos USING btree (nome);

--
-- Name: idx_polos_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_polos_status ON public.polos USING btree (status);

--
-- Name: idx_presencas_aluno; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_presencas_aluno ON public.presencas USING btree (aluno_id);

--
-- Name: idx_presencas_professor_disciplina; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_presencas_professor_disciplina ON public.presencas USING btree (professor_disciplina_id);

--
-- Name: idx_prestacoes_polo; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_prestacoes_polo ON public.notas_prestacao_contas USING btree (polo_id, status);

--
-- Name: idx_produtos_disciplina; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_produtos_disciplina ON public.produtos USING btree (disciplina_id);

--
-- Name: idx_produtos_tipo_ativo; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_produtos_tipo_ativo ON public.produtos USING btree (tipo, ativo);

--
-- Name: idx_professor_disciplinas_turma_ativo; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_professor_disciplinas_turma_ativo ON public.professor_disciplinas USING btree (turma_id, ativo);

--
-- Name: idx_professor_materiais_aula; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_professor_materiais_aula ON public.professor_materiais USING btree (aula_id);

--
-- Name: idx_professores_escola; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_professores_escola ON public.professores USING btree (escola_id);

--
-- Name: idx_professores_escola_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_professores_escola_id ON public.professores USING btree (escola_id);

--
-- Name: idx_professores_polo; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_professores_polo ON public.professores USING btree (polo_id);

--
-- Name: idx_professores_polo_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_professores_polo_id ON public.professores USING btree (polo_id);

--
-- Name: idx_professores_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_professores_status ON public.professores USING btree (status);

--
-- Name: idx_regras_pagamento_ativo; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_regras_pagamento_ativo ON public.regras_pagamento USING btree (ativo, prioridade);

--
-- Name: idx_solicitacoes_escola; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_solicitacoes_escola ON public.solicitacoes_unidade USING btree (escola_id, criado_em DESC);

--
-- Name: idx_solicitacoes_itens; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_solicitacoes_itens ON public.solicitacoes_unidade_itens USING btree (solicitacao_id);

--
-- Name: idx_solicitacoes_polo_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_solicitacoes_polo_status ON public.solicitacoes_unidade USING btree (polo_id, status, criado_em DESC);

--
-- Name: idx_turmas_escola_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_turmas_escola_id ON public.turmas USING btree (escola_id);

--
-- Name: idx_turmas_polo_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_turmas_polo_id ON public.turmas USING btree (polo_id);

--
-- Name: idx_turmas_responsavel; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_turmas_responsavel ON public.turmas USING btree (responsavel_id);

--
-- Name: idx_usuarios_escola_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_usuarios_escola_id ON public.usuarios USING btree (escola_id);

--
-- Name: idx_usuarios_polo_id; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_usuarios_polo_id ON public.usuarios USING btree (polo_id);

--
-- Name: idx_webhook_eventos_erro; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_webhook_eventos_erro ON public.webhook_eventos USING btree (recebido_em) WHERE ((status)::text = 'erro'::text);

--
-- Name: idx_webhook_eventos_payment; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_webhook_eventos_payment ON public.webhook_eventos USING btree (gateway, gateway_payment_id);

--
-- Name: idx_webhook_eventos_status; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX idx_webhook_eventos_status ON public.webhook_eventos USING btree (status, recebido_em);

--
-- Name: ix_estoque_mov_disciplina; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_estoque_mov_disciplina ON public.estoque_movimentacoes USING btree (disciplina_id, criado_em DESC);

--
-- Name: ix_professor_lotacoes_escola; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_professor_lotacoes_escola ON public.professor_lotacoes USING btree (escola_id) WHERE (escola_id IS NOT NULL);

--
-- Name: ix_professor_lotacoes_polo; Type: INDEX; Schema: public; Owner: -
--

CREATE INDEX ix_professor_lotacoes_polo ON public.professor_lotacoes USING btree (polo_id);

--
-- Name: uq_aulas_ministradas_cumpre_prevista; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_aulas_ministradas_cumpre_prevista ON public.aulas_ministradas USING btree (aula_prevista_id) WHERE ((aula_prevista_id IS NOT NULL) AND ((tipo)::text = ANY ((ARRAY['prevista'::character varying, 'reposicao'::character varying])::text[])));

--
-- Name: uq_avaliacao_tentativa_aberta; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_avaliacao_tentativa_aberta ON public.avaliacao_tentativas USING btree (avaliacao_id, aluno_id) WHERE ((status)::text = 'em_andamento'::text);

--
-- Name: uq_avaliacoes_ativa_disciplina; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_avaliacoes_ativa_disciplina ON public.avaliacoes USING btree (disciplina_id) WHERE ativo;

--
-- Name: uq_compras_ead_pendente; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_compras_ead_pendente ON public.compras_disciplina_ead USING btree (aluno_id, disciplina_id) WHERE (((status_pagamento)::text = 'pendente'::text) AND (pedido_id IS NOT NULL));

--
-- Name: uq_disciplinas_sku; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_disciplinas_sku ON public.disciplinas USING btree (sku);

--
-- Name: uq_estoque_baixa_pedido; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_estoque_baixa_pedido ON public.estoque_movimentacoes USING btree (pedido_id, disciplina_id) WHERE ((tipo)::text = 'baixa_envio'::text);

--
-- Name: uq_gateway_clientes_aluno; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_gateway_clientes_aluno ON public.gateway_clientes USING btree (gateway, ambiente, aluno_id) WHERE (aluno_id IS NOT NULL);

--
-- Name: uq_gateways_padrao_ambiente; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_gateways_padrao_ambiente ON public.gateways_config USING btree (ambiente) WHERE padrao;

--
-- Name: uq_licencas_alunos_ativa_disciplina; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_licencas_alunos_ativa_disciplina ON public.licencas_alunos USING btree (aluno_id, COALESCE(materia_id, '00000000-0000-0000-0000-000000000000'::uuid)) WHERE ((status)::text = 'ativa'::text);

--
-- Name: uq_licencas_alunos_numero; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_licencas_alunos_numero ON public.licencas_alunos USING btree (numero_licenca) WHERE (numero_licenca IS NOT NULL);

--
-- Name: uq_licencas_estoque_escola_disciplina; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_licencas_estoque_escola_disciplina ON public.licencas_estoque USING btree (escola_id, COALESCE(materia_id, '00000000-0000-0000-0000-000000000000'::uuid)) WHERE (polo_id IS NULL);

--
-- Name: uq_licencas_estoque_polo_disciplina; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_licencas_estoque_polo_disciplina ON public.licencas_estoque USING btree (polo_id, COALESCE(materia_id, '00000000-0000-0000-0000-000000000000'::uuid)) WHERE (escola_id IS NULL);

--
-- Name: uq_presencas_vinculo_aluno_aula; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_presencas_vinculo_aluno_aula ON public.presencas USING btree (professor_disciplina_id, aluno_id, data_aula, numero_aula) WHERE ((professor_disciplina_id IS NOT NULL) AND (data_aula IS NOT NULL) AND (numero_aula IS NOT NULL));

--
-- Name: uq_produtos_kit_disciplina; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_produtos_kit_disciplina ON public.produtos USING btree (disciplina_id) WHERE ((tipo)::text = 'kit'::text);

--
-- Name: uq_professor_disciplinas_cadastro; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_professor_disciplinas_cadastro ON public.professor_disciplinas USING btree (professor_id, disciplina_id) WHERE (turma_id IS NULL);

--
-- Name: uq_professor_lotacoes_unidade; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_professor_lotacoes_unidade ON public.professor_lotacoes USING btree (professor_id, polo_id, COALESCE(escola_id, '00000000-0000-0000-0000-000000000000'::uuid));

--
-- Name: uq_solicitacoes_transferencia_aluno_pendente; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_solicitacoes_transferencia_aluno_pendente ON public.solicitacoes_transferencia USING btree (aluno_id) WHERE ((status)::text = 'pendente'::text);

--
-- Name: uq_turmas_codigo; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_turmas_codigo ON public.turmas USING btree (codigo);

--
-- Name: uq_usuarios_cpf; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_usuarios_cpf ON public.usuarios USING btree (cpf) WHERE (cpf IS NOT NULL);

--
-- Name: uq_usuarios_email; Type: INDEX; Schema: public; Owner: -
--

CREATE UNIQUE INDEX uq_usuarios_email ON public.usuarios USING btree (email) WHERE (email IS NOT NULL);

--
-- Name: disciplinas disciplinas_atualizam_totais; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER disciplinas_atualizam_totais AFTER UPDATE OF carga_horaria, qtd_aulas_prevista ON public.disciplinas FOR EACH ROW EXECUTE FUNCTION public.atualizar_totais_por_disciplina();

--
-- Name: professores professores_totais_calculados; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER professores_totais_calculados BEFORE INSERT OR UPDATE OF horas_totais, quantidade_aulas ON public.professores FOR EACH ROW EXECUTE FUNCTION public.calcular_totais_professor();

--
-- Name: disciplinas trg_disciplinas_recalcular_curso; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER trg_disciplinas_recalcular_curso AFTER INSERT OR DELETE OR UPDATE ON public.disciplinas FOR EACH ROW EXECUTE FUNCTION public.tg_disciplinas_recalcular_curso();

--
-- Name: professor_disciplinas vinculos_atualizam_totais; Type: TRIGGER; Schema: public; Owner: -
--

CREATE TRIGGER vinculos_atualizam_totais AFTER INSERT OR DELETE OR UPDATE ON public.professor_disciplinas FOR EACH ROW EXECUTE FUNCTION public.atualizar_totais_por_vinculo();

--
-- Name: alunos_desistentes alunos_desistentes_aluno_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.alunos_desistentes
    ADD CONSTRAINT alunos_desistentes_aluno_id_fkey FOREIGN KEY (aluno_id) REFERENCES public.alunos(id) ON DELETE CASCADE;

--
-- Name: alunos alunos_escola_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.alunos
    ADD CONSTRAINT alunos_escola_id_fkey FOREIGN KEY (escola_id) REFERENCES public.escolas(id) ON DELETE SET NULL;

--
-- Name: alunos alunos_polo_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.alunos
    ADD CONSTRAINT alunos_polo_id_fkey FOREIGN KEY (polo_id) REFERENCES public.polos(id) ON DELETE SET NULL;

--
-- Name: alunos alunos_usuario_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.alunos
    ADD CONSTRAINT alunos_usuario_id_fkey FOREIGN KEY (usuario_id) REFERENCES public.usuarios(id) ON DELETE CASCADE;

--
-- Name: anexos_aula anexos_aula_aula_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.anexos_aula
    ADD CONSTRAINT anexos_aula_aula_id_fkey FOREIGN KEY (aula_id) REFERENCES public.aulas(id);

--
-- Name: atas atas_aula_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.atas
    ADD CONSTRAINT atas_aula_id_fkey FOREIGN KEY (aula_id) REFERENCES public.aulas(id);

--
-- Name: atas_aula atas_aula_professor_disciplina_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.atas_aula
    ADD CONSTRAINT atas_aula_professor_disciplina_id_fkey FOREIGN KEY (professor_disciplina_id) REFERENCES public.professor_disciplinas(id) ON DELETE CASCADE;

--
-- Name: atas atas_professor_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.atas
    ADD CONSTRAINT atas_professor_id_fkey FOREIGN KEY (professor_id) REFERENCES public.professores(id);

--
-- Name: aulas aulas_escola_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.aulas
    ADD CONSTRAINT aulas_escola_id_fkey FOREIGN KEY (escola_id) REFERENCES public.escolas(id);

--
-- Name: aulas_ministradas aulas_ministradas_aula_prevista_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.aulas_ministradas
    ADD CONSTRAINT aulas_ministradas_aula_prevista_id_fkey FOREIGN KEY (aula_prevista_id) REFERENCES public.aulas_previstas(id) ON DELETE SET NULL;

--
-- Name: aulas_ministradas aulas_ministradas_criado_por_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.aulas_ministradas
    ADD CONSTRAINT aulas_ministradas_criado_por_fkey FOREIGN KEY (criado_por) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: aulas_ministradas aulas_ministradas_professor_disciplina_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.aulas_ministradas
    ADD CONSTRAINT aulas_ministradas_professor_disciplina_id_fkey FOREIGN KEY (professor_disciplina_id) REFERENCES public.professor_disciplinas(id) ON DELETE CASCADE;

--
-- Name: aulas aulas_polo_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.aulas
    ADD CONSTRAINT aulas_polo_id_fkey FOREIGN KEY (polo_id) REFERENCES public.polos(id);

--
-- Name: aulas_previstas aulas_previstas_disciplina_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.aulas_previstas
    ADD CONSTRAINT aulas_previstas_disciplina_id_fkey FOREIGN KEY (disciplina_id) REFERENCES public.disciplinas(id) ON DELETE CASCADE;

--
-- Name: aulas_previstas aulas_previstas_turma_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.aulas_previstas
    ADD CONSTRAINT aulas_previstas_turma_id_fkey FOREIGN KEY (turma_id) REFERENCES public.turmas(id) ON DELETE CASCADE;

--
-- Name: aulas aulas_professor_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.aulas
    ADD CONSTRAINT aulas_professor_id_fkey FOREIGN KEY (professor_id) REFERENCES public.professores(id);

--
-- Name: ava_anotacoes ava_anotacoes_aula_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ava_anotacoes
    ADD CONSTRAINT ava_anotacoes_aula_id_fkey FOREIGN KEY (aula_id) REFERENCES public.ava_aulas(id) ON DELETE CASCADE;

--
-- Name: ava_anotacoes ava_anotacoes_usuario_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ava_anotacoes
    ADD CONSTRAINT ava_anotacoes_usuario_id_fkey FOREIGN KEY (usuario_id) REFERENCES public.usuarios(id) ON DELETE CASCADE;

--
-- Name: ava_aula_avaliacoes ava_aula_avaliacoes_aula_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ava_aula_avaliacoes
    ADD CONSTRAINT ava_aula_avaliacoes_aula_id_fkey FOREIGN KEY (aula_id) REFERENCES public.ava_aulas(id) ON DELETE CASCADE;

--
-- Name: ava_aula_avaliacoes ava_aula_avaliacoes_usuario_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ava_aula_avaliacoes
    ADD CONSTRAINT ava_aula_avaliacoes_usuario_id_fkey FOREIGN KEY (usuario_id) REFERENCES public.usuarios(id) ON DELETE CASCADE;

--
-- Name: ava_aula_itens ava_aula_itens_aula_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ava_aula_itens
    ADD CONSTRAINT ava_aula_itens_aula_id_fkey FOREIGN KEY (aula_id) REFERENCES public.ava_aulas(id) ON DELETE CASCADE;

--
-- Name: ava_aulas ava_aulas_avaliacao_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ava_aulas
    ADD CONSTRAINT ava_aulas_avaliacao_id_fkey FOREIGN KEY (avaliacao_id) REFERENCES public.avaliacoes(id) ON DELETE SET NULL;

--
-- Name: ava_aulas ava_aulas_capitulo_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ava_aulas
    ADD CONSTRAINT ava_aulas_capitulo_id_fkey FOREIGN KEY (capitulo_id) REFERENCES public.ava_capitulos(id) ON DELETE CASCADE;

--
-- Name: ava_capitulos ava_capitulos_disciplina_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ava_capitulos
    ADD CONSTRAINT ava_capitulos_disciplina_id_fkey FOREIGN KEY (disciplina_id) REFERENCES public.disciplinas(id) ON DELETE CASCADE;

--
-- Name: ava_disciplina_config ava_disciplina_config_disciplina_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ava_disciplina_config
    ADD CONSTRAINT ava_disciplina_config_disciplina_id_fkey FOREIGN KEY (disciplina_id) REFERENCES public.disciplinas(id) ON DELETE CASCADE;

--
-- Name: ava_progresso ava_progresso_aula_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ava_progresso
    ADD CONSTRAINT ava_progresso_aula_id_fkey FOREIGN KEY (aula_id) REFERENCES public.ava_aulas(id) ON DELETE CASCADE;

--
-- Name: ava_progresso ava_progresso_usuario_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ava_progresso
    ADD CONSTRAINT ava_progresso_usuario_id_fkey FOREIGN KEY (usuario_id) REFERENCES public.usuarios(id) ON DELETE CASCADE;

--
-- Name: ava_treinamento_conclusoes ava_treinamento_conclusoes_treinamento_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ava_treinamento_conclusoes
    ADD CONSTRAINT ava_treinamento_conclusoes_treinamento_id_fkey FOREIGN KEY (treinamento_id) REFERENCES public.ava_treinamentos(id) ON DELETE CASCADE;

--
-- Name: ava_treinamento_conclusoes ava_treinamento_conclusoes_usuario_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ava_treinamento_conclusoes
    ADD CONSTRAINT ava_treinamento_conclusoes_usuario_id_fkey FOREIGN KEY (usuario_id) REFERENCES public.usuarios(id) ON DELETE CASCADE;

--
-- Name: ava_treinamento_unidades ava_treinamento_unidades_escola_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ava_treinamento_unidades
    ADD CONSTRAINT ava_treinamento_unidades_escola_id_fkey FOREIGN KEY (escola_id) REFERENCES public.escolas(id) ON DELETE CASCADE;

--
-- Name: ava_treinamento_unidades ava_treinamento_unidades_polo_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ava_treinamento_unidades
    ADD CONSTRAINT ava_treinamento_unidades_polo_id_fkey FOREIGN KEY (polo_id) REFERENCES public.polos(id) ON DELETE CASCADE;

--
-- Name: ava_treinamento_unidades ava_treinamento_unidades_treinamento_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ava_treinamento_unidades
    ADD CONSTRAINT ava_treinamento_unidades_treinamento_id_fkey FOREIGN KEY (treinamento_id) REFERENCES public.ava_treinamentos(id) ON DELETE CASCADE;

--
-- Name: ava_treinamentos ava_treinamentos_criado_por_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ava_treinamentos
    ADD CONSTRAINT ava_treinamentos_criado_por_fkey FOREIGN KEY (criado_por) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: avaliacao_alternativas avaliacao_alternativas_questao_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.avaliacao_alternativas
    ADD CONSTRAINT avaliacao_alternativas_questao_id_fkey FOREIGN KEY (questao_id) REFERENCES public.avaliacao_questoes(id) ON DELETE CASCADE;

--
-- Name: avaliacao_questoes avaliacao_questoes_avaliacao_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.avaliacao_questoes
    ADD CONSTRAINT avaliacao_questoes_avaliacao_id_fkey FOREIGN KEY (avaliacao_id) REFERENCES public.avaliacoes(id) ON DELETE CASCADE;

--
-- Name: avaliacao_tentativas avaliacao_tentativas_aluno_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.avaliacao_tentativas
    ADD CONSTRAINT avaliacao_tentativas_aluno_id_fkey FOREIGN KEY (aluno_id) REFERENCES public.alunos(id) ON DELETE CASCADE;

--
-- Name: avaliacao_tentativas avaliacao_tentativas_avaliacao_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.avaliacao_tentativas
    ADD CONSTRAINT avaliacao_tentativas_avaliacao_id_fkey FOREIGN KEY (avaliacao_id) REFERENCES public.avaliacoes(id) ON DELETE CASCADE;

--
-- Name: avaliacao_tentativas avaliacao_tentativas_licenca_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.avaliacao_tentativas
    ADD CONSTRAINT avaliacao_tentativas_licenca_id_fkey FOREIGN KEY (licenca_id) REFERENCES public.licencas_alunos(id) ON DELETE SET NULL;

--
-- Name: avaliacoes avaliacoes_criado_por_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.avaliacoes
    ADD CONSTRAINT avaliacoes_criado_por_fkey FOREIGN KEY (criado_por) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: avaliacoes avaliacoes_disciplina_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.avaliacoes
    ADD CONSTRAINT avaliacoes_disciplina_id_fkey FOREIGN KEY (disciplina_id) REFERENCES public.disciplinas(id) ON DELETE CASCADE;

--
-- Name: avisos_liberacao_ead avisos_liberacao_ead_disciplina_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.avisos_liberacao_ead
    ADD CONSTRAINT avisos_liberacao_ead_disciplina_id_fkey FOREIGN KEY (disciplina_id) REFERENCES public.disciplinas(id) ON DELETE CASCADE;

--
-- Name: avisos_popup avisos_popup_criado_por_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.avisos_popup
    ADD CONSTRAINT avisos_popup_criado_por_fkey FOREIGN KEY (criado_por) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: avisos_popup avisos_popup_escola_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.avisos_popup
    ADD CONSTRAINT avisos_popup_escola_id_fkey FOREIGN KEY (escola_id) REFERENCES public.escolas(id) ON DELETE SET NULL;

--
-- Name: avisos_popup_midias avisos_popup_midias_aviso_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.avisos_popup_midias
    ADD CONSTRAINT avisos_popup_midias_aviso_id_fkey FOREIGN KEY (aviso_id) REFERENCES public.avisos_popup(id) ON DELETE CASCADE;

--
-- Name: avisos_popup avisos_popup_polo_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.avisos_popup
    ADD CONSTRAINT avisos_popup_polo_id_fkey FOREIGN KEY (polo_id) REFERENCES public.polos(id) ON DELETE SET NULL;

--
-- Name: avisos_popup_usuarios avisos_popup_usuarios_aviso_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.avisos_popup_usuarios
    ADD CONSTRAINT avisos_popup_usuarios_aviso_id_fkey FOREIGN KEY (aviso_id) REFERENCES public.avisos_popup(id) ON DELETE CASCADE;

--
-- Name: avisos_popup_usuarios avisos_popup_usuarios_usuario_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.avisos_popup_usuarios
    ADD CONSTRAINT avisos_popup_usuarios_usuario_id_fkey FOREIGN KEY (usuario_id) REFERENCES public.usuarios(id) ON DELETE CASCADE;

--
-- Name: avisos_popup_visualizacoes avisos_popup_visualizacoes_aviso_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.avisos_popup_visualizacoes
    ADD CONSTRAINT avisos_popup_visualizacoes_aviso_id_fkey FOREIGN KEY (aviso_id) REFERENCES public.avisos_popup(id) ON DELETE CASCADE;

--
-- Name: avisos_popup_visualizacoes avisos_popup_visualizacoes_usuario_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.avisos_popup_visualizacoes
    ADD CONSTRAINT avisos_popup_visualizacoes_usuario_id_fkey FOREIGN KEY (usuario_id) REFERENCES public.usuarios(id) ON DELETE CASCADE;

--
-- Name: calendario_ead calendario_ead_criado_por_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.calendario_ead
    ADD CONSTRAINT calendario_ead_criado_por_fkey FOREIGN KEY (criado_por) REFERENCES public.usuarios(id);

--
-- Name: certificados certificados_aluno_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.certificados
    ADD CONSTRAINT certificados_aluno_id_fkey FOREIGN KEY (aluno_id) REFERENCES public.alunos(id) ON DELETE SET NULL;

--
-- Name: certificados certificados_curso_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.certificados
    ADD CONSTRAINT certificados_curso_id_fkey FOREIGN KEY (curso_id) REFERENCES public.cursos(id) ON DELETE SET NULL;

--
-- Name: chat_conversas chat_conversas_criado_por_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.chat_conversas
    ADD CONSTRAINT chat_conversas_criado_por_fkey FOREIGN KEY (criado_por) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: chat_conversas chat_conversas_encerrada_por_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.chat_conversas
    ADD CONSTRAINT chat_conversas_encerrada_por_fkey FOREIGN KEY (encerrada_por) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: chat_conversas chat_conversas_turma_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.chat_conversas
    ADD CONSTRAINT chat_conversas_turma_id_fkey FOREIGN KEY (turma_id) REFERENCES public.turmas(id) ON DELETE SET NULL;

--
-- Name: chat_membros chat_membros_conversa_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.chat_membros
    ADD CONSTRAINT chat_membros_conversa_id_fkey FOREIGN KEY (conversa_id) REFERENCES public.chat_conversas(id) ON DELETE CASCADE;

--
-- Name: chat_membros chat_membros_usuario_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.chat_membros
    ADD CONSTRAINT chat_membros_usuario_id_fkey FOREIGN KEY (usuario_id) REFERENCES public.usuarios(id) ON DELETE CASCADE;

--
-- Name: chat_mensagens chat_mensagens_conversa_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.chat_mensagens
    ADD CONSTRAINT chat_mensagens_conversa_id_fkey FOREIGN KEY (conversa_id) REFERENCES public.chat_conversas(id) ON DELETE CASCADE;

--
-- Name: chat_mensagens_historico chat_mensagens_historico_conversa_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.chat_mensagens_historico
    ADD CONSTRAINT chat_mensagens_historico_conversa_id_fkey FOREIGN KEY (conversa_id) REFERENCES public.chat_conversas(id) ON DELETE CASCADE;

--
-- Name: chat_mensagens_historico chat_mensagens_historico_remetente_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.chat_mensagens_historico
    ADD CONSTRAINT chat_mensagens_historico_remetente_id_fkey FOREIGN KEY (remetente_id) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: chat_mensagens chat_mensagens_remetente_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.chat_mensagens
    ADD CONSTRAINT chat_mensagens_remetente_id_fkey FOREIGN KEY (remetente_id) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: compras_disciplina_ead compras_disciplina_ead_aluno_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.compras_disciplina_ead
    ADD CONSTRAINT compras_disciplina_ead_aluno_id_fkey FOREIGN KEY (aluno_id) REFERENCES public.alunos(id) ON DELETE CASCADE;

--
-- Name: compras_disciplina_ead compras_disciplina_ead_cancelada_por_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.compras_disciplina_ead
    ADD CONSTRAINT compras_disciplina_ead_cancelada_por_fkey FOREIGN KEY (cancelada_por) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: compras_disciplina_ead compras_disciplina_ead_disciplina_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.compras_disciplina_ead
    ADD CONSTRAINT compras_disciplina_ead_disciplina_id_fkey FOREIGN KEY (disciplina_id) REFERENCES public.disciplinas(id) ON DELETE SET NULL;

--
-- Name: compras_disciplina_ead compras_disciplina_ead_liberada_por_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.compras_disciplina_ead
    ADD CONSTRAINT compras_disciplina_ead_liberada_por_fkey FOREIGN KEY (liberada_por) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: compras_disciplina_ead compras_disciplina_ead_pedido_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.compras_disciplina_ead
    ADD CONSTRAINT compras_disciplina_ead_pedido_id_fkey FOREIGN KEY (pedido_id) REFERENCES public.pedidos(id) ON DELETE SET NULL;

--
-- Name: compras_disciplina_ead compras_disciplina_ead_turma_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.compras_disciplina_ead
    ADD CONSTRAINT compras_disciplina_ead_turma_id_fkey FOREIGN KEY (turma_id) REFERENCES public.turmas(id) ON DELETE SET NULL;

--
-- Name: config_ranking_polos config_ranking_polos_atualizado_por_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.config_ranking_polos
    ADD CONSTRAINT config_ranking_polos_atualizado_por_fkey FOREIGN KEY (atualizado_por) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: conteudo_progresso conteudo_progresso_aluno_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.conteudo_progresso
    ADD CONSTRAINT conteudo_progresso_aluno_id_fkey FOREIGN KEY (aluno_id) REFERENCES public.alunos(id) ON DELETE CASCADE;

--
-- Name: conteudo_progresso conteudo_progresso_conteudo_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.conteudo_progresso
    ADD CONSTRAINT conteudo_progresso_conteudo_id_fkey FOREIGN KEY (conteudo_id) REFERENCES public.disciplina_conteudos(id) ON DELETE CASCADE;

--
-- Name: conversa_membros conversa_membros_conversa_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.conversa_membros
    ADD CONSTRAINT conversa_membros_conversa_id_fkey FOREIGN KEY (conversa_id) REFERENCES public.conversas(id) ON DELETE CASCADE;

--
-- Name: conversa_membros conversa_membros_usuario_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.conversa_membros
    ADD CONSTRAINT conversa_membros_usuario_id_fkey FOREIGN KEY (usuario_id) REFERENCES public.usuarios(id) ON DELETE CASCADE;

--
-- Name: cursos cursos_calendario_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.cursos
    ADD CONSTRAINT cursos_calendario_id_fkey FOREIGN KEY (calendario_id) REFERENCES public.calendarios_academicos(id) ON DELETE RESTRICT;

--
-- Name: disciplina_conteudos disciplina_conteudos_disciplina_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.disciplina_conteudos
    ADD CONSTRAINT disciplina_conteudos_disciplina_id_fkey FOREIGN KEY (disciplina_id) REFERENCES public.disciplinas(id) ON DELETE CASCADE;

--
-- Name: disciplinas disciplinas_curso_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.disciplinas
    ADD CONSTRAINT disciplinas_curso_id_fkey FOREIGN KEY (curso_id) REFERENCES public.cursos(id) ON DELETE SET NULL;

--
-- Name: envios envios_enviado_por_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.envios
    ADD CONSTRAINT envios_enviado_por_fkey FOREIGN KEY (enviado_por) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: envios envios_pedido_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.envios
    ADD CONSTRAINT envios_pedido_id_fkey FOREIGN KEY (pedido_id) REFERENCES public.pedidos(id) ON DELETE CASCADE;

--
-- Name: escolas escolas_polo_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.escolas
    ADD CONSTRAINT escolas_polo_id_fkey FOREIGN KEY (polo_id) REFERENCES public.polos(id) ON DELETE SET NULL;

--
-- Name: escolas escolas_secretario_usuario_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.escolas
    ADD CONSTRAINT escolas_secretario_usuario_id_fkey FOREIGN KEY (secretario_usuario_id) REFERENCES public.usuarios(id);

--
-- Name: estagio_arquivos_base estagio_arquivos_base_atualizado_por_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.estagio_arquivos_base
    ADD CONSTRAINT estagio_arquivos_base_atualizado_por_fkey FOREIGN KEY (atualizado_por) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: estagio_arquivos estagio_arquivos_submissao_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.estagio_arquivos
    ADD CONSTRAINT estagio_arquivos_submissao_id_fkey FOREIGN KEY (submissao_id) REFERENCES public.estagio_submissoes(id) ON DELETE CASCADE;

--
-- Name: estagio_eventos estagio_eventos_submissao_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.estagio_eventos
    ADD CONSTRAINT estagio_eventos_submissao_id_fkey FOREIGN KEY (submissao_id) REFERENCES public.estagio_submissoes(id) ON DELETE CASCADE;

--
-- Name: estagio_eventos estagio_eventos_usuario_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.estagio_eventos
    ADD CONSTRAINT estagio_eventos_usuario_id_fkey FOREIGN KEY (usuario_id) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: estagio_submissoes estagio_submissoes_aluno_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.estagio_submissoes
    ADD CONSTRAINT estagio_submissoes_aluno_id_fkey FOREIGN KEY (aluno_id) REFERENCES public.alunos(id) ON DELETE CASCADE;

--
-- Name: estagio_submissoes estagio_submissoes_avaliado_por_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.estagio_submissoes
    ADD CONSTRAINT estagio_submissoes_avaliado_por_fkey FOREIGN KEY (avaliado_por) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: estoque_livros estoque_livros_atualizado_por_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.estoque_livros
    ADD CONSTRAINT estoque_livros_atualizado_por_fkey FOREIGN KEY (atualizado_por) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: estoque_livros estoque_livros_disciplina_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.estoque_livros
    ADD CONSTRAINT estoque_livros_disciplina_id_fkey FOREIGN KEY (disciplina_id) REFERENCES public.disciplinas(id) ON DELETE CASCADE;

--
-- Name: estoque_movimentacoes estoque_movimentacoes_disciplina_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.estoque_movimentacoes
    ADD CONSTRAINT estoque_movimentacoes_disciplina_id_fkey FOREIGN KEY (disciplina_id) REFERENCES public.disciplinas(id) ON DELETE CASCADE;

--
-- Name: estoque_movimentacoes estoque_movimentacoes_pedido_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.estoque_movimentacoes
    ADD CONSTRAINT estoque_movimentacoes_pedido_id_fkey FOREIGN KEY (pedido_id) REFERENCES public.pedidos(id) ON DELETE SET NULL;

--
-- Name: estoque_movimentacoes estoque_movimentacoes_usuario_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.estoque_movimentacoes
    ADD CONSTRAINT estoque_movimentacoes_usuario_id_fkey FOREIGN KEY (usuario_id) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: etl_erros etl_erros_execucao_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.etl_erros
    ADD CONSTRAINT etl_erros_execucao_id_fkey FOREIGN KEY (execucao_id) REFERENCES public.etl_sync_runs(id) ON DELETE CASCADE;

--
-- Name: feed_comentarios feed_comentarios_autor_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.feed_comentarios
    ADD CONSTRAINT feed_comentarios_autor_id_fkey FOREIGN KEY (autor_id) REFERENCES public.usuarios(id) ON DELETE CASCADE;

--
-- Name: feed_comentarios feed_comentarios_moderado_por_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.feed_comentarios
    ADD CONSTRAINT feed_comentarios_moderado_por_fkey FOREIGN KEY (moderado_por) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: feed_comentarios feed_comentarios_parent_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.feed_comentarios
    ADD CONSTRAINT feed_comentarios_parent_id_fkey FOREIGN KEY (parent_id) REFERENCES public.feed_comentarios(id) ON DELETE CASCADE;

--
-- Name: feed_comentarios feed_comentarios_post_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.feed_comentarios
    ADD CONSTRAINT feed_comentarios_post_id_fkey FOREIGN KEY (post_id) REFERENCES public.feed_publicacoes(id) ON DELETE CASCADE;

--
-- Name: feed_curtidas feed_curtidas_post_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.feed_curtidas
    ADD CONSTRAINT feed_curtidas_post_id_fkey FOREIGN KEY (post_id) REFERENCES public.feed_publicacoes(id) ON DELETE CASCADE;

--
-- Name: feed_curtidas feed_curtidas_usuario_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.feed_curtidas
    ADD CONSTRAINT feed_curtidas_usuario_id_fkey FOREIGN KEY (usuario_id) REFERENCES public.usuarios(id) ON DELETE CASCADE;

--
-- Name: feed_links feed_links_post_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.feed_links
    ADD CONSTRAINT feed_links_post_id_fkey FOREIGN KEY (post_id) REFERENCES public.feed_publicacoes(id) ON DELETE CASCADE;

--
-- Name: feed_midias feed_midias_post_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.feed_midias
    ADD CONSTRAINT feed_midias_post_id_fkey FOREIGN KEY (post_id) REFERENCES public.feed_publicacoes(id) ON DELETE CASCADE;

--
-- Name: feed_noticias feed_noticias_autor_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.feed_noticias
    ADD CONSTRAINT feed_noticias_autor_id_fkey FOREIGN KEY (autor_id) REFERENCES public.usuarios(id);

--
-- Name: feed_noticias feed_noticias_polo_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.feed_noticias
    ADD CONSTRAINT feed_noticias_polo_id_fkey FOREIGN KEY (polo_id) REFERENCES public.polos(id);

--
-- Name: feed_posts feed_posts_autor_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.feed_posts
    ADD CONSTRAINT feed_posts_autor_id_fkey FOREIGN KEY (autor_id) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: feed_publicacoes feed_publicacoes_autor_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.feed_publicacoes
    ADD CONSTRAINT feed_publicacoes_autor_id_fkey FOREIGN KEY (autor_id) REFERENCES public.usuarios(id) ON DELETE CASCADE;

--
-- Name: feed_publicacoes feed_publicacoes_escola_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.feed_publicacoes
    ADD CONSTRAINT feed_publicacoes_escola_id_fkey FOREIGN KEY (escola_id) REFERENCES public.escolas(id) ON DELETE SET NULL;

--
-- Name: feed_publicacoes feed_publicacoes_polo_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.feed_publicacoes
    ADD CONSTRAINT feed_publicacoes_polo_id_fkey FOREIGN KEY (polo_id) REFERENCES public.polos(id) ON DELETE SET NULL;

--
-- Name: ava_capitulos fk_ava_capitulos_treinamento; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.ava_capitulos
    ADD CONSTRAINT fk_ava_capitulos_treinamento FOREIGN KEY (treinamento_id) REFERENCES public.ava_treinamentos(id) ON DELETE CASCADE;

--
-- Name: licencas_alunos fk_licencas_alunos_disciplina; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.licencas_alunos
    ADD CONSTRAINT fk_licencas_alunos_disciplina FOREIGN KEY (materia_id) REFERENCES public.disciplinas(id) ON DELETE RESTRICT;

--
-- Name: licencas_estoque fk_licencas_estoque_disciplina; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.licencas_estoque
    ADD CONSTRAINT fk_licencas_estoque_disciplina FOREIGN KEY (materia_id) REFERENCES public.disciplinas(id) ON DELETE RESTRICT;

--
-- Name: licencas_movimentacoes fk_licencas_mov_disciplina; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.licencas_movimentacoes
    ADD CONSTRAINT fk_licencas_mov_disciplina FOREIGN KEY (materia_id) REFERENCES public.disciplinas(id) ON DELETE RESTRICT;

--
-- Name: gam_conquistas_usuario gam_conquistas_usuario_conquista_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.gam_conquistas_usuario
    ADD CONSTRAINT gam_conquistas_usuario_conquista_id_fkey FOREIGN KEY (conquista_id) REFERENCES public.gam_conquistas(id) ON DELETE CASCADE;

--
-- Name: gam_conquistas_usuario gam_conquistas_usuario_usuario_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.gam_conquistas_usuario
    ADD CONSTRAINT gam_conquistas_usuario_usuario_id_fkey FOREIGN KEY (usuario_id) REFERENCES public.usuarios(id) ON DELETE CASCADE;

--
-- Name: gam_eventos_xp gam_eventos_xp_curso_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.gam_eventos_xp
    ADD CONSTRAINT gam_eventos_xp_curso_id_fkey FOREIGN KEY (curso_id) REFERENCES public.cursos(id) ON DELETE SET NULL;

--
-- Name: gam_eventos_xp gam_eventos_xp_usuario_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.gam_eventos_xp
    ADD CONSTRAINT gam_eventos_xp_usuario_id_fkey FOREIGN KEY (usuario_id) REFERENCES public.usuarios(id) ON DELETE CASCADE;

--
-- Name: gam_streak gam_streak_usuario_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.gam_streak
    ADD CONSTRAINT gam_streak_usuario_id_fkey FOREIGN KEY (usuario_id) REFERENCES public.usuarios(id) ON DELETE CASCADE;

--
-- Name: gateway_clientes gateway_clientes_aluno_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.gateway_clientes
    ADD CONSTRAINT gateway_clientes_aluno_id_fkey FOREIGN KEY (aluno_id) REFERENCES public.alunos(id) ON DELETE CASCADE;

--
-- Name: gateway_clientes gateway_clientes_polo_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.gateway_clientes
    ADD CONSTRAINT gateway_clientes_polo_id_fkey FOREIGN KEY (polo_id) REFERENCES public.polos(id) ON DELETE CASCADE;

--
-- Name: gateways_config gateways_config_atualizado_por_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.gateways_config
    ADD CONSTRAINT gateways_config_atualizado_por_fkey FOREIGN KEY (atualizado_por) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: historico_unificado historico_unificado_aluno_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.historico_unificado
    ADD CONSTRAINT historico_unificado_aluno_id_fkey FOREIGN KEY (aluno_id) REFERENCES public.alunos(id) ON DELETE CASCADE;

--
-- Name: historico_unificado historico_unificado_disciplina_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.historico_unificado
    ADD CONSTRAINT historico_unificado_disciplina_id_fkey FOREIGN KEY (disciplina_id) REFERENCES public.disciplinas(id) ON DELETE SET NULL;

--
-- Name: lembretes lembretes_perfil_destino_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.lembretes
    ADD CONSTRAINT lembretes_perfil_destino_fkey FOREIGN KEY (perfil_destino) REFERENCES public.perfis(id) ON DELETE SET NULL;

--
-- Name: lembretes lembretes_usuario_destino_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.lembretes
    ADD CONSTRAINT lembretes_usuario_destino_id_fkey FOREIGN KEY (usuario_destino_id) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: licencas_alunos licencas_alunos_aluno_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.licencas_alunos
    ADD CONSTRAINT licencas_alunos_aluno_id_fkey FOREIGN KEY (aluno_id) REFERENCES public.alunos(id);

--
-- Name: licencas_alunos licencas_alunos_escola_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.licencas_alunos
    ADD CONSTRAINT licencas_alunos_escola_id_fkey FOREIGN KEY (escola_id) REFERENCES public.escolas(id);

--
-- Name: licencas_alunos licencas_alunos_movimentacao_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.licencas_alunos
    ADD CONSTRAINT licencas_alunos_movimentacao_id_fkey FOREIGN KEY (movimentacao_id) REFERENCES public.licencas_movimentacoes(id);

--
-- Name: licencas_alunos licencas_alunos_polo_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.licencas_alunos
    ADD CONSTRAINT licencas_alunos_polo_id_fkey FOREIGN KEY (polo_id) REFERENCES public.polos(id);

--
-- Name: licencas_atribuidas licencas_atribuidas_aluno_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.licencas_atribuidas
    ADD CONSTRAINT licencas_atribuidas_aluno_id_fkey FOREIGN KEY (aluno_id) REFERENCES public.alunos(id) ON DELETE SET NULL;

--
-- Name: licencas_atribuidas licencas_atribuidas_atribuido_por_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.licencas_atribuidas
    ADD CONSTRAINT licencas_atribuidas_atribuido_por_fkey FOREIGN KEY (atribuido_por) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: licencas_atribuidas licencas_atribuidas_disciplina_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.licencas_atribuidas
    ADD CONSTRAINT licencas_atribuidas_disciplina_id_fkey FOREIGN KEY (disciplina_id) REFERENCES public.disciplinas(id) ON DELETE SET NULL;

--
-- Name: licencas_atribuidas licencas_atribuidas_escola_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.licencas_atribuidas
    ADD CONSTRAINT licencas_atribuidas_escola_id_fkey FOREIGN KEY (escola_id) REFERENCES public.escolas(id) ON DELETE SET NULL;

--
-- Name: licencas_atribuidas licencas_atribuidas_polo_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.licencas_atribuidas
    ADD CONSTRAINT licencas_atribuidas_polo_id_fkey FOREIGN KEY (polo_id) REFERENCES public.polos(id) ON DELETE SET NULL;

--
-- Name: licencas_estoque licencas_estoque_escola_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.licencas_estoque
    ADD CONSTRAINT licencas_estoque_escola_id_fkey FOREIGN KEY (escola_id) REFERENCES public.escolas(id);

--
-- Name: licencas_estoque licencas_estoque_polo_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.licencas_estoque
    ADD CONSTRAINT licencas_estoque_polo_id_fkey FOREIGN KEY (polo_id) REFERENCES public.polos(id);

--
-- Name: licencas_movimentacoes licencas_movimentacoes_actor_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.licencas_movimentacoes
    ADD CONSTRAINT licencas_movimentacoes_actor_id_fkey FOREIGN KEY (actor_id) REFERENCES public.usuarios(id);

--
-- Name: licencas_movimentacoes licencas_movimentacoes_aluno_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.licencas_movimentacoes
    ADD CONSTRAINT licencas_movimentacoes_aluno_id_fkey FOREIGN KEY (aluno_id) REFERENCES public.alunos(id);

--
-- Name: licencas_movimentacoes licencas_movimentacoes_escola_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.licencas_movimentacoes
    ADD CONSTRAINT licencas_movimentacoes_escola_id_fkey FOREIGN KEY (escola_id) REFERENCES public.escolas(id);

--
-- Name: licencas_movimentacoes licencas_movimentacoes_polo_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.licencas_movimentacoes
    ADD CONSTRAINT licencas_movimentacoes_polo_id_fkey FOREIGN KEY (polo_id) REFERENCES public.polos(id);

--
-- Name: login_tentativas login_tentativas_usuario_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.login_tentativas
    ADD CONSTRAINT login_tentativas_usuario_id_fkey FOREIGN KEY (usuario_id) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: logs_auditoria logs_auditoria_usuario_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.logs_auditoria
    ADD CONSTRAINT logs_auditoria_usuario_id_fkey FOREIGN KEY (usuario_id) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: matriculas_ead matriculas_ead_aluno_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.matriculas_ead
    ADD CONSTRAINT matriculas_ead_aluno_id_fkey FOREIGN KEY (aluno_id) REFERENCES public.alunos(id) ON DELETE CASCADE;

--
-- Name: matriculas_ead matriculas_ead_cancelada_por_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.matriculas_ead
    ADD CONSTRAINT matriculas_ead_cancelada_por_fkey FOREIGN KEY (cancelada_por) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: matriculas_ead matriculas_ead_criado_por_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.matriculas_ead
    ADD CONSTRAINT matriculas_ead_criado_por_fkey FOREIGN KEY (criado_por) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: matriculas_ead matriculas_ead_curso_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.matriculas_ead
    ADD CONSTRAINT matriculas_ead_curso_id_fkey FOREIGN KEY (curso_id) REFERENCES public.cursos(id) ON DELETE SET NULL;

--
-- Name: matriculas_ead matriculas_ead_turma_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.matriculas_ead
    ADD CONSTRAINT matriculas_ead_turma_id_fkey FOREIGN KEY (turma_id) REFERENCES public.turmas(id) ON DELETE SET NULL;

--
-- Name: mensagens mensagens_conversa_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.mensagens
    ADD CONSTRAINT mensagens_conversa_id_fkey FOREIGN KEY (conversa_id) REFERENCES public.conversas(id) ON DELETE CASCADE;

--
-- Name: mensagens mensagens_remetente_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.mensagens
    ADD CONSTRAINT mensagens_remetente_id_fkey FOREIGN KEY (remetente_id) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: notas notas_aluno_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notas
    ADD CONSTRAINT notas_aluno_id_fkey FOREIGN KEY (aluno_id) REFERENCES public.alunos(id) ON DELETE CASCADE;

--
-- Name: notas notas_disciplina_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notas
    ADD CONSTRAINT notas_disciplina_id_fkey FOREIGN KEY (disciplina_id) REFERENCES public.disciplinas(id) ON DELETE SET NULL;

--
-- Name: notas notas_lancado_por_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notas
    ADD CONSTRAINT notas_lancado_por_fkey FOREIGN KEY (lancado_por) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: notas_prestacao_contas notas_prestacao_contas_emitida_por_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notas_prestacao_contas
    ADD CONSTRAINT notas_prestacao_contas_emitida_por_fkey FOREIGN KEY (emitida_por) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: notas_prestacao_contas notas_prestacao_contas_escola_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notas_prestacao_contas
    ADD CONSTRAINT notas_prestacao_contas_escola_id_fkey FOREIGN KEY (escola_id) REFERENCES public.escolas(id) ON DELETE CASCADE;

--
-- Name: notas_prestacao_contas notas_prestacao_contas_polo_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notas_prestacao_contas
    ADD CONSTRAINT notas_prestacao_contas_polo_id_fkey FOREIGN KEY (polo_id) REFERENCES public.polos(id) ON DELETE CASCADE;

--
-- Name: notas_prestacao_contas notas_prestacao_contas_repasse_confirmado_por_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notas_prestacao_contas
    ADD CONSTRAINT notas_prestacao_contas_repasse_confirmado_por_fkey FOREIGN KEY (repasse_confirmado_por) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: notas_prestacao_contas notas_prestacao_contas_solicitacao_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notas_prestacao_contas
    ADD CONSTRAINT notas_prestacao_contas_solicitacao_id_fkey FOREIGN KEY (solicitacao_id) REFERENCES public.solicitacoes_unidade(id) ON DELETE CASCADE;

--
-- Name: notas notas_turma_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notas
    ADD CONSTRAINT notas_turma_id_fkey FOREIGN KEY (turma_id) REFERENCES public.turmas(id) ON DELETE SET NULL;

--
-- Name: notificacoes notificacoes_destino_escola_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notificacoes
    ADD CONSTRAINT notificacoes_destino_escola_id_fkey FOREIGN KEY (destino_escola_id) REFERENCES public.escolas(id) ON DELETE CASCADE;

--
-- Name: notificacoes notificacoes_destino_polo_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notificacoes
    ADD CONSTRAINT notificacoes_destino_polo_id_fkey FOREIGN KEY (destino_polo_id) REFERENCES public.polos(id) ON DELETE CASCADE;

--
-- Name: notificacoes notificacoes_usuario_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.notificacoes
    ADD CONSTRAINT notificacoes_usuario_id_fkey FOREIGN KEY (usuario_id) REFERENCES public.usuarios(id) ON DELETE CASCADE;

--
-- Name: pagamentos pagamentos_aluno_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.pagamentos
    ADD CONSTRAINT pagamentos_aluno_id_fkey FOREIGN KEY (aluno_id) REFERENCES public.alunos(id) ON DELETE SET NULL;

--
-- Name: pagamentos pagamentos_compra_disciplina_ead_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.pagamentos
    ADD CONSTRAINT pagamentos_compra_disciplina_ead_id_fkey FOREIGN KEY (compra_disciplina_ead_id) REFERENCES public.compras_disciplina_ead(id) ON DELETE SET NULL;

--
-- Name: pagamentos pagamentos_escola_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.pagamentos
    ADD CONSTRAINT pagamentos_escola_id_fkey FOREIGN KEY (escola_id) REFERENCES public.escolas(id) ON DELETE SET NULL;

--
-- Name: pagamentos pagamentos_pedido_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.pagamentos
    ADD CONSTRAINT pagamentos_pedido_id_fkey FOREIGN KEY (pedido_id) REFERENCES public.pedidos(id) ON DELETE SET NULL;

--
-- Name: pagamentos pagamentos_polo_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.pagamentos
    ADD CONSTRAINT pagamentos_polo_id_fkey FOREIGN KEY (polo_id) REFERENCES public.polos(id) ON DELETE SET NULL;

--
-- Name: password_reset password_reset_usuario_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.password_reset
    ADD CONSTRAINT password_reset_usuario_id_fkey FOREIGN KEY (usuario_id) REFERENCES public.usuarios(id) ON DELETE CASCADE;

--
-- Name: pedidos pedidos_aluno_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.pedidos
    ADD CONSTRAINT pedidos_aluno_id_fkey FOREIGN KEY (aluno_id) REFERENCES public.alunos(id) ON DELETE SET NULL;

--
-- Name: pedidos pedidos_cupom_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.pedidos
    ADD CONSTRAINT pedidos_cupom_id_fkey FOREIGN KEY (cupom_id) REFERENCES public.cupons(id) ON DELETE SET NULL;

--
-- Name: pedidos pedidos_escola_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.pedidos
    ADD CONSTRAINT pedidos_escola_id_fkey FOREIGN KEY (escola_id) REFERENCES public.escolas(id) ON DELETE SET NULL;

--
-- Name: pedidos_itens pedidos_itens_disciplina_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.pedidos_itens
    ADD CONSTRAINT pedidos_itens_disciplina_id_fkey FOREIGN KEY (disciplina_id) REFERENCES public.disciplinas(id) ON DELETE SET NULL;

--
-- Name: pedidos_itens pedidos_itens_pedido_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.pedidos_itens
    ADD CONSTRAINT pedidos_itens_pedido_id_fkey FOREIGN KEY (pedido_id) REFERENCES public.pedidos(id) ON DELETE CASCADE;

--
-- Name: pedidos_itens pedidos_itens_produto_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.pedidos_itens
    ADD CONSTRAINT pedidos_itens_produto_id_fkey FOREIGN KEY (produto_id) REFERENCES public.produtos(id) ON DELETE SET NULL;

--
-- Name: pedidos pedidos_polo_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.pedidos
    ADD CONSTRAINT pedidos_polo_id_fkey FOREIGN KEY (polo_id) REFERENCES public.polos(id) ON DELETE SET NULL;

--
-- Name: pedidos pedidos_solicitante_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.pedidos
    ADD CONSTRAINT pedidos_solicitante_id_fkey FOREIGN KEY (solicitante_id) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: pedidos_status_historico pedidos_status_historico_pedido_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.pedidos_status_historico
    ADD CONSTRAINT pedidos_status_historico_pedido_id_fkey FOREIGN KEY (pedido_id) REFERENCES public.pedidos(id) ON DELETE CASCADE;

--
-- Name: pedidos_status_historico pedidos_status_historico_usuario_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.pedidos_status_historico
    ADD CONSTRAINT pedidos_status_historico_usuario_id_fkey FOREIGN KEY (usuario_id) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: pedidos_troca_itens pedidos_troca_itens_disciplina_devolver_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.pedidos_troca_itens
    ADD CONSTRAINT pedidos_troca_itens_disciplina_devolver_id_fkey FOREIGN KEY (disciplina_devolver_id) REFERENCES public.disciplinas(id);

--
-- Name: pedidos_troca_itens pedidos_troca_itens_disciplina_receber_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.pedidos_troca_itens
    ADD CONSTRAINT pedidos_troca_itens_disciplina_receber_id_fkey FOREIGN KEY (disciplina_receber_id) REFERENCES public.disciplinas(id);

--
-- Name: pedidos_troca_itens pedidos_troca_itens_pedido_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.pedidos_troca_itens
    ADD CONSTRAINT pedidos_troca_itens_pedido_id_fkey FOREIGN KEY (pedido_id) REFERENCES public.pedidos(id) ON DELETE CASCADE;

--
-- Name: polos polos_coordenador_usuario_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.polos
    ADD CONSTRAINT polos_coordenador_usuario_id_fkey FOREIGN KEY (coordenador_usuario_id) REFERENCES public.usuarios(id);

--
-- Name: presencas presencas_aluno_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.presencas
    ADD CONSTRAINT presencas_aluno_id_fkey FOREIGN KEY (aluno_id) REFERENCES public.alunos(id) ON DELETE CASCADE;

--
-- Name: presencas presencas_professor_disciplina_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.presencas
    ADD CONSTRAINT presencas_professor_disciplina_id_fkey FOREIGN KEY (professor_disciplina_id) REFERENCES public.professor_disciplinas(id) ON DELETE SET NULL;

--
-- Name: produtos produtos_disciplina_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.produtos
    ADD CONSTRAINT produtos_disciplina_id_fkey FOREIGN KEY (disciplina_id) REFERENCES public.disciplinas(id) ON DELETE SET NULL;

--
-- Name: professor_disciplina_vinculos professor_disciplina_vinculos_disciplina_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.professor_disciplina_vinculos
    ADD CONSTRAINT professor_disciplina_vinculos_disciplina_id_fkey FOREIGN KEY (disciplina_id) REFERENCES public.disciplinas(id) ON DELETE CASCADE;

--
-- Name: professor_disciplina_vinculos professor_disciplina_vinculos_professor_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.professor_disciplina_vinculos
    ADD CONSTRAINT professor_disciplina_vinculos_professor_id_fkey FOREIGN KEY (professor_id) REFERENCES public.professores(id) ON DELETE CASCADE;

--
-- Name: professor_disciplinas professor_disciplinas_disciplina_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.professor_disciplinas
    ADD CONSTRAINT professor_disciplinas_disciplina_id_fkey FOREIGN KEY (disciplina_id) REFERENCES public.disciplinas(id) ON DELETE CASCADE;

--
-- Name: professor_disciplinas professor_disciplinas_professor_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.professor_disciplinas
    ADD CONSTRAINT professor_disciplinas_professor_id_fkey FOREIGN KEY (professor_id) REFERENCES public.professores(id) ON DELETE CASCADE;

--
-- Name: professor_disciplinas professor_disciplinas_turma_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.professor_disciplinas
    ADD CONSTRAINT professor_disciplinas_turma_id_fkey FOREIGN KEY (turma_id) REFERENCES public.turmas(id) ON DELETE SET NULL;

--
-- Name: professor_lotacoes professor_lotacoes_criado_por_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.professor_lotacoes
    ADD CONSTRAINT professor_lotacoes_criado_por_fkey FOREIGN KEY (criado_por) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: professor_lotacoes professor_lotacoes_escola_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.professor_lotacoes
    ADD CONSTRAINT professor_lotacoes_escola_id_fkey FOREIGN KEY (escola_id) REFERENCES public.escolas(id) ON DELETE CASCADE;

--
-- Name: professor_lotacoes professor_lotacoes_polo_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.professor_lotacoes
    ADD CONSTRAINT professor_lotacoes_polo_id_fkey FOREIGN KEY (polo_id) REFERENCES public.polos(id) ON DELETE CASCADE;

--
-- Name: professor_lotacoes professor_lotacoes_professor_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.professor_lotacoes
    ADD CONSTRAINT professor_lotacoes_professor_id_fkey FOREIGN KEY (professor_id) REFERENCES public.professores(id) ON DELETE CASCADE;

--
-- Name: professor_materiais professor_materiais_aula_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.professor_materiais
    ADD CONSTRAINT professor_materiais_aula_id_fkey FOREIGN KEY (aula_id) REFERENCES public.aulas_ministradas(id) ON DELETE SET NULL;

--
-- Name: professor_materiais professor_materiais_professor_disciplina_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.professor_materiais
    ADD CONSTRAINT professor_materiais_professor_disciplina_id_fkey FOREIGN KEY (professor_disciplina_id) REFERENCES public.professor_disciplinas(id) ON DELETE CASCADE;

--
-- Name: professores professores_escola_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.professores
    ADD CONSTRAINT professores_escola_id_fkey FOREIGN KEY (escola_id) REFERENCES public.escolas(id) ON DELETE SET NULL;

--
-- Name: professores professores_polo_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.professores
    ADD CONSTRAINT professores_polo_id_fkey FOREIGN KEY (polo_id) REFERENCES public.polos(id) ON DELETE SET NULL;

--
-- Name: professores professores_usuario_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.professores
    ADD CONSTRAINT professores_usuario_id_fkey FOREIGN KEY (usuario_id) REFERENCES public.usuarios(id) ON DELETE CASCADE;

--
-- Name: refresh_tokens refresh_tokens_usuario_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.refresh_tokens
    ADD CONSTRAINT refresh_tokens_usuario_id_fkey FOREIGN KEY (usuario_id) REFERENCES public.usuarios(id) ON DELETE CASCADE;

--
-- Name: regras_pagamento regras_pagamento_aplica_polo_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.regras_pagamento
    ADD CONSTRAINT regras_pagamento_aplica_polo_id_fkey FOREIGN KEY (aplica_polo_id) REFERENCES public.polos(id) ON DELETE CASCADE;

--
-- Name: requisicoes_troca requisicoes_troca_aluno_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.requisicoes_troca
    ADD CONSTRAINT requisicoes_troca_aluno_id_fkey FOREIGN KEY (aluno_id) REFERENCES public.alunos(id);

--
-- Name: requisicoes_troca requisicoes_troca_polo_destino_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.requisicoes_troca
    ADD CONSTRAINT requisicoes_troca_polo_destino_id_fkey FOREIGN KEY (polo_destino_id) REFERENCES public.polos(id);

--
-- Name: requisicoes_troca requisicoes_troca_polo_origem_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.requisicoes_troca
    ADD CONSTRAINT requisicoes_troca_polo_origem_id_fkey FOREIGN KEY (polo_origem_id) REFERENCES public.polos(id);

--
-- Name: requisicoes_troca requisicoes_troca_solicitado_por_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.requisicoes_troca
    ADD CONSTRAINT requisicoes_troca_solicitado_por_fkey FOREIGN KEY (solicitado_por) REFERENCES public.usuarios(id);

--
-- Name: solicitacoes_transferencia solicitacoes_transferencia_aluno_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.solicitacoes_transferencia
    ADD CONSTRAINT solicitacoes_transferencia_aluno_id_fkey FOREIGN KEY (aluno_id) REFERENCES public.alunos(id) ON DELETE SET NULL;

--
-- Name: solicitacoes_transferencia solicitacoes_transferencia_escola_destino_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.solicitacoes_transferencia
    ADD CONSTRAINT solicitacoes_transferencia_escola_destino_id_fkey FOREIGN KEY (escola_destino_id) REFERENCES public.escolas(id) ON DELETE SET NULL;

--
-- Name: solicitacoes_transferencia solicitacoes_transferencia_escola_origem_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.solicitacoes_transferencia
    ADD CONSTRAINT solicitacoes_transferencia_escola_origem_id_fkey FOREIGN KEY (escola_origem_id) REFERENCES public.escolas(id) ON DELETE SET NULL;

--
-- Name: solicitacoes_transferencia solicitacoes_transferencia_polo_destino_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.solicitacoes_transferencia
    ADD CONSTRAINT solicitacoes_transferencia_polo_destino_id_fkey FOREIGN KEY (polo_destino_id) REFERENCES public.polos(id) ON DELETE SET NULL;

--
-- Name: solicitacoes_transferencia solicitacoes_transferencia_polo_origem_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.solicitacoes_transferencia
    ADD CONSTRAINT solicitacoes_transferencia_polo_origem_id_fkey FOREIGN KEY (polo_origem_id) REFERENCES public.polos(id) ON DELETE SET NULL;

--
-- Name: solicitacoes_transferencia solicitacoes_transferencia_resolvido_por_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.solicitacoes_transferencia
    ADD CONSTRAINT solicitacoes_transferencia_resolvido_por_fkey FOREIGN KEY (resolvido_por) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: solicitacoes_transferencia solicitacoes_transferencia_solicitado_por_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.solicitacoes_transferencia
    ADD CONSTRAINT solicitacoes_transferencia_solicitado_por_fkey FOREIGN KEY (solicitado_por) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: solicitacoes_unidade solicitacoes_unidade_escola_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.solicitacoes_unidade
    ADD CONSTRAINT solicitacoes_unidade_escola_id_fkey FOREIGN KEY (escola_id) REFERENCES public.escolas(id) ON DELETE CASCADE;

--
-- Name: solicitacoes_unidade_itens solicitacoes_unidade_itens_disciplina_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.solicitacoes_unidade_itens
    ADD CONSTRAINT solicitacoes_unidade_itens_disciplina_id_fkey FOREIGN KEY (disciplina_id) REFERENCES public.disciplinas(id) ON DELETE RESTRICT;

--
-- Name: solicitacoes_unidade_itens solicitacoes_unidade_itens_solicitacao_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.solicitacoes_unidade_itens
    ADD CONSTRAINT solicitacoes_unidade_itens_solicitacao_id_fkey FOREIGN KEY (solicitacao_id) REFERENCES public.solicitacoes_unidade(id) ON DELETE CASCADE;

--
-- Name: solicitacoes_unidade solicitacoes_unidade_polo_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.solicitacoes_unidade
    ADD CONSTRAINT solicitacoes_unidade_polo_id_fkey FOREIGN KEY (polo_id) REFERENCES public.polos(id) ON DELETE CASCADE;

--
-- Name: solicitacoes_unidade solicitacoes_unidade_resolvido_por_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.solicitacoes_unidade
    ADD CONSTRAINT solicitacoes_unidade_resolvido_por_fkey FOREIGN KEY (resolvido_por) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: solicitacoes_unidade solicitacoes_unidade_solicitante_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.solicitacoes_unidade
    ADD CONSTRAINT solicitacoes_unidade_solicitante_id_fkey FOREIGN KEY (solicitante_id) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: treinamentos_inscricoes treinamentos_inscricoes_professor_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.treinamentos_inscricoes
    ADD CONSTRAINT treinamentos_inscricoes_professor_id_fkey FOREIGN KEY (professor_id) REFERENCES public.professores(id);

--
-- Name: treinamentos_inscricoes treinamentos_inscricoes_treinamento_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.treinamentos_inscricoes
    ADD CONSTRAINT treinamentos_inscricoes_treinamento_id_fkey FOREIGN KEY (treinamento_id) REFERENCES public.treinamentos(id);

--
-- Name: turma_alunos turma_alunos_aluno_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.turma_alunos
    ADD CONSTRAINT turma_alunos_aluno_id_fkey FOREIGN KEY (aluno_id) REFERENCES public.alunos(id) ON DELETE CASCADE;

--
-- Name: turma_alunos turma_alunos_turma_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.turma_alunos
    ADD CONSTRAINT turma_alunos_turma_id_fkey FOREIGN KEY (turma_id) REFERENCES public.turmas(id) ON DELETE CASCADE;

--
-- Name: turmas turmas_cancelada_por_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.turmas
    ADD CONSTRAINT turmas_cancelada_por_fkey FOREIGN KEY (cancelada_por) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: turmas turmas_concluida_por_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.turmas
    ADD CONSTRAINT turmas_concluida_por_fkey FOREIGN KEY (concluida_por) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: turmas turmas_curso_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.turmas
    ADD CONSTRAINT turmas_curso_id_fkey FOREIGN KEY (curso_id) REFERENCES public.cursos(id) ON DELETE SET NULL;

--
-- Name: turmas turmas_escola_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.turmas
    ADD CONSTRAINT turmas_escola_id_fkey FOREIGN KEY (escola_id) REFERENCES public.escolas(id) ON DELETE SET NULL;

--
-- Name: turmas turmas_polo_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.turmas
    ADD CONSTRAINT turmas_polo_id_fkey FOREIGN KEY (polo_id) REFERENCES public.polos(id) ON DELETE SET NULL;

--
-- Name: turmas turmas_responsavel_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.turmas
    ADD CONSTRAINT turmas_responsavel_id_fkey FOREIGN KEY (responsavel_id) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: usuario_permissoes usuario_permissoes_permissao_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.usuario_permissoes
    ADD CONSTRAINT usuario_permissoes_permissao_id_fkey FOREIGN KEY (permissao_id) REFERENCES public.permissoes(id) ON DELETE CASCADE;

--
-- Name: usuario_permissoes usuario_permissoes_usuario_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.usuario_permissoes
    ADD CONSTRAINT usuario_permissoes_usuario_id_fkey FOREIGN KEY (usuario_id) REFERENCES public.usuarios(id) ON DELETE CASCADE;

--
-- Name: usuarios usuarios_escola_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.usuarios
    ADD CONSTRAINT usuarios_escola_id_fkey FOREIGN KEY (escola_id) REFERENCES public.escolas(id) ON DELETE SET NULL;

--
-- Name: usuarios usuarios_inativado_por_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.usuarios
    ADD CONSTRAINT usuarios_inativado_por_fkey FOREIGN KEY (inativado_por) REFERENCES public.usuarios(id) ON DELETE SET NULL;

--
-- Name: usuarios usuarios_perfil_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.usuarios
    ADD CONSTRAINT usuarios_perfil_id_fkey FOREIGN KEY (perfil_id) REFERENCES public.perfis(id) ON DELETE SET NULL;

--
-- Name: usuarios usuarios_polo_id_fkey; Type: FK CONSTRAINT; Schema: public; Owner: -
--

ALTER TABLE ONLY public.usuarios
    ADD CONSTRAINT usuarios_polo_id_fkey FOREIGN KEY (polo_id) REFERENCES public.polos(id) ON DELETE SET NULL;

--
-- Name: usuario_escolas; Type: TABLE; Schema: public; Owner: -
-- Usuário Polo que também atua como Escola (migração 043).
--

CREATE TABLE public.usuario_escolas (
    id uuid DEFAULT gen_random_uuid() NOT NULL PRIMARY KEY,
    usuario_id uuid NOT NULL REFERENCES public.usuarios(id) ON DELETE CASCADE,
    escola_id uuid NOT NULL REFERENCES public.escolas(id) ON DELETE CASCADE,
    criado_por uuid REFERENCES public.usuarios(id) ON DELETE SET NULL,
    criado_em timestamp with time zone DEFAULT now(),
    CONSTRAINT uq_usuario_escolas UNIQUE (usuario_id, escola_id)
);

CREATE INDEX idx_usuario_escolas_escola ON public.usuario_escolas USING btree (escola_id);

--
-- Name: aulas_ao_vivo; Type: TABLE; Schema: public; Owner: -
-- Aulas ao vivo (migrações 043_ao_vivo e 045): de turma ou abertas a todos (publico = 'todos', só Admin).
--

CREATE TABLE public.aulas_ao_vivo (
    id uuid DEFAULT gen_random_uuid() NOT NULL PRIMARY KEY,
    professor_disciplina_id uuid REFERENCES public.professor_disciplinas(id) ON DELETE CASCADE,
    turma_id uuid REFERENCES public.turmas(id) ON DELETE CASCADE,
    disciplina_id uuid NOT NULL REFERENCES public.disciplinas(id) ON DELETE CASCADE,
    professor_id uuid REFERENCES public.professores(id) ON DELETE CASCADE,
    criado_por uuid REFERENCES public.usuarios(id) ON DELETE SET NULL,
    titulo character varying(200) NOT NULL,
    status character varying(12) DEFAULT 'preparando'::character varying NOT NULL
        CONSTRAINT aulas_ao_vivo_status_check CHECK (status IN ('preparando', 'ao_vivo', 'encerrada')),
    youtube_url text,
    iniciada_em timestamp with time zone,
    encerrada_em timestamp with time zone,
    criado_em timestamp with time zone DEFAULT now() NOT NULL,
    atualizado_em timestamp with time zone DEFAULT now() NOT NULL,
    publico character varying(8) DEFAULT 'turma'::character varying NOT NULL,
    ava_aula_id uuid REFERENCES public.ava_aulas(id) ON DELETE SET NULL,
    CONSTRAINT ck_aulas_ao_vivo_publico CHECK (
        (publico = 'turma' AND professor_disciplina_id IS NOT NULL AND turma_id IS NOT NULL
            AND professor_id IS NOT NULL)
        OR publico = 'todos')
);

CREATE INDEX idx_aulas_ao_vivo_turma_status ON public.aulas_ao_vivo USING btree (turma_id, status);
CREATE INDEX idx_aulas_ao_vivo_professor ON public.aulas_ao_vivo USING btree (professor_id, criado_em DESC);
CREATE UNIQUE INDEX uq_aulas_ao_vivo_turma_no_ar ON public.aulas_ao_vivo USING btree (turma_id)
    WHERE status = 'ao_vivo';
CREATE UNIQUE INDEX uq_aulas_ao_vivo_aberta_no_ar ON public.aulas_ao_vivo USING btree ((true))
    WHERE publico = 'todos' AND status = 'ao_vivo';

CREATE TABLE public.ao_vivo_slides (
    id uuid DEFAULT gen_random_uuid() NOT NULL PRIMARY KEY,
    turma_id uuid REFERENCES public.turmas(id) ON DELETE CASCADE,
    enviado_por uuid REFERENCES public.usuarios(id) ON DELETE SET NULL,
    nome character varying(255) NOT NULL,
    arquivo_url text NOT NULL,
    arquivo_pathname character varying(200) NOT NULL,
    tamanho integer NOT NULL,
    paginas integer,
    criado_em timestamp with time zone DEFAULT now() NOT NULL
);

CREATE INDEX idx_ao_vivo_slides_turma ON public.ao_vivo_slides USING btree (turma_id, criado_em DESC);

--
-- Name: avisos_popup_disparos_chat; Type: TABLE; Schema: public; Owner: -
-- Histórico de envios de Avisos Pop-up no Chat (migração 045).
--

CREATE TABLE public.avisos_popup_disparos_chat (
    id uuid DEFAULT gen_random_uuid() NOT NULL PRIMARY KEY,
    aviso_id uuid NOT NULL REFERENCES public.avisos_popup(id) ON DELETE CASCADE,
    enviado_por uuid REFERENCES public.usuarios(id) ON DELETE SET NULL,
    enviado_em timestamp with time zone DEFAULT now() NOT NULL,
    total integer DEFAULT 0 NOT NULL,
    enviados integer DEFAULT 0 NOT NULL,
    status character varying(12) DEFAULT 'processando'::character varying NOT NULL,
    erro text,
    CONSTRAINT ck_avisos_disparos_status CHECK (status IN ('processando', 'concluido', 'erro'))
);

CREATE INDEX idx_avisos_disparos_chat_aviso ON public.avisos_popup_disparos_chat USING btree (aviso_id, enviado_em DESC);

--
-- PostgreSQL database dump complete
--
