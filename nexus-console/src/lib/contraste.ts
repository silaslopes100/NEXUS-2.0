/**
 * Avisos de legibilidade do tema escolhido, com base em como o NEXUS usa as cores:
 * botões de destaque têm texto escuro (#0B0F19), botões primários têm texto branco, links usam o
 * tom 400 da cor primária sobre o fundo escuro, e no tema claro o texto de destaque usa uma versão
 * escurecida da cor (mesma regra de src/lib/tema.ts).
 */
import { contraste, gerarEscala, hexParaRgb, hexValido } from './tema';

export const FUNDO_ESCURO = '#0B0F19';
export const FUNDO_CLARO = '#FFFFFF';
export const TEXTO_ESCURO = '#0B0F19';

export const rgbParaHex = ([r, g, b]: [number, number, number]) =>
  `#${[r, g, b].map((c) => c.toString(16).padStart(2, '0')).join('')}`.toUpperCase();

const escurecer = (hex: string, t: number) =>
  rgbParaHex(hexParaRgb(hex).map((c) => Math.round(c * (1 - t))) as [number, number, number]);

export interface Aviso {
  nivel: 'erro' | 'atencao';
  texto: string;
}

export function avisosDeContraste(corPrimaria: string, corDestaque: string): Aviso[] {
  if (!hexValido(corPrimaria) || !hexValido(corDestaque)) return [{ nivel: 'erro', texto: 'Use cores no formato #RRGGBB.' }];
  const avisos: Aviso[] = [];
  const minimo = (a: string, b: string, limite: number, texto: string, nivel: Aviso['nivel'] = 'atencao') => {
    const valor = contraste(a, b);
    if (valor < limite) avisos.push({ nivel, texto: `${texto} (contraste ${valor.toFixed(1)}:1, mínimo ${limite}:1).` });
  };
  minimo(corDestaque, TEXTO_ESCURO, 4.5, 'Texto escuro sobre a cor de destaque fica difícil de ler nos botões principais', 'erro');
  minimo(corPrimaria, '#FFFFFF', 4.5, 'Texto branco sobre a cor primária fica difícil de ler nos botões e selos');
  minimo(rgbParaHex(gerarEscala(corPrimaria)['400']), FUNDO_ESCURO, 4.5, 'Links e ícones na cor primária ficam apagados no tema escuro');
  minimo(corDestaque, FUNDO_ESCURO, 3, 'A cor de destaque some sobre o fundo escuro');
  minimo(escurecer(corDestaque, 0.45), FUNDO_CLARO, 4.5, 'Textos na cor de destaque ficam fracos no tema claro');
  return avisos;
}
