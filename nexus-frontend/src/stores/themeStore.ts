import { create } from 'zustand';
import { aplicarCoresDaMarca } from '@/lib/tema';
import { ConfigInstalacao, useInstalacaoStore } from '@/stores/instalacaoStore';

export type Theme = 'dark' | 'light';

const STORAGE_KEY = 'nexus-theme';

const temaPadrao = (cfg: ConfigInstalacao): Theme => (cfg.tema.padrao === 'claro' ? 'light' : 'dark');

/** Preferência salva pelo usuário; se a instalação não permite alternar, vale o tema padrão dela. */
const lerTema = (cfg: ConfigInstalacao): Theme => {
  if (!cfg.tema.permitir_alternar) return temaPadrao(cfg);
  try {
    const salvo = localStorage.getItem(STORAGE_KEY);
    return salvo === 'light' || salvo === 'dark' ? salvo : temaPadrao(cfg);
  } catch {
    return temaPadrao(cfg);
  }
};

const aplicarTema = (theme: Theme, cfg: ConfigInstalacao, salvar: boolean) => {
  const html = document.documentElement;
  if (theme === 'light') html.dataset.theme = 'light';
  else delete html.dataset.theme;
  // As variáveis da cor primária se espelham no tema claro: recalcula a cada troca.
  aplicarCoresDaMarca(cfg.tema.cor_primaria, cfg.tema.cor_destaque, theme);
  if (!salvar) return;
  try {
    localStorage.setItem(STORAGE_KEY, theme);
  } catch {
    // Sem storage (aba privada etc.): o tema vale só para esta sessão.
  }
};

interface ThemeState {
  theme: Theme;
  /** A instalação permite ao usuário alternar entre claro e escuro. */
  podeAlternar: boolean;
  toggle: () => void;
}

const configInicial = useInstalacaoStore.getState().config;
const temaInicial = lerTema(configInicial);
aplicarTema(temaInicial, configInicial, false);

export const useThemeStore = create<ThemeState>((set, get) => ({
  theme: temaInicial,
  podeAlternar: configInicial.tema.permitir_alternar,
  toggle: () => {
    const cfg = useInstalacaoStore.getState().config;
    if (!cfg.tema.permitir_alternar) return;
    const theme: Theme = get().theme === 'dark' ? 'light' : 'dark';
    aplicarTema(theme, cfg, true);
    set({ theme });
  },
}));

// Config nova do servidor (cores, tema padrão ou permissão de alternar): reaplica.
useInstalacaoStore.subscribe((estado, anterior) => {
  if (estado.config === anterior.config) return;
  const cfg = estado.config;
  const theme = lerTema(cfg);
  aplicarTema(theme, cfg, false);
  useThemeStore.setState({ theme, podeAlternar: cfg.tema.permitir_alternar });
});
