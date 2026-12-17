-- Fase 2: usuario_perfis acompanha, sozinha, o que já se grava hoje (usuarios.perfil_id/polo_id/escola_id,
-- usuario_escolas e o cadastro docente em professores), e passa a aceitar papéis lançados na ficha do usuário.
-- Nomes qualificados com public.: roda mesmo em sessão sem search_path. Idempotente.
--
--   origem = 'legado'  linha derivada dos dados atuais; os gatilhos abaixo a criam, atualizam e apagam.
--   origem = 'manual'  papel adicional lançado pelo admin (API da ficha); só ele altera ou remove.
--
-- Por que gatilhos: o perfil é gravado em vários lugares (cadastro de usuário, polos/escolas, Corpo Docente,
-- carga do legado). Sincronizar no banco evita linhas velhas em qualquer um desses caminhos, e uma linha de
-- professor velha daria acesso de professor a quem já saiu do Corpo Docente.

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM information_schema.columns
                    WHERE table_schema = 'public' AND table_name = 'usuario_perfis' AND column_name = 'origem') THEN
        -- As linhas que já existem vieram da migração 053 (dados do legado): entram como 'legado'.
        ALTER TABLE public.usuario_perfis ADD COLUMN origem varchar(8) NOT NULL DEFAULT 'legado';
        ALTER TABLE public.usuario_perfis ALTER COLUMN origem SET DEFAULT 'manual';
        ALTER TABLE public.usuario_perfis
            ADD CONSTRAINT ck_usuario_perfis_origem CHECK (origem IN ('legado', 'manual'));
    END IF;
END $$;

-- Papéis que os dados atuais implicam para um usuário.
CREATE OR REPLACE FUNCTION public.papeis_legados(p_usuario uuid)
    RETURNS TABLE (perfil_id uuid, polo_id uuid, escola_id uuid, principal boolean)
    LANGUAGE sql STABLE AS $$
    -- o perfil do usuário é o principal
    SELECT u.perfil_id, u.polo_id, u.escola_id, true
      FROM public.usuarios u
     WHERE u.id = p_usuario AND u.perfil_id IS NOT NULL
    UNION ALL
    -- escolas extras de um usuário polo viram papéis de escola (com o polo da escola)
    SELECT pe.id, e.polo_id, ue.escola_id, false
      FROM public.usuario_escolas ue
      JOIN public.usuarios u ON u.id = ue.usuario_id
      JOIN public.perfis pu ON pu.id = u.perfil_id AND lower(pu.nome) IN ('polo', 'coordenador_polo')
      JOIN public.escolas e ON e.id = ue.escola_id
      JOIN LATERAL (
            SELECT id FROM public.perfis
             WHERE lower(nome) IN ('escola', 'secretario_escola')
             ORDER BY (lower(nome) = 'escola') DESC LIMIT 1
           ) pe ON true
     WHERE ue.usuario_id = p_usuario
    UNION ALL
    -- polo, escola ou admin com cadastro docente ativo também é professor
    SELECT pp.id, NULL::uuid, NULL::uuid, false
      FROM public.usuarios u
      JOIN public.perfis pu ON pu.id = u.perfil_id
           AND lower(pu.nome) IN ('polo', 'coordenador_polo', 'escola', 'secretario_escola', 'admin')
      JOIN LATERAL (SELECT id FROM public.perfis WHERE lower(nome) = 'professor' LIMIT 1) pp ON true
     WHERE u.id = p_usuario
       AND EXISTS (SELECT 1 FROM public.professores pr WHERE pr.usuario_id = u.id AND pr.status = 'ativo')
$$;

-- Deixa as linhas 'legado' do usuário iguais a papeis_legados(). Mexe só nelas, salvo um perfil principal
-- exclusivo (aluno, financeiro, logistica), que não convive com papel nenhum: aí os 'manual' também saem.
CREATE OR REPLACE FUNCTION public.sincronizar_usuario_perfis(p_usuario uuid) RETURNS void
    LANGUAGE plpgsql AS $$
DECLARE
    principal_exclusivo boolean;
