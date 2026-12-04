import { createCipheriv, createHash, randomBytes } from 'node:crypto';
import { EventEmitter } from 'node:events';
import type { AddressInfo } from 'node:net';
import { PassThrough } from 'node:stream';
import jwt from 'jsonwebtoken';
import { afterEach, describe, expect, it } from 'vitest';
import WebSocket from 'ws';
import type { Config } from '../src/config.js';
import { lerConfig } from '../src/config.js';
import { argumentos, destinoRtmp, lerProgresso, type ProcessoFfmpeg } from '../src/ffmpeg.js';
import { criarRelay, type Relay } from '../src/servidor.js';
import { abrirDestino, mascarar, validarDestino } from '../src/validacao.js';

const SEGREDO = 'segredo-de-teste-do-relay-com-mais-de-32-caracteres';
const ORIGEM = 'https://escola.exemplo.com';
const RTMP = 'rtmp://a.rtmp.youtube.com/live2';
const CHAVE = 'abcd-1234-efgh-5678';

class FfmpegFalso extends EventEmitter implements ProcessoFfmpeg {
  stdin = new PassThrough();
  stderr = new PassThrough();
  exitCode: number | null = null;
  recebido: Buffer[] = [];
  constructor(
    readonly comando: string,
    readonly args: string[],
  ) {
    super();
    this.stdin.on('data', (b: Buffer) => this.recebido.push(b));
    this.stdin.on('finish', () => this.sair(0));
  }
  kill() {
    this.sair(null);
    return true;
  }
  sair(codigo: number | null) {
    if (this.exitCode !== null) return;
    this.exitCode = codigo ?? 255;
    this.emit('exit', codigo, codigo === null ? 'SIGKILL' : null);
  }
}

const cfg = (extra: Partial<Config> = {}): Config => ({
  porta: 0,
  segredo: SEGREDO,
  origensPermitidas: [ORIGEM],
  saidaTeste: '',
  ffmpeg: 'ffmpeg',
  maxSessoes: 5,
  ...extra,
});

/** Como o backend: AES-256-GCM com chave derivada do RELAY_SECRET; base64url(nonce || cifrado || tag). */
function selar(destino: object, segredo = SEGREDO): string {
  const chave = createHash('sha256').update(`nexus-relay-destino:${segredo}`, 'utf8').digest();
  const nonce = randomBytes(12);
  const cifra = createCipheriv('aes-256-gcm', chave, nonce);
  const corpo = Buffer.concat([cifra.update(JSON.stringify(destino), 'utf8'), cifra.final()]);
  return Buffer.concat([nonce, corpo, cifra.getAuthTag()]).toString('base64url');
}

const token = (claims: object = {}, segredo = SEGREDO, opcoes: jwt.SignOptions = {}) =>
  jwt.sign({ sid: 'aula-1', sub: 'prof-1', turma_id: 't-1', dst: selar({ rtmpUrl: RTMP, streamKey: CHAVE }, segredo), ...claims }, segredo, {
    algorithm: 'HS256',
    audience: 'nexus-relay',
    expiresIn: 120,
    ...opcoes,
  });

let relay: Relay | null = null;
let processos: FfmpegFalso[] = [];
let logs: string[] = [];

async function subir(c: Config = cfg()) {
  processos = [];
  logs = [];
  relay = criarRelay(c, {
    iniciar: (comando, args) => {
      const p = new FfmpegFalso(comando, args);
      processos.push(p);
      return p;
    },
    log: (m) => logs.push(m),
  });
  await new Promise<void>((r) => relay!.servidor.listen(0, '127.0.0.1', r));
  return `ws://127.0.0.1:${(relay.servidor.address() as AddressInfo).port}`;
}

afterEach(async () => {
  await relay?.fechar();
  relay = null;
});

interface Conexao {
  ws: WebSocket;
  mensagens: Array<{ tipo: string; [k: string]: unknown }>;
  fechou: Promise<{ codigo: number; motivo: string }>;
  proxima: (tipo: string) => Promise<{ tipo: string; [k: string]: unknown }>;
}

