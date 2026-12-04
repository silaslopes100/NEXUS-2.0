import { describe, expect, it } from 'vitest';
import {
  ESPERAS_MS,
  type EstadoTransmissao,
  type RecorderLike,
  type SocketLike,
  Transmissor,
  escolherMime,
  mascararChave,
} from '@/features/ao_vivo/studio/transmissor';

class SocketFalso implements SocketLike {
  readyState = 0;
  binaryType = 'blob';
  bufferedAmount = 0;
  enviados: Array<string | Blob | ArrayBuffer> = [];
  fechadoCom: number | null = null;
  onopen: ((ev: unknown) => void) | null = null;
  onmessage: ((ev: { data: unknown }) => void) | null = null;
  onclose: ((ev: { code: number; reason: string }) => void) | null = null;
  onerror: ((ev: unknown) => void) | null = null;
  constructor(public url: string) {}
  send(d: string | Blob | ArrayBuffer) {
    this.enviados.push(d);
  }
  close(code = 1000) {
    this.fechadoCom = code;
    this.readyState = 3;
  }
  // helpers do teste
  abrir() {
    this.readyState = 1;
    this.onopen?.({});
  }
  receber(msg: object) {
    this.onmessage?.({ data: JSON.stringify(msg) });
  }
  cair(code = 1006, reason = '') {
    this.readyState = 3;
    this.onclose?.({ code, reason });
  }
}

class RecorderFalso implements RecorderLike {
  state = 'inactive';
  ondataavailable: ((ev: { data: Blob }) => void) | null = null;
  start() {
    this.state = 'recording';
  }
  stop() {
    this.state = 'inactive';
  }
  emitir(bytes: number) {
    this.ondataavailable?.({ data: new Blob([new Uint8Array(bytes)]) });
  }
}

const tick = () => new Promise((r) => setTimeout(r, 0));

function montar(acesso: () => Promise<{ token: string; url: string }> = async () => ({ token: 't1', url: 'ws://relay/ingest' })) {
  const sockets: SocketFalso[] = [];
  const recorders: RecorderFalso[] = [];
  const agendados: Array<{ fn: () => void; ms: number }> = [];
  const estados: Array<[EstadoTransmissao, string | undefined]> = [];
  const t = new Transmissor({
    stream: {} as MediaStream,
    obterAcesso: acesso,
    rtmpUrl: 'rtmp://a.rtmp.youtube.com/live2',
    streamKey: 'abcd-efgh-ijkl',
    onEstado: (e, m) => estados.push([e, m]),
    criarSocket: (url) => {
      const s = new SocketFalso(url);
      sockets.push(s);
      return s;
    },
    criarRecorder: () => {
      const r = new RecorderFalso();
      recorders.push(r);
      return r;
    },
    agendar: (fn, ms) => agendados.push({ fn, ms }),
    cancelar: () => undefined,
    agora: () => 0,
  });
  return { t, sockets, recorders, agendados, estados };
}

describe('transmissor', () => {
  it('manda credenciais no 1º frame, só grava depois do "pronto" e envia as fatias', async () => {
    const { t, sockets, recorders, estados } = montar();
    t.iniciar();
    await tick();
    expect(t.estado).toBe('conectando');
    const s = sockets[0];
    expect(s.url).toBe('ws://relay/ingest'); // nada de chave na URL
    s.abrir();
    expect(JSON.parse(s.enviados[0] as string)).toEqual({
      token: 't1',
      rtmpUrl: 'rtmp://a.rtmp.youtube.com/live2',
      streamKey: 'abcd-efgh-ijkl',
    });
    expect(recorders).toHaveLength(0);

    s.receber({ tipo: 'pronto' });
    expect(t.estado).toBe('no_ar');
    recorders[0].emitir(1000);
    expect(s.enviados[1]).toBeInstanceOf(Blob);

    t.parar();
    expect(s.fechadoCom).toBe(1000);
    expect(recorders[0].state).toBe('inactive');
    expect(estados.map(([e]) => e)).toEqual(['conectando', 'no_ar', 'parado']);
  });

  it('reconecta com token novo e backoff quando a conexão cai', async () => {
    let n = 0;
    const { t, sockets, agendados } = montar(async () => ({ token: `t${++n}`, url: 'ws://relay/ingest' }));
    t.iniciar();
    await tick();
    sockets[0].abrir();
    sockets[0].receber({ tipo: 'pronto' });
    sockets[0].cair(1006);
    expect(t.estado).toBe('reconectando');
    expect(agendados[0].ms).toBe(ESPERAS_MS[0]);

    agendados[0].fn();
    await tick();
    sockets[1].abrir();
    expect(JSON.parse(sockets[1].enviados[0] as string).token).toBe('t2');
    sockets[1].receber({ tipo: 'pronto' });
    expect(t.estado).toBe('no_ar');
    // Voltou: a contagem de tentativas recomeça.
    sockets[1].cair(1006);
    expect(agendados[1].ms).toBe(ESPERAS_MS[0]);
    t.parar();
  });

  it('não reconecta quando o relay recusa (token/origem inválidos)', async () => {
    const { t, sockets, agendados } = montar();
    t.iniciar();
    await tick();
    sockets[0].abrir();
    sockets[0].cair(4001, 'Token inválido ou expirado.');
    expect(t.estado).toBe('erro');
    expect(agendados).toHaveLength(0);
  });

  it('desiste depois de esgotar as tentativas', async () => {
    const { t, sockets, agendados, estados } = montar();
    t.iniciar();
    await tick();
    for (let i = 0; i < ESPERAS_MS.length; i++) {
      sockets[i].cair(1006);
      agendados[i].fn();
      await tick();
    }
    sockets[ESPERAS_MS.length].cair(1006);
    expect(t.estado).toBe('erro');
    expect(estados.at(-1)?.[1]).toMatch(/Tentativas esgotadas/);
  });

  it('erro 4xx ao pedir o token para sem tentar de novo', async () => {
    const { t, sockets, estados } = montar(async () => {
      throw { response: { status: 503, data: { detail: 'Servidor de transmissão não configurado.' } } };
    });
    t.iniciar();
    await tick();
    expect(sockets).toHaveLength(0);
    expect(t.estado).toBe('reconectando'); // 5xx: tenta de novo

    const outro = montar(async () => {
      throw { response: { status: 409, data: { detail: 'A aula já foi encerrada.' } } };
    });
    outro.t.iniciar();
    await tick();
    expect(outro.t.estado).toBe('erro');
    expect(outro.estados.at(-1)?.[1]).toBe('A aula já foi encerrada.');
    t.parar();
    expect(estados.at(-1)?.[0]).toBe('parado');
  });
});

describe('utilidades', () => {
  it('mascara a chave de transmissão', () => {
    expect(mascararChave('abcd-efgh-ijkl-mnop')).toBe('abcd••••••••••••');
    expect(mascararChave('abc')).toBe('••••');
    expect(mascararChave('abcd-efgh-ijkl-mnop')).not.toContain('efgh');
  });

  it('escolhe o primeiro formato suportado', () => {
    expect(escolherMime(undefined, (m) => m === 'video/webm;codecs=vp8,opus')).toBe('video/webm;codecs=vp8,opus');
    expect(escolherMime(undefined, () => false)).toBe('');
  });
});
