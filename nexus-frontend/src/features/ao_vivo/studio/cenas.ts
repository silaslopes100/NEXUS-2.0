/**
 * Cenas do estúdio e a geometria de cada uma (TS puro, sem DOM: testável).
 *
 * A saída é sempre 1280x720. O "fundo" ocupa o quadro inteiro (encaixado sem cortar) e a câmera
 * pode aparecer em picture-in-picture num dos quatro cantos.
 */

export const LARGURA = 1280;
export const ALTURA = 720;
export const FPS = 30;

export type CenaId = 'tela_camera' | 'slides_camera' | 'camera' | 'tela';
export type Fundo = 'tela' | 'slides' | 'camera';
export type Canto = 'sup_esq' | 'sup_dir' | 'inf_esq' | 'inf_dir';
export type FormatoPip = 'circulo' | 'retangulo';
export type Transicao = 'corte' | 'fade';

export interface Retangulo {
  x: number;
  y: number;
  w: number;
  h: number;
}

export interface ConfigPip {
  canto: Canto;
  /** Largura do PiP como fração da largura do quadro (0,12 a 0,45). */
  tamanho: number;
  formato: FormatoPip;
}

export interface Cena {
  id: CenaId;
  nome: string;
  atalho: string;
  fundo: Fundo;
  pip: boolean;
}

export const CENAS: Cena[] = [
  { id: 'tela_camera', nome: 'Tela + câmera', atalho: '1', fundo: 'tela', pip: true },
  { id: 'slides_camera', nome: 'Slides + câmera', atalho: '2', fundo: 'slides', pip: true },
  { id: 'camera', nome: 'Só câmera', atalho: '3', fundo: 'camera', pip: false },
  { id: 'tela', nome: 'Tela cheia', atalho: '4', fundo: 'tela', pip: false },
];

export const PIP_PADRAO: ConfigPip = { canto: 'inf_dir', tamanho: 0.22, formato: 'retangulo' };
export const DURACAO_FADE_MS = 400;
const MARGEM = 24;

export const cenaDoAtalho = (tecla: string): Cena | undefined => CENAS.find((c) => c.atalho === tecla);
export const cenaPorId = (id: CenaId): Cena => CENAS.find((c) => c.id === id)!;

export const limitarTamanho = (t: number) => Math.min(0.45, Math.max(0.12, t));

/** Retângulo do PiP dentro do quadro (círculo: quadrado; retângulo: 16:9). */
export function retanguloPip(pip: ConfigPip, largura = LARGURA, altura = ALTURA): Retangulo {
  const w = Math.round(largura * limitarTamanho(pip.tamanho));
  const h = pip.formato === 'circulo' ? w : Math.round((w * 9) / 16);
  const esquerda = pip.canto === 'sup_esq' || pip.canto === 'inf_esq';
  const topo = pip.canto === 'sup_esq' || pip.canto === 'sup_dir';
  return {
    x: esquerda ? MARGEM : largura - w - MARGEM,
    y: topo ? MARGEM : altura - h - MARGEM,
    w,
    h,
  };
}

/**
 * Onde desenhar uma fonte (largura x altura) dentro de um retângulo.
 * `conter`: cabe inteira, com faixas (tela, slides). `cobrir`: preenche e corta (câmera).
 */
export function encaixar(origemW: number, origemH: number, alvo: Retangulo, modo: 'conter' | 'cobrir'): Retangulo {
  if (origemW <= 0 || origemH <= 0) return { ...alvo };
  const escalaW = alvo.w / origemW;
  const escalaH = alvo.h / origemH;
  const escala = modo === 'conter' ? Math.min(escalaW, escalaH) : Math.max(escalaW, escalaH);
  const w = origemW * escala;
  const h = origemH * escala;
  return { x: alvo.x + (alvo.w - w) / 2, y: alvo.y + (alvo.h - h) / 2, w, h };
}

/** Opacidade da cena nova durante a transição (1 = transição concluída). */
export function progressoTransicao(transicao: Transicao, inicioMs: number, agoraMs: number): number {
  if (transicao === 'corte') return 1;
  return Math.min(1, Math.max(0, (agoraMs - inicioMs) / DURACAO_FADE_MS));
}
