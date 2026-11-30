-- Dados mínimos de uma escola nova (aplicado por scripts/migrar.py --novo, logo após db/base.sql).
-- Tudo aqui vem das migrações e do código que já populavam a instalação original; idempotente.

SET search_path TO public;

-- Perfis (nomes canônicos usados pela API e pelo frontend).
INSERT INTO perfis (nome, descricao) VALUES
    ('admin', 'Administrador Central do Sistema'),
    ('polo', 'Coordenação do Polo'),
    ('escola', 'Secretaria da Escola'),
    ('professor', 'Professor / Docente'),
    ('aluno', 'Aluno / Estudante'),
    ('financeiro', 'Equipe financeira: vendas, boletos e regras de pagamento'),
    ('logistica', 'Equipe de logística: pedidos, envios e etiquetas')
ON CONFLICT (nome) DO NOTHING;

-- Permissões granulares (scripts/create_admin.py, migração 016 e UsuarioFormModal).
INSERT INTO permissoes (chave, descricao) VALUES
    ('p_cadastro', 'Cadastro Geral: criar novos registros no sistema'),
    ('p_edicao', 'Edição de Dados: editar registros e cadastros existentes'),
    ('p_acomp', 'Acompanhamento'),
    ('p_vendas', 'Vendas & Licenças: checkout, pedidos e compra de licenças'),
    ('p_matriculas', 'Matrículas: efetuar e regularizar matrículas'),
    ('p_matricula_manual', 'Matrícula manual'),
    ('p_ranking', 'Ranking & Metas'),
    ('p_cursos', 'Cursos & Matrizes'),
    ('p_users', 'Usuários'),
    ('p_chat', 'Chat & Mensagens'),
    ('p_academico', 'Gestão Acadêmica: turmas, matrizes, notas e frequência'),
    ('p_financeiro', 'Financeiro: vendas, boletos, transações e regras de pagamento'),
    ('p_logistica', 'Logística: pedidos de livros, envios e etiquetas')
ON CONFLICT (chave) DO NOTHING;

-- Gateways de pagamento (credenciais são cadastradas depois, na tela Gateways de Pagamento). [016]
INSERT INTO gateways_config (gateway, ambiente)
SELECT g, a
FROM unnest(ARRAY['asaas', 'pagbank', 'mercadopago']) AS g,
     unnest(ARRAY['sandbox', 'producao']) AS a
ON CONFLICT (gateway, ambiente) DO NOTHING;

-- Regra de pagamento padrão, para não bloquear o checkout. [016]
INSERT INTO regras_pagamento (nome, meios_permitidos, dias_vencimento, prioridade)
SELECT 'Padrão (Boleto e PIX)', ARRAY['BOLETO', 'PIX']::TEXT[], 3, 1000
WHERE NOT EXISTS (SELECT 1 FROM regras_pagamento);

-- Configurações de linha única. [027, 036]
INSERT INTO estagio_config (id) VALUES (1) ON CONFLICT (id) DO NOTHING;
INSERT INTO config_ranking_polos (id) VALUES (1) ON CONFLICT (id) DO NOTHING;

-- Calendário acadêmico padrão: aulas aos sábados; ajuste antes de gerar cronogramas. [029]
INSERT INTO calendarios_academicos (id, nome, descricao, data_inicio, data_fim, dias_semana)
SELECT gen_random_uuid(), 'Calendário Padrão',
       'Criado na instalação. Ajuste dias de aula, recessos, feriados e regras antes de gerar cronogramas.',
       make_date(EXTRACT(YEAR FROM now())::int, 1, 1), make_date(EXTRACT(YEAR FROM now())::int + 1, 12, 31),
       '{6}'
WHERE NOT EXISTS (SELECT 1 FROM calendarios_academicos);

-- Conquistas da gamificação. [031]
INSERT INTO gam_conquistas (codigo, nome, descricao, icone, cor, regra, xp_bonus, ordem) VALUES
    ('primeira_aula',       'Primeiro passo',       'Concluiu a primeira aula.',                     'play',       '#22C55E', '{"contador": "aula_concluida", "minimo": 1}',     10, 10),
    ('dez_aulas',           'Embalado',             'Concluiu 10 aulas.',                            'rocket',     '#3B82F6', '{"contador": "aula_concluida", "minimo": 10}',    30, 20),
    ('cinquenta_aulas',     'Maratonista',          'Concluiu 50 aulas.',                            'zap',        '#8B5CF6', '{"contador": "aula_concluida", "minimo": 50}',   100, 30),
    ('primeiro_capitulo',   'Capítulo fechado',     'Concluiu o primeiro capítulo.',                 'book',       '#06B6D4', '{"contador": "capitulo_concluido", "minimo": 1}', 20, 40),
    ('primeira_aprovacao',  'Aprovado!',            'Foi aprovado na primeira avaliação.',           'check',      '#10B981', '{"contador": "avaliacao_aprovada", "minimo": 1}', 30, 50),
    ('nota_dez',            'Nota 10',              'Tirou nota 10 em uma avaliação.',               'star',       '#FFB800', '{"nota": 10}',                                    50, 60),
    ('primeira_disciplina', 'Disciplina concluída', 'Concluiu a primeira disciplina.',               'graduation', '#F59E0B', '{"contador": "disciplina_concluida", "minimo": 1}', 50, 70),
    ('cinco_disciplinas',   'Rumo ao diploma',      'Concluiu 5 disciplinas.',                       'trophy',     '#EAB308', '{"contador": "disciplina_concluida", "minimo": 5}', 150, 80),
    ('streak_7',            'Uma semana em chamas', 'Estudou 7 dias seguidos.',                      'flame',      '#F97316', '{"streak": 7}',                                   50, 90),
    ('streak_30',           'Imparável',            'Estudou 30 dias seguidos.',                     'flame',      '#EF4444', '{"streak": 30}',                                 200, 100),
    ('podio_semanal',       'No pódio',             'Ficou entre os 3 primeiros do ranking da semana.', 'crown',   '#FACC15', '{"ranking_semanal": 3}',                          50, 110)
ON CONFLICT (codigo) DO NOTHING;
