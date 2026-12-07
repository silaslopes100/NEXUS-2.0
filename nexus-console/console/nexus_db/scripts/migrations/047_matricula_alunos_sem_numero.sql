-- Gera o número de matrícula dos alunos que ficaram sem ele (criados pela tela Usuários antes de a matrícula
-- ser automática). Mesmo formato do sistema: <PREFIXO>-<ANO>-<7 dígitos> (seq_matricula_aluno), com o prefixo
-- da marca da instalação (instalacao_config; padrão NX). Nomes qualificados com public.; idempotente.

DO $$
DECLARE
    prefixo text := COALESCE(
        (SELECT config -> 'marca' ->> 'prefixo_codigos' FROM public.instalacao_config WHERE id = 1),
        'NX'
    );
BEGIN
    IF prefixo !~ '^[A-Z]{2,4}$' THEN
        RAISE EXCEPTION 'Prefixo de códigos inválido: %', prefixo;
    END IF;

    -- 1. Usuário com perfil aluno e nenhum registro em alunos: cria o registro com matrícula.
    INSERT INTO public.alunos (id, usuario_id, polo_id, escola_id, modalidade, numero_matricula,
                               status, ultima_movimentacao_em, criado_em, atualizado_em)
    SELECT gen_random_uuid(), u.id, u.polo_id, u.escola_id,
           CASE WHEN u.polo_id IS NULL THEN 'ead' ELSE 'polo' END,
           prefixo || '-' || to_char(now(), 'YYYY') || '-' || lpad(nextval('public.seq_matricula_aluno')::text, 7, '0'),
           'ativo', now(), now(), now()
    FROM public.usuarios u
    JOIN public.perfis p ON p.id = u.perfil_id
    WHERE lower(p.nome) = 'aluno'
      AND NOT EXISTS (SELECT 1 FROM public.alunos a WHERE a.usuario_id = u.id)
    ON CONFLICT (usuario_id) DO NOTHING;

    -- 2. Registro em alunos sem número: preenche.
    UPDATE public.alunos
    SET numero_matricula = prefixo || '-' || to_char(now(), 'YYYY') || '-'
                           || lpad(nextval('public.seq_matricula_aluno')::text, 7, '0'),
        atualizado_em = now()
    WHERE numero_matricula IS NULL OR btrim(numero_matricula) = '';
END $$;
