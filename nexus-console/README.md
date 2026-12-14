# NEXUS Console

Ferramenta interna da equipe para cadastrar os clientes do NEXUS e configurar a instalação de cada um:
nome da plataforma, logo, ícones, cores, edição (Completo ou Só EAD), perfis e módulos.

Cada cliente tem a própria instalação do NEXUS (API, frontend e banco). O Console guarda as versões da
configuração e as publica na API do cliente com requisições **assinadas** (Ed25519): a instalação só
aceita alterações que vieram deste Console. Criar a instalação do cliente (banco Neon, projetos Vercel)
ainda é manual; veja "Cliente novo" abaixo.

## Estrutura

```
nexus-console/
  console/        API (FastAPI) servida em /api: sessão, clientes, instalação, arquivos, versões, auditoria
  api/index.py    entrada da função Python na Vercel
  src/            interface (React + Vite + Tailwind)
  tests/          testes da API (pytest); tests-web/ testes da interface (vitest)
```

Interface e API ficam **no mesmo projeto e no mesmo domínio**: a sessão é um cookie `httpOnly`,
`Secure` e `SameSite=Strict`, e toda escrita exige o cabeçalho `X-Console-Requisicao` (proteção contra CSRF).

## Segurança

- Login com e-mail, senha (Argon2, mín. 12 caracteres) **e código TOTP** do app autenticador; o mesmo
  código não serve duas vezes. Após 5 falhas seguidas, o e-mail fica bloqueado por 15 minutos.
- "Sair de todas as sessões" invalida na hora todos os cookies daquele operador.
- Segredos guardados no banco (TOTP, deploy hooks) ficam cifrados com `CONSOLE_SECRETS_KEY`.
- A chave privada (`CONSOLE_PRIVATE_KEY`) só existe no Console; cada cliente recebe só a pública.
- Toda ação fica na auditoria (quem, quando, IP).

## Implantação (Vercel)

1. Crie um banco **separado** para o Console (ex.: projeto Neon `nexus-console`).
2. `python -m console.cli gerar-chaves` → guarde `CONSOLE_PRIVATE_KEY` e `CONSOLE_SECRETS_KEY`; anote a
   `CONSOLE_PUBLIC_KEY` (vai para os clientes).
3. Projeto Vercel com **Root Directory `nexus-console`** (preset Vite). Variáveis: `CONSOLE_AMBIENTE=producao`,
   `CONSOLE_DATABASE_URL`, `CONSOLE_JWT_SECRET`, `CONSOLE_SECRETS_KEY`, `CONSOLE_PRIVATE_KEY`.
   O `vercel.json` encaminha `/api/*` para a função Python e o resto para a interface.
4. Com `.env` apontando para o banco do Console:
   ```
   python -m console.cli criar-operador --nome "Seu Nome" --email voce@empresa.com
   ```
   O comando imprime o segredo TOTP para cadastrar no app autenticador. As tabelas do Console se criam
   e se atualizam sozinhas: na primeira consulta depois de cada deploy, se o `console/esquema.sql` mudou,
   o Console o aplica (idempotente, só acrescenta). `python -m console.cli preparar-banco` faz o mesmo à mão.
5. Restrinja o acesso ao domínio do Console (Vercel → Deployment Protection, se possível).

## Cliente novo, automático

Pré-requisitos no Console: `CONSOLE_NEON_API_KEY` (e `CONSOLE_NEON_ORG_ID` se a conta Neon for de
organização), `CONSOLE_VERCEL_TOKEN` e `CONSOLE_VERCEL_TEAM_ID`, `CONSOLE_GIT_REPO` (dono/repositorio, já
autorizado na integração GitHub da Vercel) e `CRON_SECRET`. Confira com `python -m console.cli verificar-provedores`.
**Plano Vercel Pro** (o Hobby não permite uso comercial e o cron do Console roda a cada 5 minutos).

1. **Novo cliente** → **Configuração** (marca, cores, logos, edição, módulos) → **Salvar nova versão**.
2. **Provisionamento**: nome e e-mail do administrador da escola, domínios opcionais → **Criar instalação**.
3. O Console executa e mostra cada passo: banco na Neon → tabelas + administrador convidado → projetos da
   API e do frontend na Vercel (com deploy por push desligado) → variáveis de ambiente (segredos gerados na
   hora) → **ação manual: Blob stores** (instruções na tela, depois "Já fiz") → deploy da API → conexão
   assinada → marca publicada → deploy do frontend → verificação.
4. Ao terminar, **Mostrar link do convite** e envie ao administrador (vale 72 h).

