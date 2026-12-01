// @vitest-environment jsdom
import React from 'react';
import { act, cleanup, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { App } from '@/App';
import { AvisoLicenca, dataBr } from '@/components/licenca/Licenca';
import { useAuthStore } from '@/stores/authStore';
import { CONFIG_PADRAO, EVENTO_LICENCA_SUSPENSA, LicencaPublica, useInstalacaoStore } from '@/stores/instalacaoStore';

const carregar = vi.fn(async () => undefined);

const comLicenca = (licenca: LicencaPublica | null) =>
  useInstalacaoStore.setState({
    config: { ...CONFIG_PADRAO, versao: 2, marca: { ...CONFIG_PADRAO.marca, nome: 'Escola Aurora', instituicao: 'Instituto Aurora' }, licenca },
    doServidor: true,
    carregar,
  });

const comPerfil = (nome: string) => useAuthStore.setState({ perfil: { nome } as never, user: null });

const isoDaqui = (dias: number) => {
  const d = new Date();
  d.setDate(d.getDate() + dias);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
};

beforeEach(() => carregar.mockClear());
afterEach(() => {
  cleanup();
  useInstalacaoStore.setState({ config: CONFIG_PADRAO, doServidor: false });
  useAuthStore.setState({ perfil: null, user: null });
});

describe('licença de uso', () => {
  it('suspensa: a plataforma inteira dá lugar à tela de suspensão', () => {
    comLicenca({ situacao: 'suspensa', valida_ate: '2026-11-01', dias_restantes: -30, suspensao_em: '2026-11-09' });
    render(<App />);
    expect(screen.getByRole('heading', { name: /Acesso temporariamente suspenso/ })).toBeTruthy();
    expect(screen.getByText(/vencida em 01\/11\/2026/)).toBeTruthy();
    expect(screen.getByText(/da Instituto Aurora/)).toBeTruthy();
  });

  it('perto do vencimento avisa só os administradores', () => {
    comLicenca({ situacao: 'aviso', valida_ate: isoDaqui(5), dias_restantes: 5, suspensao_em: isoDaqui(13) });
    comPerfil('aluno');
    const { rerender } = render(<AvisoLicenca />);
    expect(screen.queryByRole('status')).toBeNull();

    comPerfil('admin');
    rerender(<AvisoLicenca />);
    expect(screen.getByRole('status').textContent).toContain('vence em 5 dias');
  });

  it('na carência avisa todo mundo quando o acesso será suspenso', () => {
    comLicenca({ situacao: 'carencia', valida_ate: isoDaqui(-2), dias_restantes: -2, suspensao_em: isoDaqui(6) });
    comPerfil('aluno');
    render(<AvisoLicenca />);
    const aviso = screen.getByRole('alert').textContent ?? '';
    expect(aviso).toContain(`venceu em ${dataBr(isoDaqui(-2))}`);
    expect(aviso).toContain('suspenso em 6 dias');
    expect(aviso).toContain('Procure a administração');
  });

  it('sem licença obrigatória nada aparece', () => {
    comLicenca(null);
    comPerfil('admin');
    const { container } = render(<AvisoLicenca />);
    expect(container.innerHTML).toBe('');
  });

  it('resposta 402 da API (evento) mostra a suspensão e confere de novo', () => {
    comLicenca({ situacao: 'ativa', valida_ate: isoDaqui(30), dias_restantes: 30, suspensao_em: isoDaqui(38) });
    act(() => {
      window.dispatchEvent(new Event(EVENTO_LICENCA_SUSPENSA));
    });
    expect(useInstalacaoStore.getState().config.licenca?.situacao).toBe('suspensa');
    expect(carregar).toHaveBeenCalledTimes(1);
  });
});
