import { create } from 'zustand';
import { User, Perfil, UserRole } from '@/types/auth';

interface AuthState {
  // Estado em memória (nunca persistido no localStorage)
  user: User | null;
  perfil: Perfil | null;
  permissoes: string[];
  accessToken: string | null;
  refreshToken: string | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  isInitialized: boolean;
  /** Sessão aberta pelo número da licença: só prova/disciplinas, sem editar perfil. */
  viaLicenca: boolean;
<<<<<<< HEAD
  /** Polo/Escola agindo como professor: a API recebe o header X-Perfil-Ativo. */
  modoProfessor: boolean;
=======
  /** Papel assumido em vez do principal ("professor", "escola:<id>", "polo:<id>"...): vai no header X-Perfil-Ativo. */
  perfilAtivo: string | null;
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8

  // Ações
  setSession: (
    accessToken: string,
    refreshToken: string,
    user: User,
    perfil?: Perfil | null,
    permissoes?: string[]
  ) => void;
  setTokens: (accessToken: string, refreshToken: string) => void;
  setUser: (user: User, perfil?: Perfil | null, permissoes?: string[]) => void;
  setLoading: (isLoading: boolean) => void;
  setViaLicenca: (viaLicenca: boolean) => void;
<<<<<<< HEAD
  setModoProfessor: (modoProfessor: boolean) => void;
=======
  setPerfilAtivo: (perfilAtivo: string | null) => void;
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
  setInitialized: (isInitialized: boolean) => void;
  logout: () => void;

  // Helpers de verificação de acesso
  hasRole: (roles: UserRole | UserRole[] | string | string[]) => boolean;
  hasPermission: (permission: string) => boolean;
  getDashboardPath: () => string;
}

export const normalizeUserRole = (role?: string | null): UserRole | null => {
  const normalized = role?.toLowerCase().trim();
  if (normalized === 'coordenador_polo') return 'polo';
  if (normalized === 'secretario_escola') return 'escola';
  if (
    normalized === 'admin'
    || normalized === 'polo'
    || normalized === 'escola'
    || normalized === 'professor'
    || normalized === 'aluno'
    || normalized === 'financeiro'
    || normalized === 'logistica'
  ) {
    return normalized;
  }
  return null;
};

/** Dashboard inicial de cada perfil (login, raiz e "voltar" do acesso negado). */
export const dashboardDoPerfil = (role?: string | null): string => {
  const r = normalizeUserRole(role);
  return r ? `/${r}/dashboard` : '/inicio';
};

/** Ids dos avisos "Todo acesso" já exibidos no login atual (ver AvisosPopupHost). */
export const CHAVE_AVISOS_SESSAO = 'nexus:avisos-vistos-sessao';

const limparAvisosDaSessao = () => {
  try {
    sessionStorage.removeItem(CHAVE_AVISOS_SESSAO);
  } catch {
    /* armazenamento indisponível */
  }
};

export const useAuthStore = create<AuthState>((set, get) => ({
  user: null,
  perfil: null,
  permissoes: [],
  accessToken: null,
  refreshToken: null,
  isAuthenticated: false,
  isLoading: false,
  isInitialized: false,
  viaLicenca: false,
<<<<<<< HEAD
  modoProfessor: false,
=======
  perfilAtivo: null,
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8

  setSession: (accessToken, refreshToken, user, perfil, permissoes = []) => {
    const activePerfil = perfil || user.perfil || null;
    const activePermissoes = permissoes.length > 0 ? permissoes : user.permissoes || [];
    limparAvisosDaSessao();

    set({
      accessToken,
      refreshToken,
      user,
      perfil: activePerfil,
      permissoes: activePermissoes,
      isAuthenticated: true,
      isLoading: false,
      isInitialized: true,
      viaLicenca: false,
<<<<<<< HEAD
      modoProfessor: false,
=======
      perfilAtivo: null,
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
    });
  },

  setTokens: (accessToken, refreshToken) => {
    set({
      accessToken,
      refreshToken,
      isAuthenticated: true,
    });
  },

  setUser: (user, perfil, permissoes = []) => {
    const activePerfil = perfil || user.perfil || null;
    const activePermissoes = permissoes.length > 0 ? permissoes : user.permissoes || [];

    set({
      user,
      perfil: activePerfil,
      permissoes: activePermissoes,
      isAuthenticated: true,
    });
  },

  setLoading: (isLoading) => set({ isLoading }),

  setViaLicenca: (viaLicenca) => set({ viaLicenca }),

<<<<<<< HEAD
  setModoProfessor: (modoProfessor) => set({ modoProfessor }),
=======
  setPerfilAtivo: (perfilAtivo) => set({ perfilAtivo }),
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8

  setInitialized: (isInitialized) => set({ isInitialized }),

  logout: () => {
    limparAvisosDaSessao();
    set({
      user: null,
      perfil: null,
      permissoes: [],
      accessToken: null,
      refreshToken: null,
      isAuthenticated: false,
      isLoading: false,
      isInitialized: true,
      viaLicenca: false,
<<<<<<< HEAD
      modoProfessor: false,
=======
      perfilAtivo: null,
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
    });
  },

  hasRole: (roles) => {
    const { perfil, user } = get();
    const currentRole = normalizeUserRole(perfil?.nome);
    if (!currentRole) return false;

    const allowedRoles = (Array.isArray(roles) ? roles : [roles]).map(normalizeUserRole);
    return (
      allowedRoles.includes(currentRole)
      || (!!user?.tambem_aluno && allowedRoles.includes('aluno'))
      // Usuário Polo que também atua como Escola (escolas extras no mesmo login).
      || (!!user?.tambem_escola && allowedRoles.includes('escola'))
    );
  },

  hasPermission: (permission) => {
    const { perfil, permissoes } = get();
    // Admin possui bypass irrestrito
    if (perfil?.nome?.toLowerCase().trim() === 'admin') return true;

    const targetKey = permission.toLowerCase().trim();
    const targetPKey = targetKey.startsWith('p_') ? targetKey : `p_${targetKey}`;

    return permissoes.some((p) => {
      const lower = p.toLowerCase().trim();
      return (
        lower === targetKey ||
        lower === targetPKey ||
        (targetKey.startsWith('p_') && lower === targetKey.replace(/^p_/, ''))
      );
    });
  },

  getDashboardPath: () => {
    return dashboardDoPerfil(get().perfil?.nome);
  },
}));
