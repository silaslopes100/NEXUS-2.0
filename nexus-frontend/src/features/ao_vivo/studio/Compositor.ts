/**
 * Compõe as fontes num <canvas> 1280x720 a 30 fps.
 *
 * O relógio é um timer num Web Worker: `requestAnimationFrame` para quando a aba fica em segundo
 * plano (o professor costuma estar em outra aba mostrando a tela), e o timer do worker não.
 */
import {
  ALTURA,
  CENAS,
  Cena,
  CenaId,
  ConfigPip,
  FPS,
  LARGURA,
  PIP_PADRAO,
  Retangulo,
  Transicao,
  cenaPorId,
  encaixar,
  progressoTransicao,
  retanguloPip,
} from './cenas';
import { FundoVirtual } from './fundoVirtual';

type Desenhavel = HTMLVideoElement | HTMLCanvasElement | ImageBitmap;

export interface FontesCompositor {
  tela: HTMLVideoElement | null;
  camera: HTMLVideoElement | null;
  slide: ImageBitmap | null;
}

const FUNDO = '#0f172a';

function dimensoes(fonte: Desenhavel): [number, number] {
  return fonte instanceof HTMLVideoElement ? [fonte.videoWidth, fonte.videoHeight] : [fonte.width, fonte.height];
}

function pronta(fonte: Desenhavel | null): fonte is Desenhavel {
  if (!fonte) return false;
  const [w, h] = dimensoes(fonte);
  return w > 0 && h > 0;
}

function criarRelogio(fps: number, tique: () => void): () => void {
  const codigo = `let t=null;onmessage=(e)=>{clearInterval(t);if(e.data>0)t=setInterval(()=>postMessage(0),e.data)}`;
  try {
    const url = URL.createObjectURL(new Blob([codigo], { type: 'text/javascript' }));
    const worker = new Worker(url);
    worker.onmessage = tique;
    worker.postMessage(Math.round(1000 / fps));
    return () => {
      worker.postMessage(0);
      worker.terminate();
      URL.revokeObjectURL(url);
    };
  } catch {
    const id = window.setInterval(tique, Math.round(1000 / fps));
    return () => window.clearInterval(id);
  }
}

export class Compositor {
  readonly canvas: HTMLCanvasElement;
  private ctx: CanvasRenderingContext2D;
  private pararRelogio: (() => void) | null = null;
  fontes: FontesCompositor = { tela: null, camera: null, slide: null };
  readonly fundoCamera = new FundoVirtual();
  pip: ConfigPip = { ...PIP_PADRAO };
  transicao: Transicao = 'fade';
  private cena: Cena = CENAS[0];
  private anterior: Cena | null = null;
  private inicioTransicao = 0;
  /** Quadro da câmera já com o fundo virtual, calculado uma vez por quadro e só se a cena usar a câmera. */
  private cameraDoQuadro: Desenhavel | null | undefined;

  constructor(canvas?: HTMLCanvasElement) {
    this.canvas = canvas ?? document.createElement('canvas');
    this.canvas.width = LARGURA;
    this.canvas.height = ALTURA;
    const ctx = this.canvas.getContext('2d', { alpha: false });
    if (!ctx) throw new Error('Canvas 2D indisponível neste navegador.');
    this.ctx = ctx;
  }

  get cenaAtual(): CenaId {
    return this.cena.id;
  }

  trocarCena(id: CenaId) {
    if (id === this.cena.id) return;
    this.anterior = this.cena;
    this.cena = cenaPorId(id);
    this.inicioTransicao = performance.now();
  }

  iniciar() {
    if (!this.pararRelogio) this.pararRelogio = criarRelogio(FPS, () => this.desenhar());
  }

  parar() {
    this.pararRelogio?.();
    this.pararRelogio = null;
  }

  /** Fluxo de vídeo do canvas (as trilhas de áudio vêm do mixer). */
  capturar(): MediaStream {
    return this.canvas.captureStream(FPS);
  }

  desenhar() {
    const { ctx } = this;
    this.cameraDoQuadro = undefined;
    ctx.globalAlpha = 1;
    ctx.fillStyle = FUNDO;
    ctx.fillRect(0, 0, LARGURA, ALTURA);
    const alfa = this.anterior ? progressoTransicao(this.transicao, this.inicioTransicao, performance.now()) : 1;
    if (this.anterior && alfa < 1) {
      this.desenharCena(this.anterior);
      ctx.globalAlpha = alfa;
      ctx.fillStyle = FUNDO;
      ctx.fillRect(0, 0, LARGURA, ALTURA);
    } else {
      this.anterior = null;
    }
    this.desenharCena(this.cena);
    ctx.globalAlpha = 1;
  }

  private desenharCena(cena: Cena) {
    const quadro: Retangulo = { x: 0, y: 0, w: LARGURA, h: ALTURA };
    const { tela, slide } = this.fontes;
    const camera = cena.fundo === 'camera' || cena.pip ? this.camera() : null;
    const fundo = cena.fundo === 'tela' ? tela : cena.fundo === 'slides' ? slide : camera;
    if (pronta(fundo)) {
      this.desenharFonte(fundo, quadro, cena.fundo === 'camera' ? 'cobrir' : 'conter');
    } else {
      this.aviso(
        cena.fundo === 'tela' ? 'Compartilhe a tela' : cena.fundo === 'slides' ? 'Abra um PDF de slides' : 'Ligue a câmera',
      );
    }
    if (cena.pip && pronta(camera)) this.desenharPip(camera);
  }

  private camera(): Desenhavel | null {
    if (this.cameraDoQuadro === undefined) {
      const video = this.fontes.camera;
      this.cameraDoQuadro = video && this.fundoCamera.aplicar(video);
    }
    return this.cameraDoQuadro;
  }

  private desenharFonte(fonte: Desenhavel, alvo: Retangulo, modo: 'conter' | 'cobrir') {
    const [w, h] = dimensoes(fonte);
    const r = encaixar(w, h, alvo, modo);
    this.ctx.save();
    this.ctx.beginPath();
    this.ctx.rect(alvo.x, alvo.y, alvo.w, alvo.h);
    this.ctx.clip();
    this.ctx.drawImage(fonte, r.x, r.y, r.w, r.h);
    this.ctx.restore();
  }

  private desenharPip(camera: Desenhavel) {
    const r = retanguloPip(this.pip);
    const { ctx } = this;
    ctx.save();
    ctx.beginPath();
    if (this.pip.formato === 'circulo') {
      ctx.arc(r.x + r.w / 2, r.y + r.h / 2, r.w / 2, 0, Math.PI * 2);
    } else {
      ctx.roundRect(r.x, r.y, r.w, r.h, 14);
    }
    ctx.clip();
    this.desenharFonte(camera, r, 'cobrir');
    ctx.restore();
    ctx.save();
    ctx.lineWidth = 4;
    ctx.strokeStyle = 'rgba(255,255,255,0.85)';
    ctx.beginPath();
    if (this.pip.formato === 'circulo') ctx.arc(r.x + r.w / 2, r.y + r.h / 2, r.w / 2, 0, Math.PI * 2);
    else ctx.roundRect(r.x, r.y, r.w, r.h, 14);
    ctx.stroke();
    ctx.restore();
  }

  private aviso(texto: string) {
    const { ctx } = this;
    ctx.save();
    ctx.fillStyle = '#64748b';
    ctx.font = '600 32px system-ui, sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(texto, LARGURA / 2, ALTURA / 2);
    ctx.restore();
  }
}
