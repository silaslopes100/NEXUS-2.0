/**
 * Cores da marca em tempo de execução.
 *
 * O tailwind.config.js faz a paleta `blue` (cor primária) e as cores `nexus.*` lerem variáveis
 * CSS cujo padrão é o visual original. Quando a instalação define outra cor primária/de destaque,
 * esta função gera a escala 50–950 e grava as variáveis em <html>. As variáveis `--c-blue-*` se
 * espelham no tema claro (mesma regra de ACCENT_MIRROR do tailwind.config.js), por isso precisam
 * ser recalculadas ao alternar claro/escuro.
 */
export const COR_PRIMARIA_PADRAO = '#2563EB';
export const COR_DESTAQUE_PADRAO = '#FFB800';

export type Modo = 'dark' | 'light';
type Rgb = [number, number, number];

const TONS = ['50', '100', '200', '300', '400', '500', '600', '700', '800', '900', '950'] as const;
type Tom = (typeof TONS)[number];

// Mistura com branco (tons claros) ou preto (tons escuros) a partir da cor base no tom 600.
const MISTURA: Record<Tom, { com: 'branco' | 'preto' | null; t: number }> = {
  '50': { com: 'branco', t: 0.95 },
  '100': { com: 'branco', t: 0.9 },
  '200': { com: 'branco', t: 0.78 },
  '300': { com: 'branco', t: 0.62 },
  '400': { com: 'branco', t: 0.38 },
  '500': { com: 'branco', t: 0.17 },
  '600': { com: null, t: 0 },
  '700': { com: 'preto', t: 0.17 },
  '800': { com: 'preto', t: 0.34 },
  '900': { com: 'preto', t: 0.48 },
  '950': { com: 'preto', t: 0.64 },
};

// Igual a ACCENT_MIRROR do tailwind.config.js.
const ESPELHO_CLARO: Partial<Record<Tom, Tom>> = {
  '50': '900', '100': '800', '200': '800', '300': '700', '400': '600', '800': '200', '900': '100', '950': '50',
};

export const hexValido = (hex: string): boolean => /^#[0-9a-fA-F]{6}$/.test(hex);

export function hexParaRgb(hex: string): Rgb {
  const n = parseInt(hex.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

const misturar = (cor: Rgb, alvo: Rgb, t: number): Rgb =>
  cor.map((c, i) => Math.round(c + (alvo[i] - c) * t)) as Rgb;

export function gerarEscala(hex: string): Record<Tom, Rgb> {
  const base = hexParaRgb(hex);
  return Object.fromEntries(
    TONS.map((tom) => {
      const { com, t } = MISTURA[tom];
      const cor = com === null ? base : misturar(base, com === 'branco' ? [255, 255, 255] : [0, 0, 0], t);
      return [tom, cor];
    }),
  ) as Record<Tom, Rgb>;
}

const triplo = (rgb: Rgb) => rgb.join(' ');

/** Variáveis CSS para as cores informadas (vazio para as que forem o padrão original). */
export function variaveisDoTema(corPrimaria: string, corDestaque: string, modo: Modo): Record<string, string> {
  const vars: Record<string, string> = {};
  const primaria = corPrimaria.toUpperCase();
  if (hexValido(primaria) && primaria !== COR_PRIMARIA_PADRAO) {
    const escala = gerarEscala(primaria);
    for (const tom of TONS) {
      const fonte = modo === 'light' ? ESPELHO_CLARO[tom] ?? tom : tom;
      vars[`--c-blue-${tom}`] = triplo(escala[fonte]);
    }
    for (const tom of ['400', '600', '700', '800', '900'] as const) vars[`--marca-${tom}`] = triplo(escala[tom]);
  }
  const destaque = corDestaque.toUpperCase();
  if (hexValido(destaque) && destaque !== COR_DESTAQUE_PADRAO) {
    const base = hexParaRgb(destaque);
    vars['--destaque'] = triplo(base);
    vars['--destaque-hover'] = triplo(misturar(base, [0, 0, 0], 0.1));
    vars['--destaque-claro'] = triplo(misturar(base, [255, 255, 255], 0.55));
    // Texto na cor de destaque sobre fundo claro precisa ser bem mais escuro para ser legível.
    vars['--destaque-texto-claro'] = triplo(misturar(base, [0, 0, 0], 0.45));
  }
  return vars;
}

const NOMES_GERENCIADOS = [
  ...TONS.map((t) => `--c-blue-${t}`),
  ...['400', '600', '700', '800', '900'].map((t) => `--marca-${t}`),
  '--destaque', '--destaque-hover', '--destaque-claro', '--destaque-texto-claro',
];

/** Aplica (ou remove, voltando ao CSS original) as variáveis de cor da marca em <html>. */
export function aplicarCoresDaMarca(corPrimaria: string, corDestaque: string, modo: Modo, alvo?: HTMLElement): void {
  const el = alvo ?? (typeof document !== 'undefined' ? document.documentElement : undefined);
  if (!el) return;
  const vars = variaveisDoTema(corPrimaria, corDestaque, modo);
  for (const nome of NOMES_GERENCIADOS) {
    if (vars[nome]) el.style.setProperty(nome, vars[nome]);
    else el.style.removeProperty(nome);
  }
}

/** Contraste WCAG entre duas cores (1 a 21). O Console usa para avisar combinações ilegíveis. */
export function contraste(a: string, b: string): number {
  const lum = (hex: string) => {
    const [r, g, bl] = hexParaRgb(hex).map((c) => {
      const s = c / 255;
      return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * r + 0.7152 * g + 0.0722 * bl;
  };
  const [l1, l2] = [lum(a), lum(b)].sort((x, y) => y - x);
  return (l1 + 0.05) / (l2 + 0.05);
}
