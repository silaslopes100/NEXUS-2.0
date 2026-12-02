// @vitest-environment jsdom
import React from 'react';
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { authApi } from '@/features/auth/api';
import { AvatarRanking } from '@/features/ava/components/gamificacao/Gamificacao';
import type { RankingItem } from '@/features/ava/alunoApi';

vi.mock('@/features/auth/api', () => ({ authApi: { getUsuarioFoto: vi.fn() } }));

const item = (extra: Partial<RankingItem>): RankingItem => ({
  posicao: 1, usuario_id: 'u-1', nome: 'Maria Souza', xp: 120, nivel: 2, eu: false, ...extra,
});

describe('avatar do ranking EAD', () => {
  beforeEach(() => {
    vi.mocked(authApi.getUsuarioFoto).mockReset();
    URL.createObjectURL = vi.fn(() => 'blob:foto-maria');
  });
  afterEach(cleanup);

  it('busca a foto pela API autenticada e mostra a imagem', async () => {
    vi.mocked(authApi.getUsuarioFoto).mockResolvedValue(new Blob(['x'], { type: 'image/jpeg' }));
    render(<AvatarRanking item={item({ foto_url: `${'a'.repeat(32)}.jpg` })} />);

    const img = await screen.findByRole('img', { name: 'Maria Souza' });
    expect(img.getAttribute('src')).toBe('blob:foto-maria');
    // A versão (nome do arquivo) vai na URL para o navegador não reaproveitar a foto antiga.
    expect(authApi.getUsuarioFoto).toHaveBeenCalledWith('u-1', `${'a'.repeat(32)}.jpg`);
  });

  it('sem foto mostra a inicial e não faz requisição', async () => {
    render(<AvatarRanking item={item({ usuario_id: 'u-2', foto_url: null })} />);

    expect(screen.getByText('M')).toBeTruthy();
    await waitFor(() => expect(authApi.getUsuarioFoto).not.toHaveBeenCalled());
  });
});
