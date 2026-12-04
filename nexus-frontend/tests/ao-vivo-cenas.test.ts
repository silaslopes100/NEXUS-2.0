import { describe, expect, it } from 'vitest';
import {
  ALTURA,
  CENAS,
  DURACAO_FADE_MS,
  LARGURA,
  cenaDoAtalho,
  encaixar,
  progressoTransicao,
  retanguloPip,
} from '@/features/ao_vivo/studio/cenas';

describe('cenas do estúdio', () => {
  it('tem as 4 cenas com atalhos 1 a 4', () => {
    expect(CENAS.map((c) => c.atalho)).toEqual(['1', '2', '3', '4']);
    expect(cenaDoAtalho('2')?.id).toBe('slides_camera');
    expect(cenaDoAtalho('5')).toBeUndefined();
  });

  it('posiciona o PiP retangular (16:9) em cada canto, dentro do quadro', () => {
    const base = { tamanho: 0.25, formato: 'retangulo' as const };
    const infDir = retanguloPip({ ...base, canto: 'inf_dir' });
    expect(infDir).toEqual({ x: LARGURA - 320 - 24, y: ALTURA - 180 - 24, w: 320, h: 180 });
    expect(retanguloPip({ ...base, canto: 'sup_esq' })).toMatchObject({ x: 24, y: 24 });
    expect(retanguloPip({ ...base, canto: 'sup_dir' })).toMatchObject({ x: LARGURA - 344, y: 24 });
    expect(retanguloPip({ ...base, canto: 'inf_esq' })).toMatchObject({ x: 24, y: ALTURA - 204 });
  });

  it('PiP em círculo é quadrado e o tamanho fica entre 12% e 45%', () => {
    const r = retanguloPip({ canto: 'sup_esq', tamanho: 0.2, formato: 'circulo' });
    expect(r.w).toBe(r.h);
    expect(retanguloPip({ canto: 'sup_esq', tamanho: 0.9, formato: 'retangulo' }).w).toBe(Math.round(LARGURA * 0.45));
    expect(retanguloPip({ canto: 'sup_esq', tamanho: 0.01, formato: 'retangulo' }).w).toBe(Math.round(LARGURA * 0.12));
  });

  it('encaixa sem cortar (conter) e preenchendo (cobrir)', () => {
    const quadro = { x: 0, y: 0, w: 1280, h: 720 };
    // Slide 4:3 fica com faixas laterais.
    expect(encaixar(1024, 768, quadro, 'conter')).toEqual({ x: 160, y: 0, w: 960, h: 720 });
    // Câmera 4:3 cobrindo 16:9 sobra em cima e embaixo.
    expect(encaixar(640, 480, quadro, 'cobrir')).toEqual({ x: 0, y: -120, w: 1280, h: 960 });
    expect(encaixar(0, 0, quadro, 'conter')).toEqual(quadro);
  });

  it('fade progride de 0 a 1; corte é imediato', () => {
    expect(progressoTransicao('corte', 0, 0)).toBe(1);
    expect(progressoTransicao('fade', 1000, 1000)).toBe(0);
    expect(progressoTransicao('fade', 1000, 1000 + DURACAO_FADE_MS / 2)).toBeCloseTo(0.5);
    expect(progressoTransicao('fade', 1000, 1000 + DURACAO_FADE_MS * 2)).toBe(1);
  });
});
