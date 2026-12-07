-- Estrangeiros: documento internacional (alternativa ao CPF) e endereço fora do Brasil.
-- usuarios: doc_internacional_tipo/numero/pais (os três juntos), único por país+tipo+número.
-- usuarios, polos, escolas: pais (ISO 3166-1 alfa-2, padrão BR); uf vira texto livre até 60
-- (estado/província estrangeira). Entrega de livros (pedidos.entrega_*) segue só no Brasil.
-- Nomes qualificados com public.: roda mesmo em sessão sem search_path. Idempotente.

ALTER TABLE public.usuarios ADD COLUMN IF NOT EXISTS doc_internacional_tipo character varying(20);
ALTER TABLE public.usuarios ADD COLUMN IF NOT EXISTS doc_internacional_numero character varying(40);
ALTER TABLE public.usuarios ADD COLUMN IF NOT EXISTS doc_internacional_pais character(2);

ALTER TABLE public.usuarios ADD COLUMN IF NOT EXISTS pais character(2) NOT NULL DEFAULT 'BR';
ALTER TABLE public.polos ADD COLUMN IF NOT EXISTS pais character(2) NOT NULL DEFAULT 'BR';
ALTER TABLE public.escolas ADD COLUMN IF NOT EXISTS pais character(2) NOT NULL DEFAULT 'BR';

ALTER TABLE public.usuarios ALTER COLUMN uf TYPE character varying(60);
ALTER TABLE public.polos ALTER COLUMN uf TYPE character varying(60);
ALTER TABLE public.escolas ALTER COLUMN uf TYPE character varying(60);

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_catalog.pg_constraint WHERE conname = 'ck_usuarios_doc_internacional_tipo') THEN
        ALTER TABLE public.usuarios ADD CONSTRAINT ck_usuarios_doc_internacional_tipo
            CHECK (doc_internacional_tipo IN ('passaporte', 'rne_crnm', 'id_estrangeiro', 'outro'));
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_catalog.pg_constraint WHERE conname = 'ck_usuarios_doc_internacional_completo') THEN
        ALTER TABLE public.usuarios ADD CONSTRAINT ck_usuarios_doc_internacional_completo
            CHECK ((doc_internacional_tipo IS NULL) = (doc_internacional_numero IS NULL)
                   AND (doc_internacional_numero IS NULL) = (doc_internacional_pais IS NULL));
    END IF;
END $$;

CREATE UNIQUE INDEX IF NOT EXISTS uq_usuarios_doc_internacional
    ON public.usuarios (doc_internacional_pais, doc_internacional_tipo, upper(doc_internacional_numero))
    WHERE doc_internacional_numero IS NOT NULL;
