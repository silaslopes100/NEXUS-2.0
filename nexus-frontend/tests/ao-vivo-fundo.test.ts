import { describe, expect, it } from 'vitest';
import { mascaraParaAlfa } from '@/features/ao_vivo/studio/fundoVirtual';

describe('fundo virtual', () => {
  it('copia a confiança da máscara para o canal alfa, sem mexer nas cores', () => {
    const pixels = new Uint8ClampedArray([10, 20, 30, 99, 40, 50, 60, 99]);
    mascaraParaAlfa(new Float32Array([0, 1]), pixels);
    expect(Array.from(pixels)).toEqual([10, 20, 30, 0, 40, 50, 60, 255]);
  });
});
