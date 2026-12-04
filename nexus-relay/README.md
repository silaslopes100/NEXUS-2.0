# nexus-relay

Recebe do navegador o vídeo do estúdio das **aulas ao vivo** do NEXUS e o envia ao YouTube por RTMP.

```
Estúdio (navegador) ──WebSocket /ingest (webm, fatias de 1 s)──► nexus-relay ──ffmpeg (H.264 + AAC, FLV)──► YouTube (RTMP)
```

Ele existe porque a API do NEXUS roda em funções serverless da Vercel, que não mantêm um ffmpeg rodando
durante uma aula inteira. O relay é um processo Node longo, com ffmpeg instalado.

## Como funciona

1. O professor clica em **Iniciar transmissão**. O estúdio pede à API um token curto
   (`POST /ao-vivo/{id}/token-relay`): JWT HS256 assinado com `RELAY_SECRET`, válido por 2 minutos.
   A API busca no YouTube o servidor e a chave da live agendada no **canal da escola** e os coloca no
   token (claim `dst`), cifrados com AES-256-GCM (chave = SHA-256 de `nexus-relay-destino:` + `RELAY_SECRET`;
   formato base64url de nonce de 12 bytes + texto cifrado + tag de 16 bytes).
2. O estúdio abre o WebSocket `/ingest`. O primeiro frame é só `{token}`. O navegador não escolhe
   para onde transmitir nem vê a chave; servidor e chave enviados pelo cliente são ignorados.
3. O relay faz três checagens:
   - a origem (`ALLOWED_ORIGINS`);
   - o token, com o mesmo segredo da API, e o destino cifrado dentro dele;
   - o servidor RTMP do destino, que precisa ser do YouTube.

   Passando nas três, ele inicia o ffmpeg e responde `{tipo: "pronto"}`.
4. Os frames binários seguintes (webm) vão para o stdin do ffmpeg. A cada ~2 s o relay manda ao
   estúdio as métricas (`{tipo: "metricas", fps, kbps, velocidade}`).
5. Se a conexão cair, o estúdio reconecta com um token novo e o ffmpeg recomeça. Uma conexão nova da
   mesma aula substitui a anterior.

Códigos de fechamento:

| Código | Motivo | O estúdio reconecta? |
|---|---|---|
| 4001 | Token inválido, vencido ou sem destino válido | não |
| 4003 | Origem não permitida | não |
| 4400 | Pedido inválido (sem token, RTMP fora do YouTube, chave mal formada) | não |
| 4409 | Substituída por outra conexão da mesma aula | não |
| 4429 | Limite de transmissões simultâneas atingido | sim |
| 4500 | O ffmpeg parou ou não deu conta do vídeo | sim |

A chave aparece mascarada nos logs (`abcd****`).

## Rodar localmente

Requisitos: Node 20+ e ffmpeg no PATH. No Windows, instale o ffmpeg com:

```powershell
winget install Gyan.FFmpeg
```

```bash
cd nexus-relay
npm install
cp .env.example .env    # preencha RELAY_SECRET com o mesmo valor do nexus-backend
npm run dev             # porta 3010
```

Para testar sem o YouTube, defina `RELAY_TEST_OUTPUT=teste.flv`. O relay grava o vídeo nesse arquivo,
e você confere o resultado com:

```bash
ffprobe teste.flv    # esperado: h264 1280x720 30 fps + aac 44100 Hz
```

Para o estúdio usar o relay, configure no nexus-backend:
- `RELAY_SECRET` com o mesmo valor;
- `RELAY_PUBLIC_URL=ws://localhost:3010/ingest`.

## Variáveis

| Variável | Obrigatória | Descrição |
|---|---|---|
| `RELAY_SECRET` | sim | Mesmo valor do nexus-backend (mín. 32 caracteres). |
| `ALLOWED_ORIGINS` | em produção | URLs do frontend separadas por vírgula. Vazio aceita qualquer origem. |
| `PORT` | não | Porta HTTP/WebSocket (padrão 3010). |
| `RELAY_TEST_OUTPUT` | não | Grava num arquivo FLV em vez de enviar ao YouTube. |
| `FFMPEG_PATH` | não | Caminho do ffmpeg, se ele não estiver no PATH. |
| `RELAY_MAX_SESSOES` | não | Máximo de transmissões simultâneas (padrão 20). |

## Deploy

O `Dockerfile` já instala o ffmpeg. Serve qualquer host de contêiner com processos longos e WebSocket:
Fly.io, Render, Railway ou uma VPS com Docker.

```bash
docker build -t nexus-relay .
docker run -p 3010:3010 -e RELAY_SECRET=... -e ALLOWED_ORIGINS=https://escola.exemplo.com.br nexus-relay
```

Cuidados:
- **Use TLS na frente** (`wss://`). O frontend roda em https, e o navegador recusa `ws://` em página https.
  No Fly e no Render isso já vem pronto; numa VPS, use Caddy ou nginx.
- **Dimensione a CPU.** Cada transmissão é um ffmpeg codificando 720p30 em `veryfast`, cerca de 1 vCPU.
  Ajuste `RELAY_MAX_SESSOES` à máquina.
- **Teste a saúde** em `GET /health`. A resposta é `{ ok, sessoes, modo }`.
- Depois do deploy, aponte `RELAY_PUBLIC_URL` do nexus-backend para `wss://<host>/ingest`.

## Testes

```bash
npm test    # vitest com um ffmpeg simulado (não exige o ffmpeg instalado)
```
