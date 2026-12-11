-- Venda de cursos livres (nivel_academico = 'curso_livre'), por modo_venda_ead:
--   curso      preço único (valor_ead) que libera todas as disciplinas, sem turma;
--   disciplina cada disciplina vendida à parte, sem turma; a próxima abre ao concluir a anterior;
--   turma      segue as Turmas EAD e o calendário (fluxo de turma, fora da vitrine de cursos livres).
ALTER TABLE public.cursos
    ADD COLUMN IF NOT EXISTS valor_ead numeric(10,2),
    ADD COLUMN IF NOT EXISTS modo_venda_ead varchar(20) NOT NULL DEFAULT 'curso';

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_cursos_valor_ead') THEN
        ALTER TABLE public.cursos
            ADD CONSTRAINT ck_cursos_valor_ead CHECK (valor_ead IS NULL OR valor_ead > 0);
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ck_cursos_modo_venda_ead') THEN
        ALTER TABLE public.cursos
            ADD CONSTRAINT ck_cursos_modo_venda_ead CHECK (modo_venda_ead IN ('curso', 'disciplina', 'turma'));
    END IF;
END $$;
