import { lerConfig } from './config.js';
import { criarRelay } from './servidor.js';

// .env local (desenvolvimento); em produção as variáveis vêm do ambiente.
try {
  process.loadEnvFile();
} catch {
  /* sem .env */
}

const cfg = lerConfig();
const relay = criarRelay(cfg);

relay.servidor.listen(cfg.porta, () => {
  console.log(
    `[relay] ouvindo em :${cfg.porta} (WebSocket /ingest, GET /health)` +
      (cfg.saidaTeste ? ` | MODO TESTE: grava em ${cfg.saidaTeste}` : '') +
      (cfg.origensPermitidas.length ? ` | origens: ${cfg.origensPermitidas.join(', ')}` : ' | AVISO: ALLOWED_ORIGINS vazio'),
  );
});

const sair = () => {
  console.log('[relay] encerrando…');
  void relay.fechar().then(() => process.exit(0));
  setTimeout(() => process.exit(0), 8_000).unref();
};
process.on('SIGINT', sair);
process.on('SIGTERM', sair);
