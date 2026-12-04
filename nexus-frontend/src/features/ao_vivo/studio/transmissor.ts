/**
 * Envia a saída do estúdio ao nexus-relay, que repassa ao YouTube (RTMP).
 *
 * Protocolo (WebSocket):
 *  1. cliente -> relay, 1º frame (texto): `{token, rtmpUrl, streamKey}`. A chave nunca vai na URL.
 *  2. relay -> cliente: `{tipo: 'pronto'}`; a partir daí o cliente manda o webm do MediaRecorder em
 *     fatias binárias de 1 s.
 *  3. relay -> cliente: `{tipo: 'metricas', kbps, fps, velocidade}` a cada ~2 s; `{tipo: 'erro', mensagem}`.
 *
 * Se a conexão cair, reconecta com um token novo e backoff; cada conexão é um webm novo (cabeçalho
 * próprio), e o relay reinicia o ffmpeg. Códigos de fechamento 4001/4003/4400/4409 não reconectam.
 */

export type EstadoTransmissao = 'parado' | 'conectando' | 'no_ar' | 'reconectando' | 'erro';

export interface Metricas {
  /** kbps enviados pelo navegador ao relay. */
  kbpsEnvio: number;
  /** kbps que o ffmpeg está mandando ao YouTube (informado pelo relay). */
  kbpsSaida?: number;
  fps?: number;
  velocidade?: number;
  /** Segundos no ar desde o início (somando as reconexões). */
  segundosNoAr: number;
}

export interface SocketLike {
  readyState: number;
  binaryType: string;
  bufferedAmount: number;
  onopen: ((ev: unknown) => void) | null;
  onmessage: ((ev: { data: unknown }) => void) | null;
  onclose: ((ev: { code: number; reason: string }) => void) | null;
  onerror: ((ev: unknown) => void) | null;
  send(dados: string | Blob | ArrayBuffer): void;
  close(code?: number, reason?: string): void;
}

export interface RecorderLike {
  state: string;
  ondataavailable: ((ev: { data: Blob }) => void) | null;
  onerror?: ((ev: unknown) => void) | null;
  start(timeslice?: number): void;
  stop(): void;
}

export interface OpcoesTransmissor {
  stream: MediaStream;
  /** Token curto do backend + URL do relay. */
  obterAcesso: () => Promise<{ token: string; url: string }>;
  rtmpUrl: string;
  streamKey: string;
  onEstado?: (estado: EstadoTransmissao, mensagem?: string) => void;
  onMetricas?: (m: Metricas) => void;
  criarSocket?: (url: string) => SocketLike;
  criarRecorder?: (stream: MediaStream) => RecorderLike;
  agendar?: (fn: () => void, ms: number) => unknown;
  cancelar?: (id: unknown) => void;
  agora?: () => number;
}

export const CODIGOS_FINAIS = new Set([4001, 4003, 4400, 4409]);
export const ESPERAS_MS = [1000, 2000, 4000, 8000, 10000, 10000];
const ABERTO = 1;
const LIMITE_BUFFER = 8 * 1024 * 1024;

export const MIMES_PREFERIDOS = [
  'video/webm;codecs=h264,opus',
  'video/webm;codecs=vp8,opus',
  'video/webm;codecs=vp9,opus',
  'video/webm',
];

export function escolherMime(
  candidatos: string[] = MIMES_PREFERIDOS,
  suporta: (m: string) => boolean = (m) => MediaRecorder.isTypeSupported(m),
): string {
  return candidatos.find(suporta) ?? '';
}

/** Mostra só o começo da chave (ex.: em mensagens e logs). */
export function mascararChave(chave: string): string {
  const limpa = (chave || '').trim();
  if (limpa.length <= 4) return '••••';
  return `${limpa.slice(0, 4)}${'•'.repeat(Math.min(12, limpa.length - 4))}`;
}

function recorderPadrao(stream: MediaStream): RecorderLike {
  const mimeType = escolherMime();
  return new MediaRecorder(stream, {
    mimeType: mimeType || undefined,
    videoBitsPerSecond: 3_000_000,
    audioBitsPerSecond: 128_000,
  }) as unknown as RecorderLike;
}

export class Transmissor {
  private o: Required<Omit<OpcoesTransmissor, 'onEstado' | 'onMetricas'>> &
    Pick<OpcoesTransmissor, 'onEstado' | 'onMetricas'>;
  private socket: SocketLike | null = null;
  private recorder: RecorderLike | null = null;
  private tentativas = 0;
  private timer: unknown = null;
  private encerrado = true;
  private _estado: EstadoTransmissao = 'parado';
  private bytesJanela = 0;
  private inicioJanela = 0;
  private acumuladoNoAr = 0;
  private inicioNoAr: number | null = null;
  private ultimas: Partial<Metricas> = {};

  constructor(opcoes: OpcoesTransmissor) {
    this.o = {
      criarSocket: (url) => new WebSocket(url) as unknown as SocketLike,
      criarRecorder: recorderPadrao,
      agendar: (fn, ms) => window.setTimeout(fn, ms),
      cancelar: (id) => window.clearTimeout(id as number),
      agora: () => Date.now(),
      ...opcoes,
    };
  }

  get estado() {
    return this._estado;
  }

  iniciar() {
    if (!this.encerrado) return;
    this.encerrado = false;
    this.tentativas = 0;
    this.acumuladoNoAr = 0;
    void this.conectar('conectando');
  }