function abrir(url: string, origem = ORIGEM): Promise<Conexao> {
  const ws = new WebSocket(`${url}/ingest`, { origin: origem });
  const mensagens: Conexao['mensagens'] = [];
  const esperas: Array<[string, (m: Conexao['mensagens'][number]) => void]> = [];
  ws.on('message', (d, binario) => {
    if (binario) return;
    const m = JSON.parse(d.toString());
    mensagens.push(m);
    for (const [i, [tipo, fn]] of esperas.entries()) {
      if (tipo === m.tipo) {
        esperas.splice(i, 1);
        fn(m);
        break;
      }
    }
  });
  const fechou = new Promise<{ codigo: number; motivo: string }>((r) =>
    ws.on('close', (codigo, motivo) => r({ codigo, motivo: motivo.toString() })),
  );
  const proxima = (tipo: string) =>
    new Promise<Conexao['mensagens'][number]>((r) => {
      const ja = mensagens.find((m) => m.tipo === tipo);
      if (ja) r(ja);
      else esperas.push([tipo, r]);
    });
  return new Promise((resolve, reject) => {
    ws.on('open', () => resolve({ ws, mensagens, fechou, proxima }));
    ws.on('error', reject);
  });
}

const inicio = (extra: object = {}) => JSON.stringify({ token: token(), ...extra });

describe('relay', () => {
  it('valida, inicia o ffmpeg e repassa o vídeo; fecha o stdin ao sair', async () => {
    const url = await subir();
    const c = await abrir(url);
    c.ws.send(inicio());
    await c.proxima('pronto');
    expect(processos).toHaveLength(1);
    const p = processos[0];
    expect(p.args.at(-1)).toBe(`${RTMP}/${CHAVE}`);
    expect(p.args).toEqual(expect.arrayContaining(['-c:v', 'libx264', '-f', 'flv', '-i', 'pipe:0']));

    c.ws.send(Buffer.from([1, 2, 3]));
    c.ws.send(Buffer.from([4, 5]));
    await new Promise((r) => setTimeout(r, 50));
    expect(Buffer.concat(p.recebido)).toEqual(Buffer.from([1, 2, 3, 4, 5]));
    expect(relay!.sessoes.size).toBe(1);

    c.ws.close(1000);
    await c.fechou;
    await new Promise((r) => setTimeout(r, 50));
    expect(p.exitCode).toBe(0); // stdin fechado -> ffmpeg finaliza
    expect(relay!.sessoes.size).toBe(0);
    // A chave nunca aparece inteira nos logs.
    expect(logs.join('\n')).not.toContain(CHAVE);
  });

  it('recusa token inválido, vencido, de outro segredo ou sem destino válido (4001)', async () => {
    const url = await subir();
    for (const t of [
      'lixo',
      token({}, 'outro-segredo-qualquer-com-mais-de-32-caracteres'),
      token({}, SEGREDO, { expiresIn: -10 }),
      token({}, SEGREDO, { audience: 'outra-coisa' }),
      token({ dst: undefined }),
      token({ dst: selar({ rtmpUrl: RTMP, streamKey: CHAVE }, 'outro-segredo-qualquer-com-mais-de-32-caracteres') }),
      token({ dst: 'adulterado' }),
    ]) {
      const c = await abrir(url);
      c.ws.send(inicio({ token: t }));
      expect((await c.fechou).codigo).toBe(4001);
    }
    expect(processos).toHaveLength(0);
  });

  it('recusa origem não permitida (4003)', async () => {
    const url = await subir();
    const c = await abrir(url, 'https://site-malicioso.com');
    expect((await c.fechou).codigo).toBe(4003);
  });

  it('recusa destino fora do YouTube, chave inválida e pedido sem token (4400)', async () => {
    const url = await subir();
    for (const frame of [
      { token: token({ dst: selar({ rtmpUrl: 'rtmp://evil.example.com/live', streamKey: CHAVE }) }) },
      { token: token({ dst: selar({ rtmpUrl: RTMP, streamKey: 'chave com espaço' }) }) },
      { token: 1 },
    ]) {
      const c = await abrir(url);
      c.ws.send(JSON.stringify(frame));
      expect((await c.fechou).codigo).toBe(4400);
    }
    expect(processos).toHaveLength(0);
  });

  it('ignora servidor e chave enviados pelo navegador: usa só o destino do token', async () => {
    const url = await subir();
    const c = await abrir(url);
    c.ws.send(inicio({ rtmpUrl: 'rtmp://a.rtmp.youtube.com/live2', streamKey: 'chave-do-canal-pessoal' }));
    await c.proxima('pronto');
    expect(processos[0].args.at(-1)).toBe(`${RTMP}/${CHAVE}`);
  });

  it('nova conexão da mesma aula substitui a anterior (4409)', async () => {
    const url = await subir();
    const a = await abrir(url);
    a.ws.send(inicio());
    await a.proxima('pronto');
    const b = await abrir(url);
    b.ws.send(inicio());
    await b.proxima('pronto');
    expect((await a.fechou).codigo).toBe(4409);
    expect(processos).toHaveLength(2);
    expect(relay!.sessoes.get('aula-1')?.ffmpeg).toBe(processos[1]);
  });

  it('envia métricas do ffmpeg e avisa quando o envio cai (4500)', async () => {
    const url = await subir();
    const c = await abrir(url);
    c.ws.send(inicio());
    await c.proxima('pronto');
    processos[0].stderr.write('frame=  60 fps= 30 q=21.0 size=   640kB time=00:00:02.00 bitrate=2621.4kbits/s speed=1.00x\r');
    const m = await c.proxima('metricas');
    expect(m).toMatchObject({ fps: 30, kbps: 2621.4, velocidade: 1 });

    processos[0].stderr.write(`[rtmp] erro ao conectar em ${RTMP}/${CHAVE}\n`);
    processos[0].sair(1);
    const erro = await c.proxima('erro');
    expect(String(erro.mensagem)).toMatch(/parou/);
    expect((await c.fechou).codigo).toBe(4500);
    expect(logs.join('\n')).not.toContain(CHAVE);
  }, 10_000);

  it('modo de teste grava em arquivo em vez de enviar ao YouTube', async () => {
    const url = await subir(cfg({ saidaTeste: 'saida.flv' }));
    const c = await abrir(url);
    c.ws.send(inicio());
    await c.proxima('pronto');
    expect(processos[0].args.slice(-2)).toEqual(['-y', 'saida.flv']);
  });

  it('GET /health', async () => {
    const url = await subir();
    const r = await fetch(`${url.replace('ws', 'http')}/health`);
    expect(await r.json()).toEqual({ ok: true, sessoes: 0, modo: 'youtube' });
  });
});

