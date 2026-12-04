/** Processo ffmpeg de uma transmissão: webm (stdin) -> H.264/AAC em FLV -> RTMP do YouTube. */
import { spawn, type ChildProcess } from 'node:child_process';
import type { Writable } from 'node:stream';

export interface ProcessoFfmpeg {
  stdin: Writable | null;
  stderr: NodeJS.ReadableStream | null;
  pid?: number;
  killed?: boolean;
  exitCode: number | null;
  kill(sinal?: NodeJS.Signals): boolean;
  on(evento: 'exit', fn: (codigo: number | null, sinal: NodeJS.Signals | null) => void): unknown;
  on(evento: 'error', fn: (erro: Error) => void): unknown;
}

export type Iniciador = (comando: string, args: string[]) => ProcessoFfmpeg;

export const iniciarProcesso: Iniciador = (comando, args) =>
  spawn(comando, args, { stdio: ['pipe', 'ignore', 'pipe'], windowsHide: true }) as ChildProcess & ProcessoFfmpeg;

export function destinoRtmp(rtmpUrl: string, streamKey: string): string {
  return `${rtmpUrl.replace(/\/+$/, '')}/${streamKey}`;
}

/** Argumentos do ffmpeg. `destino`: URL RTMP com a chave, ou um arquivo .flv no modo de teste. */
export function argumentos(destino: string): string[] {
  return [
    '-hide_banner',
    '-loglevel', 'warning',
    '-stats',
    '-fflags', '+genpts',
    '-thread_queue_size', '1024',
    '-i', 'pipe:0',
    '-map', '0:v:0',
    '-map', '0:a:0?',
    '-c:v', 'libx264',
    '-preset', 'veryfast',
    '-tune', 'zerolatency',
    '-r', '30',
    '-s', '1280x720',
    '-b:v', '2500k',
    '-maxrate', '2500k',
    '-bufsize', '5000k',
    '-g', '60',
    '-keyint_min', '60',
    '-sc_threshold', '0',
    '-pix_fmt', 'yuv420p',
    '-c:a', 'aac',
    '-b:a', '128k',
    '-ar', '44100',
    '-ac', '2',
    '-f', 'flv',
    ...(destino.includes('://') ? [] : ['-y']),
    destino,
  ];
}

export interface Progresso {
  fps?: number;
  kbps?: number;
  velocidade?: number;
}

/** Lê a linha de progresso do ffmpeg: "frame=  90 fps= 30 ... bitrate=2511.2kbits/s speed=1.01x". */
export function lerProgresso(linha: string): Progresso | null {
  if (!linha.includes('frame=')) return null;
  const num = (re: RegExp) => {
    const m = linha.match(re);
    return m ? Number(m[1]) : undefined;
  };
  const p: Progresso = {
    fps: num(/fps=\s*([\d.]+)/),
    kbps: num(/bitrate=\s*([\d.]+)kbits\/s/),
    velocidade: num(/speed=\s*([\d.]+)x/),
  };
  return p.fps === undefined && p.kbps === undefined && p.velocidade === undefined ? null : p;
}
