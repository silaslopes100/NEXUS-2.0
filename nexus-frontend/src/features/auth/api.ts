import { apiClient } from '@/api/client';
import {
  LoginResponse,
  RefreshTokenResponse,
  MessageResponse,
  User,
} from '@/types/auth';

export interface LoginPayload {
  email: string;
  senha: string;
}

export interface ForgotPasswordPayload {
  email: string;
}

export interface ResetPasswordPayload {
  token: string;
  nova_senha: string;
}

export const authApi = {
  async login(payload: LoginPayload): Promise<LoginResponse> {
    const response = await apiClient.post<LoginResponse>('/auth/login', payload);
    return response.data;
  },

  /** Aluno entra só com o número da licença (cartão de acesso). Sessão curta, sem refresh. */
  async loginLicenca(numero: string): Promise<LoginResponse> {
    const response = await apiClient.post<LoginResponse>('/auth/login-licenca', { numero });
    return response.data;
  },

  async refresh(refreshToken: string): Promise<RefreshTokenResponse> {
    const response = await apiClient.post<RefreshTokenResponse>('/auth/refresh', {
      refresh_token: refreshToken,
    });
    return response.data;
  },

  async logout(refreshToken?: string | null): Promise<MessageResponse> {
    const response = await apiClient.post<MessageResponse>('/auth/logout', {
      refresh_token: refreshToken || undefined,
    });
    return response.data;
  },

  async esqueciSenha(payload: ForgotPasswordPayload): Promise<MessageResponse> {
    const response = await apiClient.post<MessageResponse>('/auth/esqueci-senha', payload);
    return response.data;
  },

  async redefinirSenha(payload: ResetPasswordPayload): Promise<MessageResponse> {
    const response = await apiClient.post<MessageResponse>('/auth/redefinir-senha', payload);
    return response.data;
  },

  async getMe(): Promise<User> {
    const response = await apiClient.get<User>('/auth/me');
    return response.data;
  },

  async getMyPhoto(): Promise<Blob> {
    const response = await apiClient.get<Blob>('/auth/me/foto', {
      responseType: 'blob',
    });
    return response.data;
  },

  /**
   * Foto de perfil de qualquer usuário (avatar no Chat, listas etc.). 404 quando não há foto.
   * `versao` (nome do arquivo da foto) muda a URL a cada troca de foto, para o navegador não reaproveitar a antiga.
   */
  async getUsuarioFoto(usuarioId: string, versao?: string): Promise<Blob> {
    const response = await apiClient.get<Blob>(`/auth/usuarios/${usuarioId}/foto`, {
      responseType: 'blob',
      params: versao ? { v: versao } : undefined,
    });
    return response.data;
  },
};