BEGIN
    SELECT COALESCE(lower(pf.nome) IN ('aluno', 'financeiro', 'logistica'), false)
      INTO principal_exclusivo
      FROM public.usuarios u LEFT JOIN public.perfis pf ON pf.id = u.perfil_id
     WHERE u.id = p_usuario;
    IF NOT FOUND THEN
        RETURN;  -- usuário já apagado (exclusão em cascata)
    END IF;

    DELETE FROM public.usuario_perfis up
     WHERE up.usuario_id = p_usuario
       AND ((up.origem = 'legado' AND NOT EXISTS (
                SELECT 1 FROM public.papeis_legados(p_usuario) d
                 WHERE d.perfil_id = up.perfil_id
                   AND d.polo_id IS NOT DISTINCT FROM up.polo_id
                   AND d.escola_id IS NOT DISTINCT FROM up.escola_id))
            OR (principal_exclusivo AND up.origem = 'manual'));

    -- Tira a marca de principal de quem deixou de ser, antes de dar a marca a outro (índice único).
    UPDATE public.usuario_perfis up SET principal = false
     WHERE up.usuario_id = p_usuario AND up.principal
       AND NOT EXISTS (
                SELECT 1 FROM public.papeis_legados(p_usuario) d
                 WHERE d.principal AND d.perfil_id = up.perfil_id
                   AND d.polo_id IS NOT DISTINCT FROM up.polo_id
                   AND d.escola_id IS NOT DISTINCT FROM up.escola_id);

    -- O dado atual vale mais que um papel manual igual: a linha passa a ser 'legado'.
    UPDATE public.usuario_perfis up SET origem = 'legado', principal = d.principal
      FROM public.papeis_legados(p_usuario) d
     WHERE up.usuario_id = p_usuario AND d.perfil_id = up.perfil_id
       AND d.polo_id IS NOT DISTINCT FROM up.polo_id
       AND d.escola_id IS NOT DISTINCT FROM up.escola_id
       AND (up.origem <> 'legado' OR up.principal <> d.principal);

    INSERT INTO public.usuario_perfis (usuario_id, perfil_id, polo_id, escola_id, principal, origem)
    SELECT p_usuario, d.perfil_id, d.polo_id, d.escola_id, d.principal, 'legado'
      FROM public.papeis_legados(p_usuario) d
     WHERE NOT EXISTS (SELECT 1 FROM public.usuario_perfis x
                        WHERE x.usuario_id = p_usuario AND x.perfil_id = d.perfil_id
                          AND x.polo_id IS NOT DISTINCT FROM d.polo_id
                          AND x.escola_id IS NOT DISTINCT FROM d.escola_id)
     ORDER BY d.principal DESC;
END;
$$;

CREATE OR REPLACE FUNCTION public.trg_sincronizar_perfis_do_usuario() RETURNS trigger
    LANGUAGE plpgsql AS $$
BEGIN
    PERFORM public.sincronizar_usuario_perfis(NEW.id);
    RETURN NULL;
END;
$$;

-- Tabelas com usuario_id (usuario_escolas e professores): sincroniza o usuário antigo e o novo.
CREATE OR REPLACE FUNCTION public.trg_sincronizar_perfis_por_usuario_id() RETURNS trigger
    LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP IN ('UPDATE', 'DELETE') THEN
        PERFORM public.sincronizar_usuario_perfis(OLD.usuario_id);
    END IF;
    IF TG_OP IN ('INSERT', 'UPDATE') THEN
        PERFORM public.sincronizar_usuario_perfis(NEW.usuario_id);
    END IF;
    RETURN NULL;
END;
$$;

DROP TRIGGER IF EXISTS trg_usuarios_sincroniza_perfis ON public.usuarios;
CREATE TRIGGER trg_usuarios_sincroniza_perfis
    AFTER INSERT OR UPDATE OF perfil_id, polo_id, escola_id ON public.usuarios
    FOR EACH ROW EXECUTE FUNCTION public.trg_sincronizar_perfis_do_usuario();

DROP TRIGGER IF EXISTS trg_usuario_escolas_sincroniza_perfis ON public.usuario_escolas;
CREATE TRIGGER trg_usuario_escolas_sincroniza_perfis
    AFTER INSERT OR UPDATE OR DELETE ON public.usuario_escolas
    FOR EACH ROW EXECUTE FUNCTION public.trg_sincronizar_perfis_por_usuario_id();

DROP TRIGGER IF EXISTS trg_professores_sincroniza_perfis ON public.professores;
CREATE TRIGGER trg_professores_sincroniza_perfis
    AFTER INSERT OR UPDATE OF usuario_id, status OR DELETE ON public.professores
    FOR EACH ROW EXECUTE FUNCTION public.trg_sincronizar_perfis_por_usuario_id();

-- Alinha o que já existe (inclui o admin com cadastro docente, que a 053 não cobria).
SELECT public.sincronizar_usuario_perfis(id) FROM public.usuarios;
