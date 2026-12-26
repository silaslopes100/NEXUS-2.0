# Deploy do NEXUS 2.0 no Vercel

O repositório contém dois aplicativos que devem ser conectados ao mesmo
repositório Git como projetos Vercel separados:

1. **Frontend** — diretório raiz `nexus-frontend`, preset Vite, comando de build
   `npm run build` e diretório de saída `dist`. O arquivo `vercel.json` nessa
   pasta encaminha rotas do React Router para o `index.html`.
2. **API** — diretório raiz `nexus-backend`, preset FastAPI/Python. O Vercel
   detecta a aplicação FastAPI em `app/main.py` e instala dependências de
   `requirements.txt`.

## Variáveis de ambiente

Configure os valores sensíveis apenas no painel do Vercel, nos ambientes
Production e Preview conforme necessário. Não versione nem copie valores de
`nexus-backend/.env`.

### Projeto da API

| Variável | Obrigatória | Descrição |
| --- | --- | --- |
| `ENVIRONMENT` | Sim | Use `production` em Production e Preview no Vercel. |
| `JWT_SECRET` | Sim | Segredo aleatório forte, distinto para Production e Preview. |
| `PG_DSN` ou `DATABASE_URL` | Sim | Connection string do PostgreSQL no Neon. Prefira a URL com pooling para funções serverless. |
| `CORS_ORIGINS` | Sim | Origens exatas do frontend, sem barra final e separadas por vírgula; por exemplo `https://<frontend>.vercel.app` e seu domínio próprio, se houver. |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`, `SMTP_FROM_NAME` | Se usados | Configuração do serviço de e-mail para fluxos que enviam mensagens. |

Antes do deploy, habilite **Enable access to System Environment Variables** no
projeto da API. Quando a Vercel expõe `VERCEL=1`, a aplicação recusa iniciar em
Production ou Preview se `ENVIRONMENT` não for `production`; com as variáveis
de sistema desabilitadas, essa proteção não detecta o deploy. Esse valor também
ativa as validações de segurança, banco e CORS: confira as variáveis necessárias
em cada ambiente antes de publicar. Use banco, segredo e origens adequados ao
Preview, sem compartilhar dados de produção inadvertidamente.

Crie dois **Vercel Blobs privados**, conectando um exclusivamente a Production
e outro exclusivamente a Preview no projeto da API. A conexão injeta
`BLOB_STORE_ID` e disponibiliza autenticação OIDC para o SDK Python; não copie
credenciais para o repositório. Fotos e arquivos acadêmicos usam o Blob no modo
`production`; em desenvolvimento local continuam usando o diretório local.
Antes de trocar uma conexão existente, avalie os arquivos já armazenados: as
referências no banco não transferem os objetos entre stores automaticamente.
Após alterar variáveis ou conexões, gere novos deployments dos ambientes afetados.
O limite de upload é 4 MB para que o multipart permaneça abaixo do limite de
requisição das funções Vercel.

### Projeto do frontend

Configure `VITE_API_BASE_URL` com a URL pública da API, sem barra final, por
exemplo `https://<api>.vercel.app`. Como o valor é incorporado ao build do Vite,
configure-o também nos ambientes e gere um novo deploy após alterá-lo.

### Pagamentos (Financeiro & Logística)

| Variável | Obrigatória | Descrição |
| --- | --- | --- |
| `PAYMENT_ENV` | Sim | `sandbox` ou `producao`: ambiente dos gateways usado nas novas cobranças. |
| `PAYMENT_SECRETS_KEY` | Sim | Chave Fernet que criptografa as credenciais dos gateways no banco. Gere com `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`. Trocar a chave obriga a recadastrar as credenciais. |
| `PUBLIC_API_URL` | Sim | URL pública da API, sem barra final. Base das URLs de webhook (`{PUBLIC_API_URL}/financeiro/webhooks/{gateway}/{ambiente}`). |
| `CRON_SECRET` | Sim | Segredo aleatório. A Vercel envia `Authorization: Bearer <CRON_SECRET>` ao chamar o cron (`/financeiro/cron/reconciliar` e `/chat/cron/rotacionar`). |
| `CHAT_BLOB_READ_WRITE_TOKEN` | Sim (chat) | Token read-write de um Blob store **público** criado só para os anexos do chat (separado do store privado dos materiais). O navegador envia os arquivos direto a esse store; as URLs têm caminho aleatório e só são entregues aos membros da conversa. Sem ele, os anexos ficam em disco (apenas desenvolvimento). |

