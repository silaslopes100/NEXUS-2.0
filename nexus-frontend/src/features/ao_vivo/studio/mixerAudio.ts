/**
 * Mixer de áudio (WebAudio): microfone + áudio da tela, com ganho, mudo e medidor de nível.
 * A saída é uma única trilha, somada ao vídeo do canvas para transmitir e gravar.
 */

export type CanalId = 'microfone' | 'tela';

interface Canal {
  fonte: MediaStreamAudioSourceNode;
  ganho: GainNode;
  analisador: AnalyserNode;
  amostras: Float32Array<ArrayBuffer>;
  volume: number;
  mudo: boolean;
}

export class MixerAudio {
  private ctx: AudioContext;
  private destino: MediaStreamAudioDestinationNode;
  private canais = new Map<CanalId, Canal>();

  constructor() {
    this.ctx = new AudioContext({ sampleRate: 48000 });
    this.destino = this.ctx.createMediaStreamDestination();
  }

  /** Trilha mixada (sempre existe, mesmo sem canais: silêncio). */
  get trilha(): MediaStreamTrack {
    return this.destino.stream.getAudioTracks()[0];
  }

  async retomar() {
    if (this.ctx.state === 'suspended') await this.ctx.resume();
  }

  conectar(id: CanalId, stream: MediaStream) {
    this.remover(id);
    if (!stream.getAudioTracks().length) return;
    const fonte = this.ctx.createMediaStreamSource(stream);
    const ganho = this.ctx.createGain();
    const analisador = this.ctx.createAnalyser();
    analisador.fftSize = 1024;
    fonte.connect(analisador);
    fonte.connect(ganho).connect(this.destino);
    const anterior = this.estado(id);
    const canal: Canal = {
      fonte, ganho, analisador, amostras: new Float32Array(new ArrayBuffer(analisador.fftSize * 4)),
      volume: anterior.volume, mudo: anterior.mudo,
    };
    this.canais.set(id, canal);
    this.aplicar(canal);
  }

  remover(id: CanalId) {
    const canal = this.canais.get(id);
    if (!canal) return;
    canal.fonte.disconnect();
    canal.ganho.disconnect();
    this.canais.delete(id);
    this.memoria.set(id, { volume: canal.volume, mudo: canal.mudo });
  }

  tem(id: CanalId) {
    return this.canais.has(id);
  }

  private memoria = new Map<CanalId, { volume: number; mudo: boolean }>();

  estado(id: CanalId): { volume: number; mudo: boolean } {
    const c = this.canais.get(id);
    return c ? { volume: c.volume, mudo: c.mudo } : this.memoria.get(id) ?? { volume: 1, mudo: false };
  }

  definirVolume(id: CanalId, volume: number) {
    const c = this.canais.get(id);
    const v = Math.min(2, Math.max(0, volume));
    if (c) {
      c.volume = v;
      this.aplicar(c);
    } else this.memoria.set(id, { ...this.estado(id), volume: v });
  }

  definirMudo(id: CanalId, mudo: boolean) {
    const c = this.canais.get(id);
    if (c) {
      c.mudo = mudo;
      this.aplicar(c);
    } else this.memoria.set(id, { ...this.estado(id), mudo });
  }

  /** Nível de pico após o ganho, de 0 a 1 (0 se mudo ou sem canal). */
  nivel(id: CanalId): number {
    const c = this.canais.get(id);
    if (!c || c.mudo) return 0;
    c.analisador.getFloatTimeDomainData(c.amostras);
    let pico = 0;
    for (const a of c.amostras) pico = Math.max(pico, Math.abs(a));
    return Math.min(1, pico * c.volume);
  }

  private aplicar(c: Canal) {
    c.ganho.gain.setTargetAtTime(c.mudo ? 0 : c.volume, this.ctx.currentTime, 0.02);
  }

  async fechar() {
    for (const id of [...this.canais.keys()]) this.remover(id);
    await this.ctx.close();
  }
}