Se um passo falhar, corrija a causa e **Tentar de novo**: o que já foi criado é reaproveitado. Um
provisionamento não concluído pode ser **desfeito** (exclui os projetos da Vercel e o banco da Neon).

## Carga inicial (rollout por polo)

Na aba **Carga inicial** do cliente, escolha o que vem da **base atual do NEXUS** (`CONSOLE_NEXUS_ORIGEM_DSN`,
lida só para consulta; prefira um usuário só de leitura) para o banco novo do cliente:

| Marcou | Escolhe | Vai junto, obrigatoriamente |
| --- | --- | --- |
| `polos` | um polo | `escolas` do polo, `usuarios` do polo e das escolas (com coordenador e secretários), `perfis` usados (pelo nome), `alunos` e `professores` desses usuários, as `notas` do legado desses alunos (a maior por disciplina) e o `historico_unificado` recalculado |
| `cursos` | um ou mais cursos | `disciplinas` vinculadas, as `avaliacoes` delas com `avaliacao_questoes` e `avaliacao_alternativas` (sem as tentativas dos alunos), o conteúdo (`disciplina_conteudos`, `ava_disciplina_config`, `ava_capitulos`, `ava_aulas`, `ava_aula_itens`), o kit em `produtos` e o `calendarios_academicos` do curso |

A carga roda no provisionamento, no passo **Carga inicial**, logo depois de criar as tabelas. Os registros mantêm
o mesmo `id` da base atual e a cópia é idempotente: o que já existe ou colide com uma regra de unicidade (por exemplo,
o e-mail do administrador convidado) é ignorado e aparece no log. Referências para fora da carga (usuário de outro
polo, por exemplo) ficam vazias. As matrículas dos alunos são **renumeradas** no padrão do cliente
(`<prefixo da marca>-<ano>-<7 dígitos>`, pela mesma sequência das matrículas novas da instalação); o número antigo
não é mantido. Sem parâmetros salvos, a instalação começa vazia, como antes.

**Arquivos dos materiais e do AVA:** copiados no passo **Copiar os arquivos da carga** (no provisionamento, logo
depois do passo manual do Blob; na carga avulsa, depois da carga). Materiais (`disciplina_conteudos`, store privado)
mantêm a mesma chave; anexos do AVA (`ava_aula_itens`) e capas (store público) passam a apontar para o store da
instalação. O Console lê os tokens do destino nas variáveis do projeto da API do cliente (`BLOB_READ_WRITE_TOKEN` e
`CHAT_BLOB_READ_WRITE_TOKEN`, que não podem estar marcadas como *Sensitive*) e lê a origem com
`CONSOLE_NEXUS_ORIGEM_BLOB_TOKEN` (Blob privado da base atual; anexos públicos são lidos pela URL). A cópia anda em
lotes (retomada pela tela ou pelo cron); um arquivo com problema vira aviso no registro da tarefa.
As notas só entram para aluno **e** disciplina que já estão no destino; cada execução da carga confere de novo, então a
ordem entre polo e cursos não importa. Notas de provas feitas na base atual não vêm.

Ficam fora da carga: `aulas_previstas` (dependem de turmas) e `estoque_livros` (estoque é de cada instalação).

Cliente que **já tem instalação** (criada pelo Console): salve os parâmetros e use **Executar carga agora**, na mesma
aba. A carga vira uma tarefa acompanhada passo a passo (log, "Tentar de novo", cron) e grava no banco da instalação;
repetir não duplica. Instalações criadas à mão (sem banco registrado no Console) não podem receber a carga daqui.

## Licença de uso e cobrança

Cada cliente provisionado tem `LICENCA_OBRIGATORIA=1` na API e recebe uma **licença assinada** pelo Console
(mesma chave das publicações), com data de validade. A instalação confere a assinatura e decide sozinha:

| Situação | Quando | O que acontece na plataforma |
| --- | --- | --- |
| Em dia | antes do aviso | nada |
| Vence em breve | faltam `aviso_dias` (15) ou menos | faixa de aviso só para administradores |
| Vencida (carência) | até `carencia_dias` (7) depois do vencimento | faixa de aviso para todos |
| Suspensa | depois da carência, ou sem licença | tela "acesso suspenso" para todos, inclusive alunos; a API responde 402 |

Webhooks e crons do financeiro da escola continuam funcionando durante a suspensão.

