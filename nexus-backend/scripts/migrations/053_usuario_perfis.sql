-- Um usuário pode acumular perfis: polo, escola, professor e admin se combinam; aluno, financeiro e
-- logistica são exclusivos (não acumulam com nada). Cada linha é um papel com o seu próprio escopo.
-- Nomes qualificados com public.: roda mesmo em sessão sem search_path. Idempotente.
--
-- Fase 1 (expandir): a tabela nasce e é preenchida a partir dos dados atuais, mas nada na aplicação lê
-- dela ainda. usuarios.perfil_id/polo_id/escola_id e usuario_escolas continuam valendo até as próximas fases.
--   principal = perfil que o usuário assume ao entrar (o mesmo de usuarios.perfil_id).
--   polo_id / escola_id = escopo do papel. Papel de professor fica sem escopo aqui: o vínculo vive em professores.

CREATE TABLE IF NOT EXISTS public.usuario_perfis (
    id uuid DEFAULT gen_random_uuid() NOT NULL PRIMARY KEY,
    usuario_id uuid NOT NULL REFERENCES public.usuarios(id) ON DELETE CASCADE,
    perfil_id uuid NOT NULL REFERENCES public.perfis(id) ON DELETE RESTRICT,
    polo_id uuid REFERENCES public.polos(id) ON DELETE CASCADE,
    escola_id uuid REFERENCES public.escolas(id) ON DELETE CASCADE,
    principal boolean DEFAULT false NOT NULL,
    criado_por uuid REFERENCES public.usuarios(id) ON DELETE SET NULL,
    criado_em timestamp with time zone DEFAULT now() NOT NULL
);

-- O mesmo papel com o mesmo escopo não se repete (NULL conta como um valor só).
CREATE UNIQUE INDEX IF NOT EXISTS uq_usuario_perfis_escopo ON public.usuario_perfis (
    usuario_id, perfil_id,
    COALESCE(polo_id, '00000000-0000-0000-0000-000000000000'::uuid),
    COALESCE(escola_id, '00000000-0000-0000-0000-000000000000'::uuid)
);
-- No máximo um perfil principal por usuário.
CREATE UNIQUE INDEX IF NOT EXISTS uq_usuario_perfis_principal ON public.usuario_perfis (usuario_id) WHERE principal;
CREATE INDEX IF NOT EXISTS idx_usuario_perfis_escola ON public.usuario_perfis (escola_id) WHERE escola_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_usuario_perfis_polo ON public.usuario_perfis (polo_id) WHERE polo_id IS NOT NULL;

-- Regra de negócio no banco: perfil exclusivo (aluno, financeiro, logistica) não convive com outro perfil.
CREATE OR REPLACE FUNCTION public.usuario_perfis_valida_combinacao() RETURNS trigger
    LANGUAGE plpgsql AS $$
DECLARE
    exclusivos constant text[] := ARRAY['aluno', 'financeiro', 'logistica'];
    nome_novo text;
    existe_outro boolean;
    existe_exclusivo boolean;
BEGIN
    SELECT lower(nome) INTO nome_novo FROM public.perfis WHERE id = NEW.perfil_id;
    SELECT count(*) > 0,
           COALESCE(bool_or(lower(p.nome) = ANY (exclusivos)), false)
      INTO existe_outro, existe_exclusivo
      FROM public.usuario_perfis up
      JOIN public.perfis p ON p.id = up.perfil_id
     WHERE up.usuario_id = NEW.usuario_id AND up.id <> NEW.id;
    IF existe_outro AND (nome_novo = ANY (exclusivos) OR existe_exclusivo) THEN
        RAISE EXCEPTION 'Perfil % não pode ser combinado com outro perfil (aluno, financeiro e logistica são exclusivos).', nome_novo
            USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END;
$$;

DROP TRIGGER IF EXISTS trg_usuario_perfis_combinacao ON public.usuario_perfis;
CREATE TRIGGER trg_usuario_perfis_combinacao
    BEFORE INSERT OR UPDATE OF usuario_id, perfil_id ON public.usuario_perfis
    FOR EACH ROW EXECUTE FUNCTION public.usuario_perfis_valida_combinacao();

-- Dados atuais -> linhas. Reexecutar não duplica. O NOT EXISTS vem antes do índice único porque o gatilho
-- dispara antes do ON CONFLICT: sem ele, repetir a linha de um perfil exclusivo acusaria falsa combinação.

-- 1) O perfil de cada usuário vira o principal, com o polo/escola dele.
INSERT INTO public.usuario_perfis (usuario_id, perfil_id, polo_id, escola_id, principal)
SELECT u.id, u.perfil_id, u.polo_id, u.escola_id, true
  FROM public.usuarios u
 WHERE u.perfil_id IS NOT NULL
   AND NOT EXISTS (SELECT 1 FROM public.usuario_perfis x
                    WHERE x.usuario_id = u.id AND x.perfil_id = u.perfil_id
                      AND x.polo_id IS NOT DISTINCT FROM u.polo_id AND x.escola_id IS NOT DISTINCT FROM u.escola_id)
ON CONFLICT DO NOTHING;

-- 2) Escolas extras de um usuário polo viram papéis de escola (com o polo da escola).
INSERT INTO public.usuario_perfis (usuario_id, perfil_id, polo_id, escola_id, principal)
SELECT ue.usuario_id, pe.id, e.polo_id, ue.escola_id, false
  FROM public.usuario_escolas ue
  JOIN public.usuarios u ON u.id = ue.usuario_id
  JOIN public.perfis pu ON pu.id = u.perfil_id AND lower(pu.nome) IN ('polo', 'coordenador_polo')
  JOIN public.escolas e ON e.id = ue.escola_id
  JOIN LATERAL (
        SELECT id FROM public.perfis
         WHERE lower(nome) IN ('escola', 'secretario_escola')
         ORDER BY (lower(nome) = 'escola') DESC LIMIT 1
       ) pe ON true
 WHERE NOT EXISTS (SELECT 1 FROM public.usuario_perfis x
                    WHERE x.usuario_id = ue.usuario_id AND x.perfil_id = pe.id
                      AND x.polo_id IS NOT DISTINCT FROM e.polo_id AND x.escola_id IS NOT DISTINCT FROM ue.escola_id)
ON CONFLICT DO NOTHING;

-- 3) Polo ou escola com cadastro docente ativo ganha o papel de professor (hoje "tambem_professor").
INSERT INTO public.usuario_perfis (usuario_id, perfil_id, principal)
SELECT u.id, pp.id, false
  FROM public.usuarios u
  JOIN public.perfis pu ON pu.id = u.perfil_id AND lower(pu.nome) IN ('polo', 'coordenador_polo', 'escola', 'secretario_escola')
  JOIN LATERAL (SELECT id FROM public.perfis WHERE lower(nome) = 'professor' LIMIT 1) pp ON true
 WHERE EXISTS (SELECT 1 FROM public.professores pr WHERE pr.usuario_id = u.id AND pr.status = 'ativo')
   AND NOT EXISTS (SELECT 1 FROM public.usuario_perfis x
                    WHERE x.usuario_id = u.id AND x.perfil_id = pp.id
                      AND x.polo_id IS NOT DISTINCT FROM NULL::uuid AND x.escola_id IS NOT DISTINCT FROM NULL::uuid)
ON CONFLICT DO NOTHING;