**Chat:** aplique `scripts/migrations/024_chat.sql`. O cron diário
`/chat/cron/rotacionar` move as mensagens com mais de 48h para
`chat_mensagens_historico` e apaga do histórico (e do Blob) o que passou de 90 dias.

As credenciais de cada gateway (API Key do Asaas, token do PagBank, access
token do Mercado Pago e tokens de webhook) **não** vão em variáveis de
ambiente: são cadastradas pelo admin na tela **Gateways de Pagamento** e ficam
criptografadas na tabela `gateways_config`.

### Aulas ao vivo

| Variável | Obrigatória | Descrição |
| --- | --- | --- |
| `RELAY_SECRET` | Sim (transmitir) | Segredo compartilhado com o `nexus-relay` (mín. 32 caracteres), igual nos dois. |
| `RELAY_PUBLIC_URL` | Sim (transmitir) | `wss://<host-do-relay>/ingest`. O relay roda num host de contêiner, não na Vercel. |
| `YOUTUBE_CLIENT_ID` / `YOUTUBE_CLIENT_SECRET` | Sim (aulas ao vivo) | Cliente OAuth do Google, do tipo "Aplicativo da Web", num projeto com a **YouTube Data API v3** ativada. |
| `YOUTUBE_REDIRECT_URI` | Não | Padrão: `{PUBLIC_API_URL}/ao-vivo/youtube/callback`. Cadastre exatamente essa URI no cliente OAuth. |
| `YOUTUBE_TOKEN_KEY` | Sim (aulas ao vivo) | Chave Fernet que cifra o acesso ao canal no banco (gere como a `PAYMENT_SECRETS_KEY`). Trocar a chave obriga a reconectar o canal. |

Aplique `scripts/migrations/043_ao_vivo.sql`, `045_ao_vivo_aberta_ava.sql`, `046_ao_vivo_youtube.sql` e `059_ao_vivo_chat_youtube.sql` (chat do YouTube dentro da aula). As aulas
ao vivo só são transmitidas no canal do YouTube da escola: sem as variáveis do YouTube e
sem o canal conectado, ninguém cria nem transmite aulas. O admin conecta o canal no
painel admin, em **Canal do YouTube**. Enquanto o app OAuth estiver em modo "Teste" no Google,
adicione a conta dona do canal como usuário de teste. Nesse modo o Google expira a
autorização em 7 dias, então publique o app para uso contínuo. O escopo `youtube` é
sensível e passa por verificação do Google.

O arquivo `nexus-backend/vercel.json` agenda `GET /financeiro/cron/reconciliar`
uma vez por dia (limite do plano Hobby). No plano Pro, reduza o intervalo (por
exemplo `*/30 * * * *`). O cron reprocessa webhooks com erro, consulta nos
gateways as cobranças pendentes e conclui os pedidos pagos que ficaram incompletos
(pedido não avançou ou licenças não creditadas, nos últimos 30 dias).

## Banco e dados existentes

Antes do primeiro deploy, confirme que o PostgreSQL está acessível pelo Vercel,
que o esquema e as migrações existentes foram aplicados e que o usuário da
aplicação tem as permissões necessárias. Não execute as migrações às cegas em um
banco com dados.

Para editar polos com dados fiscais, o banco da API deve ter a migração
[`018_polos_fiscal_gateway_clientes.sql`](./nexus-backend/scripts/migrations/018_polos_fiscal_gateway_clientes.sql).
Antes de aplicá-la, confirme o banco e o esquema corretos, faça backup e verifique
as migrações anteriores, incluindo a 016, que cria `webhook_eventos`. A 018 também
cria `gateway_clientes` e um índice de webhooks; se qualquer etapa falhar, sua
transação é revertida. Aplique-a pelo procedimento de migração do ambiente e
confirme as quatro colunas fiscais em `polos` antes de tentar novamente.

A listagem e o cadastro de Disciplinas leem a coluna `disciplinas.preco`: aplique
[`019_disciplinas_preco.sql`](./nexus-backend/scripts/migrations/019_disciplinas_preco.sql)
antes de publicar essa versão da API, ou a tela de Disciplinas falhará.