**Na aba Licença** de cada cliente: contrato (plano mensal/trimestral/semestral/anual, valor, forma de
pagamento, dados de quem paga), cobranças, "pago por fora", cancelamento, ajuste manual da validade
(cortesia, teste) e o histórico das licenças. O provisionamento emite a licença inicial ("dias de teste",
padrão 30).

**Cobrança automática (Asaas)**:
1. Configure `CONSOLE_ASAAS_API_KEY`, `CONSOLE_ASAAS_AMBIENTE` (`sandbox` para testar) e
   `CONSOLE_ASAAS_WEBHOOK_TOKEN`.
2. No Asaas, cadastre um webhook de **cobranças** para `https://<domínio do Console>/api/webhooks/asaas`,
   com o mesmo token em "Token de autenticação".
3. O cron diário (`/api/cron/licencas`, 8h) gera a cobrança do próximo período `antecedencia_cobranca_dias`
   antes do vencimento (o próprio Asaas envia a fatura por e-mail), confere pagamentos que o webhook não
   avisou e reenvia licenças que a instalação não recebeu.
4. Pagamento confirmado → a validade vai até o fim do período pago e a licença nova chega à instalação na
   hora. Se a escola já estava suspensa, o período pago conta a partir do dia do pagamento.
5. Estorno ou contestação só marcam a cobrança com um alerta; a validade não é reduzida sozinha (use o
   ajuste manual, que pode encurtar).

## Excluir um cliente

**Resumo → Excluir cliente**, digitando o identificador para confirmar. Apaga do Console o cadastro,
as versões, os logos, as tarefas e a ligação com a instalação. A auditoria guarda quem foi excluído.
A **instalação do cliente não é apagada** (banco, projetos e dados da escola continuam no ar); a tela lista
o que ficou nos provedores. A exclusão é recusada se houver uma tarefa em andamento ou um provisionamento
não concluído: nesse caso, desfaça o provisionamento antes.

## Atualizações

Os clientes ficam na versão do NEXUS em que o **Console** está publicado (`VERCEL_GIT_COMMIT_SHA` do
deploy do Console). Depois de publicar o Console com código novo, em **Atualizações** selecione os
clientes: para cada um, em sequência, o Console aplica as migrações pendentes no banco, publica a API e
depois o frontend daquele commit, parando no primeiro erro. Por isso migrações novas precisam ser
**compatíveis com a versão anterior** (só acrescentar; remover em uma versão seguinte).

O Console carrega uma cópia de `db/`, `scripts/migrar.py`, `scripts/migrations/` e do catálogo de módulos
do nexus-backend em `console/nexus_db/`. A cada migração nova no NEXUS: `python -m console.cli sincronizar-nexus`
(o teste `tests/test_compat.py` falha se esquecer).

## Cliente novo, manual (sem tokens da Neon/Vercel)

1. Crie a instalação do cliente seguindo o [DEPLOY_VERCEL.md](../DEPLOY_VERCEL.md): banco vazio +
   `python scripts/migrar.py novo ...`, projetos Vercel da API e do frontend.
2. Na API do cliente, configure `INSTALACAO_ID` e `CONSOLE_PUBLIC_KEY`. No frontend, `MARCA_OBRIGATORIA=1`.
3. No frontend do cliente, crie um Deploy Hook (Settings → Git → Deploy Hooks).
4. No Console: **Novo cliente** → aba **Instalação** (URL da API, `INSTALACAO_ID`, deploy hook,
   "Testar conexão") → **Configuração** (edição, módulos, perfis, marca, cores, logos, com prévia e aviso
   de contraste) → **Versões** → **Publicar**.

A publicação envia os logos, grava a configuração na instalação (vale para os usuários em até 1 minuto)
e, se nome, cores do tema padrão ou ícone mudaram, dispara o deploy hook para o frontend gerar favicon,
ícones do app e título novos. Qualquer versão antiga pode ser publicada de novo (volta atrás).

## Desenvolvimento

```
pip install -r requirements.txt
npm install
uvicorn console.app:app --port 8010 --reload      # API
npm run dev                                       # interface em http://localhost:3100
```

Testes: `npm test` (interface) e `python -m pytest` (API). Os testes de fluxo precisam de um PostgreSQL
de **teste** em `NEXUS_TEST_POSTGRES_DSN`; eles sobem o NEXUS no mesmo processo como instalação de um
cliente e publicam nele de verdade. `tests/test_compat.py` garante que Console e NEXUS usam o mesmo
protocolo de assinatura, as mesmas regras de módulos e a mesma paleta de cores (`src/lib/tema.ts` é
cópia de `nexus-frontend/src/lib/tema.ts`).
