/** Gravação local da saída do estúdio (.webm), independente da transmissão. */
import { escolherMime } from './transmissor';

// Para o arquivo baixado, VP9/VP8 (o webm com H.264 não abre em todos os players).
const MIMES_ARQUIVO = ['video/webm;codecs=vp9,opus', 'video/webm;codecs=vp8,opus', 'video/webm'];

export class GravacaoLocal {
  private recorder: MediaRecorder | null = null;
  private partes: Blob[] = [];
  private mime = 'video/webm';

  get gravando() {
    return this.recorder?.state === 'recording';
  }

  iniciar(stream: MediaStream) {
    if (this.gravando) return;
    this.partes = [];
    this.mime = escolherMime(MIMES_ARQUIVO) || 'video/webm';
    this.recorder = new MediaRecorder(stream, { mimeType: this.mime, videoBitsPerSecond: 4_000_000 });
    this.recorder.ondataavailable = (ev) => {
      if (ev.data.size) this.partes.push(ev.data);
    };
    this.recorder.start(1000);
  }

  parar(): Promise<Blob | null> {
    const r = this.recorder;
    this.recorder = null;
    if (!r || r.state === 'inactive') return Promise.resolve(null);
    return new Promise((resolve) => {
      r.onstop = () => resolve(new Blob(this.partes, { type: this.mime.split(';')[0] }));
      r.stop();
    });
  }
}

export function baixarArquivo(blob: Blob, nome: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = nome;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 10_000);
}

export function nomeDaGravacao(titulo: string, quando = new Date()): string {
  const base = titulo
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .replace(/[^a-zA-Z0-9]+/g, '-')
    .replace(/^-|-$/g, '')
    .toLowerCase()
    .slice(0, 60);
  const p = (n: number) => String(n).padStart(2, '0');
  const data = `${quando.getFullYear()}-${p(quando.getMonth() + 1)}-${p(quando.getDate())}_${p(quando.getHours())}${p(quando.getMinutes())}`;
  return `${base || 'aula-ao-vivo'}_${data}.webm`;
}