Calendário Acadêmico, carga horária, cronograma, tipos de ata e frequência (RN01–RN07)
dependem de [`029_calendario_carga_horaria.sql`](./nexus-backend/scripts/migrations/029_calendario_carga_horaria.sql):
aplique-a antes de publicar a API, ou cursos, turmas, Diário de Aulas e a Dashboard
falharão.
- Ela cria `calendarios_academicos` e `aulas_previstas`.
- Acrescenta colunas em `cursos`, `turmas` e `aulas_ministradas`.
- Instala o trigger que recalcula a carga do curso a partir das disciplinas.
- Cria o "Calendário Padrão" (aulas aos sábados, recesso em julho e dezembro) e
  vincula a ele os cursos existentes. Revise esse calendário na tela
  **Calendários Acadêmicos** antes de gerar cronogramas.

Depois da 029, aplique [`030_remover_calendarios_oficiais.sql`](./nexus-backend/scripts/migrations/030_remover_calendarios_oficiais.sql).
Ela apaga a tabela antiga `calendarios_oficiais` e a coluna `turmas.calendario_oficial_id`, que a API
não usa mais. É irreversível: faça backup antes se quiser guardar esses registros.

A ficha cadastral do usuário depende de [`033_ficha_cadastral.sql`](./nexus-backend/scripts/migrations/033_ficha_cadastral.sql):
aplique-a antes de publicar a API, ou a ficha em **Usuários** falhará. Ela acrescenta em `usuarios`
nascimento, documentos, naturalidade, contato de emergência e os campos de inativação, e copia
para `usuarios.data_nascimento` o nascimento já cadastrado em `alunos`. Nada é apagado.

O cadastro de turmas depende de [`034_turmas_cadastro.sql`](./nexus-backend/scripts/migrations/034_turmas_cadastro.sql):
aplique-a antes de publicar a API, ou Turmas, Disciplinas e o AVA falharão.
- Ela acrescenta em `turmas` código, modalidade, turno, horário, vagas, local, responsável e
  cancelamento, e em `disciplinas` o prazo EAD.
- Gera o código das turmas existentes e marca como EAD as turmas do polo "EAD".
- **Muda o início e o fim** das turmas abertas para a vigência do calendário do curso. Depois de
  aplicar, regere o cronograma das turmas na tela da turma.

O crédito de licenças de pedidos pagos depende de [`039_pedidos_licencas_creditadas.sql`](./nexus-backend/scripts/migrations/039_pedidos_licencas_creditadas.sql):
aplique-a **antes** de publicar a API, ou todo pagamento de licença/kit falhará ao creditar o estoque.
- Ela acrescenta `pedidos.licencas_creditadas_em`, que garante um único crédito por pedido. Assim o
  webhook repetido e o cron podem refazer um crédito que falhou sem duplicá-lo.
- Marca como já creditados os pedidos de licença/kit pagos até aquele momento.
- **Reaplique-a logo depois do deploy** (é idempotente): ela marca também os pedidos pagos no
  intervalo, que a versão antiga creditou sem marcar.

O gateway **Simulador** (`fake`) existe só no sandbox, para testes sem chaves reais.
Ele é recusado em `producao`, e só o admin pode simular pagamentos.

Arquivos em `nexus-backend/uploads/profile_photos/` não são publicados com o
repositório. Se houver fotos existentes, migre-as para o Blob privado mantendo
os nomes registrados em `usuarios.foto_url` antes de apontar o frontend para a
API nova.

As rotinas em `nexus-backend/batch/` são scripts de execução separada e não
viram processos persistentes ao publicar a API como função Vercel. Planeje sua
execução fora do ciclo de requisição.

## Escola nova: banco do zero e migrações rastreadas

Uma escola nova começa num banco PostgreSQL **vazio**:

```
python scripts/migrar.py novo --dsn <DSN do banco vazio> --admin-email admin@escola.com.br     --admin-nome "Nome Sobrenome" --url-frontend https://app.escola.com.br
```

