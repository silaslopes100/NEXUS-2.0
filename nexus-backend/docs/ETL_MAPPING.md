# ETL legado MySQL → NeonDB — Mapeamento e Premissas

Fonte: dicionário de dados do legado (banco `teo-eadetademp`, 62 tabelas) e plano técnico NEXUS 2.0.

## Como rodar

```bash
cd nexus-backend
# 1) crie o .env a partir do exemplo e preencha as credenciais
copy .env.example .env

# 2) valide conexoes e colunas sem tocar no destino
.venv\Scripts\python.exe -m batch.legacy_sync.main --mode=full --dry-run

# 3) carga inicial (cria schema + migra tudo + gera relatorio_baseline.md)
.venv\Scripts\python.exe -m batch.legacy_sync.main --mode=full

# 4) atualizacao diaria (agendar ~03:00 America/Sao_Paulo)
.venv\Scripts\python.exe -m batch.legacy_sync.main --mode=incremental

# opcional: rodar apenas um mapper
.venv\Scripts\python.exe -m batch.legacy_sync.main --mode=full --only=UsuarioMapper
```

Agendamento sugerido no Windows: Agendador de Tarefas chamando o passo 4; em servidor Linux, `cron`/systemd timer; alternativa gerenciada via GitHub Actions com `schedule`.

## Regras gerais da migração

- Toda tabela nova com origem no legado mantém `legacy_table`, `legacy_id`, `synced_at`
  e `UNIQUE (legacy_table, legacy_id)` → o batch é **idempotente** (`ON CONFLICT DO UPDATE`).
- Conexão ao MySQL é **somente leitura** (SELECT); crie um usuário dedicado com grant `SELECT`.
- Erro por linha é isolado (savepoint/registro) e gravado em `etl_erros` — o batch nunca para.
- Cada execução fica em `etl_sync_runs` (modo, totais, status).
- `--dry-run` compara as colunas esperadas (dicionário) com as colunas reais do MySQL.

## Mapeamento tabela a tabela

Em instalações existentes, aplique `scripts/migrations/004_cursos_nivel_academico.sql`.
Cursos, disciplinas, conteúdos do AVA e calendários são mantidos pelo sistema e
não são atualizados pelo ETL.