  /** Para de vez (não reconecta). */
  parar() {
    this.encerrado = true;
    if (this.timer !== null) this.o.cancelar(this.timer);
    this.timer = null;
    this.fecharConexao(1000, 'fim');
    this.mudar('parado');
  }

  private mudar(estado: EstadoTransmissao, mensagem?: string) {
    if (estado !== 'no_ar' && this.inicioNoAr !== null) {
      this.acumuladoNoAr += this.o.agora() - this.inicioNoAr;
      this.inicioNoAr = null;
    }
    if (estado === 'no_ar' && this.inicioNoAr === null) this.inicioNoAr = this.o.agora();
    this._estado = estado;
    this.o.onEstado?.(estado, mensagem);
  }

  private async conectar(estado: 'conectando' | 'reconectando') {
    this.mudar(estado);
    let acesso: { token: string; url: string };
    try {
      acesso = await this.o.obterAcesso();
    } catch (e) {
      const det = (e as { response?: { status?: number; data?: { detail?: string } } })?.response;
      if (det?.status && det.status < 500 && det.status !== 429) {
        this.encerrado = true;
        this.mudar('erro', det.data?.detail || 'Não foi possível autorizar a transmissão.');
        return;
      }
      this.reagendar('Sem resposta do servidor ao autorizar a transmissão.');
      return;
    }
    if (this.encerrado) return;
    if (!acesso.url) {
      this.encerrado = true;
      this.mudar('erro', 'Servidor de transmissão não configurado.');
      return;
    }

    const socket = this.o.criarSocket(acesso.url);
    socket.binaryType = 'arraybuffer';
    this.socket = socket;
    socket.onopen = () => {
      socket.send(JSON.stringify({ token: acesso.token, rtmpUrl: this.o.rtmpUrl, streamKey: this.o.streamKey }));
    };
    socket.onmessage = (ev) => {
      if (typeof ev.data !== 'string') return;
      let msg: { tipo?: string; mensagem?: string; kbps?: number; fps?: number; velocidade?: number };
      try {
        msg = JSON.parse(ev.data);
      } catch {
        return;
      }
      if (msg.tipo === 'pronto') this.comecarEnvio(socket);
      else if (msg.tipo === 'metricas') {
        this.ultimas = { kbpsSaida: msg.kbps, fps: msg.fps, velocidade: msg.velocidade };
        this.emitirMetricas();
      } else if (msg.tipo === 'erro' && msg.mensagem) this.o.onEstado?.(this._estado, msg.mensagem);
    };
    socket.onclose = (ev) => {
      if (this.socket !== socket) return;
      this.pararRecorder();
      this.socket = null;
      if (this.encerrado) return;
      if (CODIGOS_FINAIS.has(ev.code)) {
        this.encerrado = true;
        this.mudar('erro', ev.reason || 'O servidor de transmissão recusou a conexão.');
        return;
      }
      this.reagendar(ev.reason || 'Conexão com o servidor de transmissão perdida.');
    };
    socket.onerror = () => undefined; // o onclose vem em seguida
  }

  private comecarEnvio(socket: SocketLike) {
    this.tentativas = 0;
    const recorder = this.o.criarRecorder(this.o.stream);
    this.recorder = recorder;
    this.bytesJanela = 0;
    this.inicioJanela = this.o.agora();
    recorder.ondataavailable = (ev) => {
      if (!ev.data || ev.data.size === 0 || socket.readyState !== ABERTO) return;
      if (socket.bufferedAmount > LIMITE_BUFFER) {
        // A rede não está dando conta: recomeçar é melhor que acumular minutos de atraso.
        socket.close(4499, 'Conexão lenta demais para transmitir.');
        return;
      }
      socket.send(ev.data);
      this.bytesJanela += ev.data.size;
      this.emitirMetricas();
    };
    recorder.start(1000);
    this.mudar('no_ar');
    this.emitirMetricas();
  }

  private emitirMetricas() {
    const agora = this.o.agora();
    const segundos = Math.max(1, (agora - this.inicioJanela) / 1000);
    const kbpsEnvio = Math.round((this.bytesJanela * 8) / 1000 / segundos);
    if (agora - this.inicioJanela > 5000) {
      this.bytesJanela = 0;
      this.inicioJanela = agora;
    }
    const noAr = this.acumuladoNoAr + (this.inicioNoAr !== null ? agora - this.inicioNoAr : 0);
    this.o.onMetricas?.({ ...this.ultimas, kbpsEnvio, segundosNoAr: Math.floor(noAr / 1000) });
  }

  private reagendar(motivo: string) {
    if (this.tentativas >= ESPERAS_MS.length) {
      this.encerrado = true;
      this.mudar('erro', `${motivo} Tentativas esgotadas.`);
      return;
    }
    const espera = ESPERAS_MS[this.tentativas++];
    this.mudar('reconectando', motivo);
    this.timer = this.o.agendar(() => {
      this.timer = null;
      if (!this.encerrado) void this.conectar('reconectando');
    }, espera);
  }

  private pararRecorder() {
    const r = this.recorder;
    this.recorder = null;
    if (r && r.state !== 'inactive') {
      r.ondataavailable = null;
      r.stop();
    }
  }

  private fecharConexao(code: number, motivo: string) {
    this.pararRecorder();
    const s = this.socket;
    this.socket = null;
    if (s && s.readyState <= ABERTO) s.close(code, motivo);
  }
}
