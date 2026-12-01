import { create } from 'zustand';
import { apiClient } from '@/api/client';
import type { Modulo, PerfilOpcional } from '@/lib/modulos';
import { COR_DESTAQUE_PADRAO, COR_PRIMARIA_PADRAO } from '@/lib/tema';

/** Situação da licença de uso (null quando a instalação não exige licença). */
export interface LicencaPublica {
  situacao: 'ativa' | 'aviso' | 'carencia' | 'suspensa';
  valida_ate: string | null;
  /** Dias até o vencimento (negativo depois de vencida). */
  dias_restantes: number | null;
  /** Primeiro dia com o acesso suspenso, se não houver pagamento. */
  suspensao_em: string | null;
}

/** Configuração white-label da instalação (GET /instalacao/config, definida pelo Console). */
export interface ConfigInstalacao {
  versao: number;
  edicao: 'completo' | 'ead';
  edicao_nome: string;
  marca: {
    nome: string;
    nome_curto: string;
    subtitulo: string;
    instituicao: string;
    prefixo_codigos: string;
  };
  tema: {
    cor_primaria: string;
    cor_destaque: string;
    padrao: 'escuro' | 'claro';
    permitir_alternar: boolean;
  };
  logos: { logo: string | null; logo_negativo: string | null };
  icones: Record<string, string>;
  modulos_ativos: string[];
  perfis_ativos: string[];
  licenca?: LicencaPublica | null;
}

/** Padrão embutido = instalação original. Usado até a API responder (ou se ela falhar). */
export const CONFIG_PADRAO: ConfigInstalacao = {
  versao: 0,
  edicao: 'completo',
  edicao_nome: 'Completo',
  marca: {
    nome: 'NEXUS 2.0',
    nome_curto: 'NEXUS',
    subtitulo: 'Plataforma Educacional Integrada',
    instituicao: 'ETADEMP',
    prefixo_codigos: 'NX',
  },
  tema: { cor_primaria: COR_PRIMARIA_PADRAO, cor_destaque: COR_DESTAQUE_PADRAO, padrao: 'escuro', permitir_alternar: true },
  logos: { logo: null, logo_negativo: null },
  icones: {},
  modulos_ativos: [],
  perfis_ativos: [],
  licenca: null,
};

const CHAVE_CACHE = 'nexus-instalacao';

function lerCache(): ConfigInstalacao | null {
  try {
    const bruto = localStorage.getItem(CHAVE_CACHE);
    if (!bruto) return null;
    const cfg = JSON.parse(bruto) as ConfigInstalacao;
    return cfg && typeof cfg.versao === 'number' && cfg.marca && cfg.tema ? cfg : null;
  } catch {
    return null;
  }
}

function gravarCache(cfg: ConfigInstalacao): void {
  try {
    localStorage.setItem(CHAVE_CACHE, JSON.stringify(cfg));
  } catch {
    // Sem storage (aba privada etc.): a config vale só para esta sessão.
  }
}

interface InstalacaoState {
  config: ConfigInstalacao;
  /** false = ainda no padrão embutido: tudo liberado, como na instalação original. */
  doServidor: boolean;
  carregar: () => Promise<void>;
  /** A API respondeu 402 (licença suspensa): mostra a tela de suspensão e confere de novo. */
  marcarLicencaSuspensa: () => void;
  moduloAtivo: (modulo: Modulo) => boolean;
  perfilAtivo: (perfil: string) => boolean;
}

const PERFIS_OPCIONAIS: readonly string[] = ['polo', 'escola', 'professor', 'financeiro', 'logistica'] satisfies PerfilOpcional[];

const cache = lerCache();

export const useInstalacaoStore = create<InstalacaoState>((set, get) => ({
  config: cache ?? CONFIG_PADRAO,
  doServidor: cache !== null,
  carregar: async () => {
    try {
      const { data } = await apiClient.get<ConfigInstalacao>('/instalacao/config');
      if (!data || typeof data.versao !== 'number' || !data.marca) return;
      gravarCache(data);
      set({ config: data, doServidor: true });
    } catch {
      // API fora do ar: segue com o cache ou o padrão.
    }
  },
  marcarLicencaSuspensa: () => {
    const { config } = get();
    if (config.licenca?.situacao !== 'suspensa') {
      set({
        config: {
          ...config,
          licenca: { valida_ate: null, dias_restantes: null, suspensao_em: null, ...config.licenca, situacao: 'suspensa' },
        },
      });
    }
    void get().carregar();
  },
  moduloAtivo: (modulo) => !get().doServidor || get().config.modulos_ativos.includes(modulo),
  perfilAtivo: (perfil) =>
    !get().doServidor || !PERFIS_OPCIONAIS.includes(perfil) || get().config.perfis_ativos.includes(perfil),
}));

// Disparado pelo cliente da API ao receber 402 "licenca_suspensa" (evento evita import circular).
export const EVENTO_LICENCA_SUSPENSA = 'nexus:licenca-suspensa';
if (typeof window !== 'undefined') {
  window.addEventListener(EVENTO_LICENCA_SUSPENSA, () => useInstalacaoStore.getState().marcarLicencaSuspensa());
}

export const useLicenca = () => useInstalacaoStore((s) => s.config.licenca ?? null);

// Hooks de conveniência (re-renderizam quando a config chega).
export const useMarca = () => useInstalacaoStore((s) => s.config.marca);
export const useModuloAtivo = (modulo: Modulo) =>
  useInstalacaoStore((s) => !s.doServidor || s.config.modulos_ativos.includes(modulo));
export const useModuloAtivoFn = () => {
  const doServidor = useInstalacaoStore((s) => s.doServidor);
  const ativos = useInstalacaoStore((s) => s.config.modulos_ativos);
  return (modulo: Modulo) => !doServidor || ativos.includes(modulo);
};
export const usePerfilAtivoFn = () => {
  const doServidor = useInstalacaoStore((s) => s.doServidor);
  const ativos = useInstalacaoStore((s) => s.config.perfis_ativos);
  return (perfil: string) => !doServidor || !PERFIS_OPCIONAIS.includes(perfil) || ativos.includes(perfil);
};
