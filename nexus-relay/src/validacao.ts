/**
 * Validação do primeiro frame: o token curto do backend.
 *
 * O destino (servidor RTMP + chave da transmissão no canal do YouTube da escola) vem DENTRO do token,
 * cifrado com AES-256-GCM (claim `dst`). O navegador não escolhe para onde transmitir e não vê a chave.
 */
import { createDecipheriv, createHash } from 'node:crypto';
import jwt from 'jsonwebtoken';

export const AUDIENCIA = 'nexus-relay';

export interface Destino {
  rtmpUrl: string;
  streamKey: string;
}

export interface Credenciais {
  sid: string;
  usuario: string;
  turmaId: string;
  destino: Destino;
}

export interface Inicio {
  token: string;
}

export class Recusa extends Error {
  constructor(
    readonly codigo: number,
    mensagem: string,
  ) {
    super(mensagem);
  }
}

// Códigos de fechamento do WebSocket (o estúdio não reconecta com 4001/4003/4400/4409).
export const FECHAMENTO = {
  tokenInvalido: 4001,
  origem: 4003,
  pedidoInvalido: 4400,
  substituida: 4409,
  ocupado: 4429,
  falhaEnvio: 4500,
} as const;

// Servidores do YouTube; o de backup é "rtmp://b.rtmp.youtube.com/live2?backup=1" (a chave vai depois).
const RTMP_YOUTUBE = /^rtmps?:\/\/([a-z0-9-]+\.)*youtube\.com(:\d{2,5})?(\/[A-Za-z0-9_\-/]*)?(\?backup=1)?$/i;
const CHAVE = /^[A-Za-z0-9_-]{4,128}$/;

export function origemPermitida(origem: string | undefined, permitidas: string[]): boolean {
  if (!permitidas.length) return true;
  return !!origem && permitidas.includes(origem.replace(/\/$/, ''));
}

export function lerInicio(texto: string): Inicio {
  let dados: unknown;
  try {
    dados = JSON.parse(texto);
  } catch {
    throw new Recusa(FECHAMENTO.pedidoInvalido, 'Mensagem inicial inválida.');
  }
  const d = (dados ?? {}) as Partial<Record<keyof Inicio, unknown>>;
  if (typeof d.token !== 'string') {
    throw new Recusa(FECHAMENTO.pedidoInvalido, 'Mensagem inicial incompleta.');
  }
  return { token: d.token };
}

/** Chave AES do destino, derivada do RELAY_SECRET (igual ao backend). */
const chaveDestino = (segredo: string) =>
  createHash('sha256').update(`nexus-relay-destino:${segredo}`, 'utf8').digest();

/** Decifra o claim `dst`: base64url(nonce de 12 bytes || texto cifrado || tag de 16 bytes). */
export function abrirDestino(dst: string, segredo: string): Destino {
  const bruto = Buffer.from(dst, 'base64url');
  if (bruto.length < 12 + 16 + 2) throw new Error('dst curto');
  const decifra = createDecipheriv('aes-256-gcm', chaveDestino(segredo), bruto.subarray(0, 12));
  decifra.setAuthTag(bruto.subarray(bruto.length - 16));
  const texto = Buffer.concat([decifra.update(bruto.subarray(12, bruto.length - 16)), decifra.final()]).toString('utf8');
  const d = JSON.parse(texto) as Partial<Destino>;
  if (typeof d.rtmpUrl !== 'string' || typeof d.streamKey !== 'string') throw new Error('dst incompleto');
  return { rtmpUrl: d.rtmpUrl.trim(), streamKey: d.streamKey.trim() };
}

export function validarToken(token: string, segredo: string): Credenciais {
  try {
    const c = jwt.verify(token, segredo, { algorithms: ['HS256'], audience: AUDIENCIA }) as jwt.JwtPayload;
    if (typeof c.sid !== 'string' || typeof c.sub !== 'string' || typeof c.dst !== 'string') throw new Error('claims');
    return { sid: c.sid, usuario: c.sub, turmaId: String(c.turma_id ?? ''), destino: abrirDestino(c.dst, segredo) };
  } catch {
    throw new Recusa(FECHAMENTO.tokenInvalido, 'Autorização inválida ou expirada. Tente iniciar de novo.');
  }
}

export function validarDestino(rtmpUrl: string, streamKey: string): void {
  if (!RTMP_YOUTUBE.test(rtmpUrl)) {
    throw new Recusa(FECHAMENTO.pedidoInvalido, 'Servidor RTMP não permitido: use o do YouTube.');
  }
  if (!CHAVE.test(streamKey)) {
    throw new Recusa(FECHAMENTO.pedidoInvalido, 'Chave de transmissão em formato inválido.');
  }
}

/** Tira a chave de qualquer texto que vá para log ou para o cliente. */
export function mascarar(texto: string, chave: string): string {
  if (!chave) return texto;
  return texto.split(chave).join(`${chave.slice(0, 4)}****`);
}
