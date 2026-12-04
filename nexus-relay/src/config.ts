/** Configuração do relay (variáveis de ambiente). */

export interface Config {
  porta: number;
  /** Mesmo RELAY_SECRET do nexus-backend (assina o token curto da transmissão). */
  segredo: string;
  /** Origens (URL do frontend) que podem abrir a transmissão. Vazio: qualquer uma (só em desenvolvimento). */
  origensPermitidas: string[];
  /** Com valor, grava o FLV neste arquivo em vez de enviar ao YouTube (teste local). */
  saidaTeste: string;
  ffmpeg: string;
  /** Limite de sessões simultâneas (cada uma é um ffmpeg codificando 720p). */
  maxSessoes: number;
}

export function lerConfig(env: NodeJS.ProcessEnv = process.env): Config {
  const segredo = (env.RELAY_SECRET ?? '').trim();
  if (segredo.length < 32) {
    throw new Error('RELAY_SECRET ausente ou curto (mínimo 32 caracteres). Use o mesmo valor do nexus-backend.');
  }
  return {
    porta: Number(env.PORT || 3010),
    segredo,
    origensPermitidas: (env.ALLOWED_ORIGINS ?? '')
      .split(',')
      .map((o) => o.trim().replace(/\/$/, ''))
      .filter(Boolean),
    saidaTeste: (env.RELAY_TEST_OUTPUT ?? '').trim(),
    ffmpeg: (env.FFMPEG_PATH ?? '').trim() || 'ffmpeg',
    maxSessoes: Number(env.RELAY_MAX_SESSOES || 20),
  };
}
