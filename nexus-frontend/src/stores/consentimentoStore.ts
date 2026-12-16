import { create } from 'zustand';

/** null = ainda não escolheu (vale como "só necessários"). */
export type EscolhaCookies = 'todos' | 'necessarios' | null;

const CHAVE = 'nexus-cookies';

const ler = (): EscolhaCookies => {
  try {
    const salvo = localStorage.getItem(CHAVE);
    return salvo === 'todos' || salvo === 'necessarios' ? salvo : null;
  } catch {
    return null;
  }
};

interface ConsentimentoState {
  escolha: EscolhaCookies;
  /** null apaga a escolha e mostra o aviso de novo. */
  definir: (escolha: EscolhaCookies) => void;
}

export const useConsentimentoStore = create<ConsentimentoState>((set) => ({
  escolha: ler(),
  definir: (escolha) => {
    try {
      if (escolha) localStorage.setItem(CHAVE, escolha);
      else localStorage.removeItem(CHAVE);
    } catch {
      // Sem storage (aba privada etc.): a escolha vale só para esta sessão.
    }
    set({ escolha });
  },
}));
