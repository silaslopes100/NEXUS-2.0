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
   python -m console.cli preparar-banco
   python -m console.cli criar-operador --nome "Seu Nome" --email voce@empresa.com
   ```
   O segundo comando imprime o segredo TOTP para cadastrar no app autenticador.
5. Restrinja o acesso ao domínio do Console (Vercel → Deployment Protection, se possível).

## Cliente novo (enquanto o provisionamento automático não existe)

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
