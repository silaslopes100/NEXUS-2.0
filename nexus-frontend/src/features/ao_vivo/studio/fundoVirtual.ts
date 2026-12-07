/**
 * Fundo virtual da câmera: desfoque ou imagem atrás da pessoa.
 *
 * A pessoa é recortada pelo modelo de segmentação do MediaPipe, que roda no próprio navegador
 * (nenhum quadro sai da máquina). O modelo e o wasm são servidos pelo próprio site e só
 * são baixados quando o professor liga o efeito.
 */
import type { ImageSegmenter } from '@mediapipe/tasks-vision';
import wasmLoaderPath from '@mediapipe/tasks-vision/vision_wasm_internal.js?url';
import wasmBinaryPath from '@mediapipe/tasks-vision/vision_wasm_internal.wasm?url';
import { encaixar } from './cenas';

export type ModoFundo = 'nenhum' | 'desfoque' | 'imagem';

// O modelo trabalha em 256x256: segmentar em 640x360 dá borda boa e custa pouco por quadro.
const MASCARA_W = 640;
const MASCARA_H = 360;
const DESFOQUE_PX = 14;

let segmentador: Promise<ImageSegmenter> | null = null;

function carregarSegmentador(): Promise<ImageSegmenter> {
  if (!segmentador) {
    segmentador = import('@mediapipe/tasks-vision').then(({ ImageSegmenter }) =>
      ImageSegmenter.createFromOptions(
        { wasmLoaderPath, wasmBinaryPath },
        {
          baseOptions: { modelAssetPath: `${import.meta.env.BASE_URL}modelos/selfie_segmenter.tflite` },
          runningMode: 'VIDEO',
          outputConfidenceMasks: true,
          outputCategoryMask: false,
        },
      ),
    );
    segmentador.catch(() => (segmentador = null)); // deixa tentar de novo no próximo clique
  }
  return segmentador;
}

/** Copia a confiança (0 = fundo, 1 = pessoa) para o canal alfa dos pixels RGBA. */
export function mascaraParaAlfa(confianca: Float32Array, pixels: Uint8ClampedArray) {
  for (let i = 0; i < confianca.length; i++) pixels[i * 4 + 3] = confianca[i] * 255;
}

function canvas2d(w: number, h: number): [HTMLCanvasElement, CanvasRenderingContext2D] {
  const c = document.createElement('canvas');
  c.width = w;
  c.height = h;
  const ctx = c.getContext('2d');
  if (!ctx) throw new Error('Canvas 2D indisponível neste navegador.');
  return [c, ctx];
}

export class FundoVirtual {
  private modo: ModoFundo = 'nenhum';
  private imagem: ImageBitmap | null = null;
  private seg: ImageSegmenter | null = null;
  private ultimoTempo = 0;
  private readonly entrada = canvas2d(MASCARA_W, MASCARA_H);
  private readonly mascara = canvas2d(MASCARA_W, MASCARA_H);
  private readonly pixels = new ImageData(MASCARA_W, MASCARA_H);
  private readonly saida = canvas2d(1, 1);

  /** Troca o efeito. Carrega o modelo na primeira vez (pode levar alguns segundos). */
  async ativar(modo: ModoFundo, imagem?: ImageBitmap) {
    if (modo !== 'nenhum') this.seg = await carregarSegmentador();
    if (imagem) {
      this.imagem?.close();
      this.imagem = imagem;
    }
    this.modo = modo;
  }

  /** Quadro da câmera com o fundo aplicado; sem efeito, devolve o próprio vídeo. */
  aplicar(video: HTMLVideoElement): HTMLVideoElement | HTMLCanvasElement {
    const { seg, imagem, modo } = this;
    const w = video.videoWidth;
    const h = video.videoHeight;
    if (modo === 'nenhum' || !seg || !w || !h || (modo === 'imagem' && !imagem)) return video;

    const [entrada, entradaCtx] = this.entrada;
    const [mascara, mascaraCtx] = this.mascara;
    entradaCtx.drawImage(video, 0, 0, MASCARA_W, MASCARA_H);
    // O MediaPipe exige carimbos de tempo sempre crescentes.
    this.ultimoTempo = Math.max(performance.now(), this.ultimoTempo + 1);
    seg.segmentForVideo(entrada, this.ultimoTempo, (r) => {
      const m = r.confidenceMasks?.[0];
      if (m?.width !== MASCARA_W || m.height !== MASCARA_H) return;
      mascaraParaAlfa(m.getAsFloat32Array(), this.pixels.data);
      mascaraCtx.putImageData(this.pixels, 0, 0);
    });

    const [saida, ctx] = this.saida;
    if (saida.width !== w || saida.height !== h) {
      saida.width = w;
      saida.height = h;
    }
    // Máscara ampliada (suaviza a borda) -> pessoa recortada -> fundo por baixo.
    ctx.globalCompositeOperation = 'copy';
    ctx.drawImage(mascara, 0, 0, w, h);
    ctx.globalCompositeOperation = 'source-in';
    ctx.drawImage(video, 0, 0, w, h);
    ctx.globalCompositeOperation = 'destination-over';
    if (modo === 'desfoque') {
      ctx.filter = `blur(${DESFOQUE_PX}px)`;
      ctx.drawImage(video, 0, 0, w, h);
      ctx.filter = 'none';
    } else if (imagem) {
      const r = encaixar(imagem.width, imagem.height, { x: 0, y: 0, w, h }, 'cobrir');
      ctx.drawImage(imagem, r.x, r.y, r.w, r.h);
    }
    ctx.globalCompositeOperation = 'source-over';
    return saida;
  }
}
