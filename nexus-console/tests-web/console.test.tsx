// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { Catalogo, Cliente } from '@/lib/api';
import { desligarModulo, errosSelecao, ligarModulo, perfisValidos } from '@/lib/catalogo';
import { avisosDeContraste } from '@/lib/contraste';
import { gerarSlug } from '@/paginas/NovoClientePagina';
import { ConfiguracaoAba } from '@/paginas/cliente/ConfiguracaoAba';
import catalogoJson from './catalogo.json';

const catalogo = catalogoJson as Catalogo;

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe('regras de módulos', () => {
  it('ligar um módulo liga o que ele exige', () => {
    expect(ligarModulo(catalogo, [], 'ead_vendas')).toEqual(['ead', 'ead_vendas', 'financeiro']);
  });

  it('desligar um módulo desliga o que depende dele', () => {
    const ativos = ['ead', 'ead_vendas', 'financeiro', 'cupons', 'logistica', 'chat'];
    expect(desligarModulo(catalogo, ativos, 'financeiro')).toEqual(['chat', 'ead']);
  });

  it('perfis sem o módulo ou fora da edição saem', () => {
    expect(perfisValidos(catalogo, 'ead', ['ead', 'financeiro'], ['polo', 'financeiro', 'logistica'])).toEqual(['financeiro']);
  });

  it('acusa combinações inválidas como o backend', () => {
    expect(errosSelecao(catalogo, 'ead', ['ead', 'presencial'], ['polo'])).toEqual([
      'Módulos não disponíveis na edição Só EAD: presencial',
      'Perfil não disponível na edição Só EAD: polo',
    ]);
    expect(errosSelecao(catalogo, 'completo', catalogo.edicoes[0].modulos_padrao, catalogo.edicoes[0].perfis_padrao)).toEqual([]);
  });
});

describe('contraste e identificador', () => {
  it('cores originais do NEXUS não têm aviso bloqueante', () => {
    expect(avisosDeContraste('#2563EB', '#FFB800').filter((a) => a.nivel === 'erro')).toEqual([]);
  });

  it('destaque escuro com texto escuro nos botões é bloqueado', () => {
    expect(avisosDeContraste('#2563EB', '#1E293B').some((a) => a.nivel === 'erro')).toBe(true);
  });

  it('gera o identificador a partir do nome', () => {
    expect(gerarSlug('Instituto Aurora de Educação!')).toBe('instituto-aurora-de-educacao');
  });
});

describe('editor de configuração', () => {
  const cliente = {
    id: 'c1', nome: 'Instituto Aurora', slug: 'instituto-aurora', status: 'ativo', api_url: 'https://api.aurora.dev',
  } as Cliente;

  it('edição Só EAD bloqueia o presencial e o perfil Polo, e salva a versão', async () => {
    const chamadas: { url: string; init?: RequestInit }[] = [];
    vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
      chamadas.push({ url, init });
      const corpo = url.endsWith('/catalogo') ? catalogo : url.endsWith('/configuracoes') && init?.method === 'GET' ? [] : { versao: 1 };
      return new Response(JSON.stringify(corpo), { status: 200, headers: { 'Content-Type': 'application/json' } });
    }));

    render(<MemoryRouter><ConfiguracaoAba cliente={cliente} aoSalvar={() => undefined} /></MemoryRouter>);
    fireEvent.click(await screen.findByRole('button', { name: /Só EAD/ }));

    const presencial = screen.getByRole('checkbox', { name: /^Ensino presencial/ }) as HTMLInputElement;
    expect(presencial.disabled).toBe(true);
    expect(presencial.checked).toBe(false);
    expect((screen.getByRole('checkbox', { name: 'Polo' }) as HTMLInputElement).disabled).toBe(true);
    expect((screen.getByLabelText('Nome da plataforma') as HTMLInputElement).value).toBe('Instituto Aurora');

    fireEvent.click(screen.getByRole('button', { name: /Salvar nova versão/ }));
    await waitFor(() => expect(screen.getByText(/Versão 1 salva/)).toBeTruthy());
    const envio = chamadas.find((c) => c.init?.method === 'POST')!;
    expect(envio.url).toBe('/api/clientes/c1/configuracoes');
    expect((envio.init!.headers as Record<string, string>)['X-Console-Requisicao']).toBe('1');
    const corpo = JSON.parse(envio.init!.body as string);
    expect(corpo.edicao).toBe('ead');
    expect(corpo.modulos_ativos).not.toContain('presencial');
    expect(corpo.perfis_ativos).toEqual(['financeiro']);
  });
});