Em uma transação, o comando aplica [`db/base.sql`](./nexus-backend/db/base.sql) (estrutura final,
sem dados nem tabelas do legado), [`db/seed.sql`](./nexus-backend/db/seed.sql) (perfis,
permissões, gateways, regra de pagamento padrão, calendário padrão e conquistas) e cria o primeiro
administrador **sem senha**: o comando imprime o link de convite (válido por 72 h) para ele definir
a própria senha. Se algo falhar, o banco continua vazio. Em seguida aplica as migrações posteriores
à base.

O controle fica na tabela `schema_migrations`. Depois de publicar código com migrações novas:

```
python scripts/migrar.py status  --dsn <DSN>
python scripts/migrar.py aplicar --dsn <DSN>
```

Regras para migrações novas (número maior que o indicado em `-- inclui-migracoes-ate:` no topo
de `db/base.sql`): **sem `BEGIN`/`COMMIT`** (o `migrar.py` abre a transação e grava o registro
junto; uma migração que falha não deixa nada para trás) e, de preferência, idempotentes. O
`migrar.py` recusa bancos que existiam antes deste controle: a migração de clientes existentes é
tratada caso a caso.

A base é regenerada a partir de um banco atualizado com
`python scripts/gerar_base.py --pg-dump <pg_dump 18> --ultima-migracao <última aplicada>`
(conexão somente leitura). `--verificar` só compara e acusa se o banco divergiu de `db/base.sql`.

Testes de integração com PostgreSQL real: defina `NEXUS_TEST_POSTGRES_DSN` com um servidor de
**teste** em que o usuário possa criar bancos. `tests/test_escola_nova_postgres.py` cria uma escola
do zero, testa o controle de migrações e chama todas as rotas GET da API como admin.

## Marca, tema e módulos da instalação (white-label)

A marca (nome, logo, ícones, cores), a edição (Completo ou Só EAD) e os perfis e módulos
contratados ficam na tabela `instalacao_config`, criada por
[`040_instalacao_config.sql`](./nexus-backend/scripts/migrations/040_instalacao_config.sql).
Sem configuração gravada (ou antes de aplicar a 040), a API usa o padrão embutido, idêntico
ao comportamento anterior: NEXUS 2.0, edição completa, tudo ligado.

A configuração só é alterada por requisições assinadas pelo Console (Ed25519). Na API do cliente:

| Variável | Descrição |
| --- | --- |
| `INSTALACAO_ID` | Identificador do cliente no Console. Entra na assinatura: uma requisição para um cliente não vale para outro. |
| `CONSOLE_PUBLIC_KEY` | Chave **pública** do Console. A privada nunca vai para a API do cliente. |
| `LICENCA_OBRIGATORIA` | `1` nos clientes que pagam licença: sem licença válida (emitida pelo Console), a plataforma é suspensa depois da carência. Vazio = nunca bloqueia. |

No frontend do cliente, o build lê `${VITE_API_BASE_URL}/instalacao/config` e grava título,
favicon, ícones do app, `manifest.webmanifest` e página offline com a marca. Defina
`MARCA_OBRIGATORIA=1` nos projetos de clientes para que o build falhe se não conseguir ler a
marca, em vez de publicar com a marca padrão. Depois de trocar nome, logo ou cores, gere um novo
deploy do frontend; o restante da marca (logo nas telas, cores, menus) é aplicado em até 1 minuto,
sem deploy.

O Console (ferramenta interna da equipe, em [`nexus-console/`](./nexus-console/README.md)) cadastra os
clientes e publica essa configuração com prévia, versões e auditoria. Sem ele, publique com
`python scripts/publicar_config.py publicar --api <URL da API> --instalacao <INSTALACAO_ID> --config <arquivo.json>`
(opções `--logo`, `--logo-negativo` e `--icone`), com a chave privada em `CONSOLE_PRIVATE_KEY`.

## Verificação

Após configurar os dois projetos, valide `/health` na URL da API, navegação
direta para uma rota interna do frontend, login, acesso ao PostgreSQL, envio e
leitura autenticados de fotos e arquivos acadêmicos e os fluxos de e-mail
configurados. `/health` deve informar `environment: production` tanto em
Production quanto em Preview. Confira que os arquivos de teste chegam ao Blob
correspondente e remova-os após o teste. Teste também os domínios Preview
separadamente; cada origem necessária deve constar em `CORS_ORIGINS`.