describe('funções puras', () => {
  it('lê o progresso do ffmpeg', () => {
    expect(lerProgresso('frame= 1 fps=0.0 q=0.0 size= 0kB time=00:00:00.00 bitrate=N/A speed=N/A')).toEqual({
      fps: 0,
      kbps: undefined,
      velocidade: undefined,
    });
    expect(lerProgresso('[flv @ 0x1] aviso qualquer')).toBeNull();
  });

  it('abre o destino selado e recusa o adulterado', () => {
    expect(abrirDestino(selar({ rtmpUrl: RTMP, streamKey: CHAVE }), SEGREDO)).toEqual({ rtmpUrl: RTMP, streamKey: CHAVE });
    const selado = Buffer.from(selar({ rtmpUrl: RTMP, streamKey: CHAVE }), 'base64url');
    selado[20] ^= 1;
    expect(() => abrirDestino(selado.toString('base64url'), SEGREDO)).toThrow();
  });

  it('mascara a chave e monta o destino', () => {
    expect(mascarar(`rtmp://x/live2/${CHAVE}`, CHAVE)).toBe('rtmp://x/live2/abcd****');
    expect(destinoRtmp(`${RTMP}/`, CHAVE)).toBe(`${RTMP}/${CHAVE}`);
    expect(argumentos('rtmp://a/b')).not.toContain('-y');
  });

  it('aceita os servidores RTMP/RTMPS do YouTube', () => {
    expect(() => validarDestino('rtmps://a.rtmps.youtube.com:443/live2', CHAVE)).not.toThrow();
    expect(() => validarDestino('rtmp://b.rtmp.youtube.com/live2?backup=1', CHAVE)).not.toThrow();
    expect(() => validarDestino('rtmp://a.rtmp.youtube.com/live2?x=1', CHAVE)).toThrow();
    expect(() => validarDestino('rtmp://youtube.com.evil.net/live2', CHAVE)).toThrow();
  });

  it('exige RELAY_SECRET forte', () => {
    expect(() => lerConfig({ RELAY_SECRET: 'curto' })).toThrow(/RELAY_SECRET/);
    expect(lerConfig({ RELAY_SECRET: SEGREDO, ALLOWED_ORIGINS: 'https://a.com/, https://b.com' }).origensPermitidas).toEqual([
      'https://a.com',
      'https://b.com',
    ]);
  });
});