| Destino | Origem (MySQL) | Regra / premissa |
|---|---|---|
| `perfis` | `role` + seed | Garante os 5 padrões (admin, polo, escola, professor, aluno); importa linhas da `role` |
| `polos` | `users` (`role_id = 3`) | Uma linha por usuário de polo; `legacy_id = users.id`; campos cadastrais vêm de `nome_polo`, endereço e `first_name`/CPF/e-mail; o coordenador é vinculado depois pelo mesmo CPF em um usuário `role_id = 2` |
| `escolas` | `users` (distinto por `users.escola`) | legacy_id = valor de `users.escola`; `polo_id` vindo de `users.polo` |
| `usuarios` | `users` (`role_id = 2` + contas `role_id` 3/4 **sem par**) | Titular da pessoa por CPF (só dígitos): menor `users.id` role 2; sem role 2, a menor conta role 3/4 com o CPF. Contas role 3 (polo) / role 4 (escola) com titular **não viram usuário**: o vínculo vai para o titular (role 3 → perfil `polo`, `polo_id`, `polos.coordenador_usuario_id`; role 4 → perfil `escola`, `escola_id`, `polo_id` da escola; polo e escola juntos → escola prevalece no usuário; vários → menor id legado + `AVISO`). Conta role 3/4 sem CPF válido vira usuário próprio ligado ao seu polo/escola; e-mail de conta que já pertence a um role 2 fica com o role 2. Sem conta role 3/4: perfil por `role_id` ou heurística por flags (`is_pedag/is_exec/is_secret`→admin, `is_instructor`→professor, `is_vendedor`→polo, polo→polo, escola→escola, resto→aluno); `role_id`→perfil lido da tabela `role` do legado (várias roles podem virar o mesmo perfil). CPF gravado só com dígitos (inválido → `NULL`), e-mail em minúsculas. e-mail/CPF duplicados → `NULL` (unicidade parcial) + `AVISO:` em `etl_erros`. Senha migrada como `legacy_bcrypt` p/ lazy rehash. **Re-upsert não sobrescreve dados do NEXUS:** `senha_hash` só é atualizada enquanto `senha_algoritmo = 'legacy_bcrypt'`; `senha_algoritmo`/`ultimo_login_em` só no INSERT; `email`/`cpf` existentes são mantidos |
| `professores` | `users` com perfil `professor` gravado em `usuarios` (role 2 com `is_instructor = 1`) | chave_pix e valor_hora_aula são campos novos → NULL |
| `alunos` | `users` com perfil `aluno` gravado em `usuarios` (role 2 que não é professor nem titular de polo/escola; `is_secret`/`is_exec` também) | matrícula no padrão NEXUS `NX-AAAA-NNNNNNN` (`seq_matricula_aluno`), gerada só na criação pelo passo `gerar_matriculas_nx`, em ordem de `users.id`; nenhum código legado é reaproveitado; modalidade polo se tem polo/escola; `revalidacao` preenchida → status `desistente` |
| `cursos` | — | Cadastro mantido pelo sistema; sem rastreabilidade do ETL. `nivel_academico` é informado no cadastro |
| `disciplinas` | — | Cadastro mantido pelo sistema; o ETL não cria nem atualiza disciplinas |
| `disciplina_conteudos` | — | Conteúdos do AVA mantidos pelo sistema; o ETL não cria nem atualiza conteúdos |
| `calendarios_academicos` | — | Calendários Acadêmicos mantidos pelo sistema (migration 029); o ETL não cria nem atualiza calendários. `calendarios_oficiais` foi removida na migration 030 |
| `turmas` | — | **sem origem legado confiável**; tabela criada vazia (dado novo do sistema) |
| `matriculas_ead` | `enrol` | `user_id`/`course_id` TEXT podem ter vários ids → usa o primeiro; classificação Polo×EAD a revisar com a equipe |
| `notas` | `quiz` | origem='ava'; uma linha por (aluno, disciplina) com a **maior** nota, limitada a 10; disciplina pelo de-para `course.id` → disciplina em `notas_mapper.py` (curso fora do de-para não é carregado); `legacy_id` = menor `quiz.id` do grupo; nova carga nunca baixa a nota gravada |
| `historico_unificado` | computado | pós-pass: `nota_final = MAX(notas.valor)` por (aluno, disciplina); status aprovado ≥ 6.0 |
| `presencas` | `presenca` | aula assistida (progress>0) = presente; % = presentes / aulas previstas |
| `licencas_atribuidas` | `licences` | atribuição por polo; vínculo course/pacote → `disciplina_id` NULL (revisar) |
| `estoque_licencas` | — | sem 1:1 no legado; inicia vazio (novo módulo Vendas controla) |
| `pedidos_livros` (+itens) | `p_livros` | status int→string ajustável (`PEDIDO_STATUS`); polo do pedido via usuário→polo |
| `pagamentos` | `pagamento`, `pagseguro_transaction`, `offline_payment` | gateway preservado (asaas/pagseguro); mapeamento de status int ajustável (`STATUS_INT`) |
| `conversas` | `message_thread` | 1 conversa por `message_thread_code` (dedup) |
| `conversa_membros` | `message_thread` (sender/receiver) | sem tracking; `ON CONFLICT (conversa_id, usuario_id) DO NOTHING` |
| `mensagens` | `message` | conversa resolvida pelo thread_code; remetente inexistente → NULL |
| `certificados` | `certificates` | datas dos 2 estágios são campos novos → NULL |
| `cupons` | `coupons` | `discount_percentage` varchar → NUMERIC |
| `configuracoes` | `settings`, `frontend_settings`, `customize` | chave prefixada com a origem (`settings.<key>`) |
| `feed_posts` | `blogs` | autorização de postagem é do módulo Notificações |
| `lembretes` | `noticeboard` | só os ativos |

## Premissas que exigem confirmação da equipe

1. **Perfil por flags** (usuarios): a heurística assume que `is_pedag`/`is_exec`/`is_secret`
   são equipe central (admin). Confirmar com a operação.
2. **Polo/Escola extraídos de `users`**: os backups (`polos_backup_moraro_*`,
   `users_polo_backup_*`, etc.) foram ignorados por serem ponto-no-tempo.
3. **`enrol` → `matriculas_ead`**: todas as linhas vão para a mesma tabela; a separação
   Polo vs EAD será refinada.
4. **Status int** (`users.status`, `p_livros.status`, `pagseguro.status`): sem dicionário
   no legado; os mapeamentos usados estão em constantes ajustáveis nos mappers.
5. **`estoque_licencas` vazio e `disciplina_id` NULL em licenças**: o saldo de estoque
   por disciplina não existia no legado — validar antes de liberar.
6. **e-mails/CPFs duplicados** ficam `NULL` (não bloqueiam login); listados como aviso
   na execução para auditoria manual.