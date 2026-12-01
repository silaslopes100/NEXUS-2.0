// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { Catalogo, Cliente } from '@/lib/api';
import { desligarModulo, errosSelecao, ligarModulo, perfisValidos } from '@/lib/catalogo';
import { avisosDeContraste } from '@/lib/contraste';
import { gerarSlug } from '@/paginas/NovoClientePagina';
import { ConfiguracaoAba } from '@/paginas/cliente/ConfiguracaoAba';
import { ClientePagina } from '@/paginas/ClientePagina';
import { LicencaAba } from '@/paginas/cliente/LicencaAba';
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

describe('excluir cliente', () => {
  it('só exclui depois de digitar o identificador e mostra o que ficou nos provedores', async () => {
    const cliente = {
      id: 'c1', nome: 'Instituto Aurora', slug: 'instituto-aurora', status: 'ativo', api_url: 'https://api.aurora.dev',
      front_url: null, ultimo_status: null, ultima_versao: 1, versao_publicada: 1, edicao: 'ead',
    } as unknown as Cliente;
    const chamadas: { url: string; init?: RequestInit }[] = [];
    vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
      chamadas.push({ url, init });
      const corpo = url.endsWith('/excluir')
        ? { excluido: true, recursos_mantidos: ['API https://api.aurora.dev', 'Projeto Neon proj-1'] }
        : cliente;
      return new Response(JSON.stringify(corpo), { status: 200, headers: { 'Content-Type': 'application/json' } });
    }));

    render(
      <MemoryRouter initialEntries={['/clientes/c1']}>
        <Routes><Route path="/clientes/:clienteId/*" element={<ClientePagina />} /></Routes>
      </MemoryRouter>,
    );
    fireEvent.click(await screen.findByText('Excluir cliente'));
    expect(screen.getByText(/continua funcionando/)).toBeTruthy();

    const botao = screen.getByRole('button', { name: /Excluir definitivamente/ }) as HTMLButtonElement;
    const campo = screen.getByLabelText(/para confirmar/);
    fireEvent.change(campo, { target: { value: 'instituto' } });
    expect(botao.disabled).toBe(true);
    fireEvent.change(campo, { target: { value: 'instituto-aurora' } });
    expect(botao.disabled).toBe(false);
    fireEvent.click(botao);

    await waitFor(() => expect(screen.getByText(/excluído do Console/)).toBeTruthy());
    expect(screen.getByText('Projeto Neon proj-1')).toBeTruthy();
    const envio = chamadas.find((c) => c.url.endsWith('/excluir'))!;
    expect(envio.init?.method).toBe('POST');
    expect(JSON.parse(envio.init!.body as string)).toEqual({ confirmacao: 'instituto-aurora' });
  });
});

describe('aba Licença', () => {
  it('mostra a situação, as cobranças e só ajusta com o identificador', async () => {
    const cliente = { id: 'c1', nome: 'Instituto Aurora', slug: 'instituto-aurora', api_url: 'https://api.aurora.dev' } as Cliente;
    const painel = {
      situacao: 'carencia', valida_ate: '2026-11-28', suspensao_em: '2026-12-06', numero: 3, envio_pendente: false, erro_envio: null,
      asaas_configurado: true,
      contrato: { plano: 'mensal', valor: '199.90', meio: 'PIX', carencia_dias: 7, aviso_dias: 15, antecedencia_cobranca_dias: 10,
        pagador_nome: 'Instituto Aurora LTDA', pagador_documento: '12345678000195', pagador_email: 'fin@aurora.dev', pagador_telefone: null, ativo: true },
      cobrancas: [{ id: 'cb1', asaas_id: 'pay_1', status: 'pendente', valor: '199.90', vencimento: '2026-12-02', periodo_inicio: '2026-11-29',
        periodo_fim: '2026-12-28', invoice_url: 'https://asaas/i/pay_1', boleto_url: null, pix_copia_cola: '000201', pago_em: null,
        forma_pagamento: null, alerta: null }],
      licencas: [{ id: 'l3', numero: 3, valida_ate: '2026-11-28', motivo: 'pagamento', observacao: null, emitida_em: '2026-10-28T12:00:00Z',
        enviada_em: '2026-10-28T12:00:01Z', erro_envio: null, emitida_por_nome: null }],
    };
    const chamadas: { url: string; init?: RequestInit }[] = [];
    vi.stubGlobal('fetch', vi.fn(async (url: string, init?: RequestInit) => {
      chamadas.push({ url, init });
      const corpo = url.endsWith('/licenca/ajustar') ? { numero: 4, valida_ate: '2027-01-31', erro_envio: null } : painel;
      return new Response(JSON.stringify(corpo), { status: 200, headers: { 'Content-Type': 'application/json' } });
    }));

    render(<MemoryRouter><LicencaAba cliente={cliente} aoMudar={() => undefined} /></MemoryRouter>);
    expect(await screen.findByText('Vencida (carência)')).toBeTruthy();
    expect(screen.getByText('06/12/2026')).toBeTruthy();
    expect(screen.getByText('29/11/2026 a 28/12/2026')).toBeTruthy();
    expect((screen.getByRole('button', { name: /Gerar cobrança agora/ }) as HTMLButtonElement).disabled).toBe(true);

    fireEvent.change(screen.getByLabelText('Válida até'), { target: { value: '2027-01-31' } });
    fireEvent.change(screen.getByLabelText('Justificativa'), { target: { value: 'Negociação com a diretoria' } });
    const emitir = screen.getByRole('button', { name: /Emitir licença/ }) as HTMLButtonElement;
    expect(emitir.disabled).toBe(true);
    fireEvent.change(screen.getByLabelText(/para confirmar/), { target: { value: 'instituto-aurora' } });
    expect(emitir.disabled).toBe(false);
    fireEvent.click(emitir);
    await waitFor(() => expect(screen.getByText(/Licença 4 válida até 31\/01\/2027 enviada/)).toBeTruthy());
    const envio = chamadas.find((c) => c.url.endsWith('/licenca/ajustar'))!;
    expect(JSON.parse(envio.init!.body as string)).toMatchObject({ valida_ate: '2027-01-31', motivo: 'manual', confirmacao: 'instituto-aurora' });
  });
});

describe('navegação nas abas do cliente', () => {
  const Endereco = () => <span data-testid="endereco">{useLocation().pathname}</span>;

  it('cada aba e cada atalho levam ao endereço certo, de qualquer aba', async () => {
    const cliente = {
      id: 'c1', nome: 'Instituto Aurora', slug: 'instituto-aurora', status: 'ativo', api_url: null, front_url: null,
      ultimo_status: null, ultima_versao: null, versao_publicada: null, edicao: null, licenca_situacao: 'sem_licenca',
    } as unknown as Cliente;
    vi.stubGlobal('fetch', vi.fn(async (url: string) => {
      const corpo = url.endsWith('/clientes/c1') ? cliente : url.endsWith('/provedores') ? { pendencias: [] } : [];
      return new Response(JSON.stringify(corpo), { status: 200, headers: { 'Content-Type': 'application/json' } });
    }));

    render(
      <MemoryRouter initialEntries={['/clientes/c1/auditoria']}>
        <Routes><Route path="/clientes/:clienteId/*" element={<><ClientePagina /><Endereco /></>} /></Routes>
      </MemoryRouter>,
    );
    const endereco = () => screen.getByTestId('endereco').textContent;
    const nav = await screen.findByRole('navigation');
    const aba = (nome: string) => Array.from(nav.querySelectorAll('a')).find((a) => a.textContent === nome)!;

    for (const [nome, caminho] of [['Versões', '/clientes/c1/versoes'], ['Instalação', '/clientes/c1/instalacao'],
      ['Auditoria', '/clientes/c1/auditoria'], ['Resumo', '/clientes/c1']] as const) {
      fireEvent.click(aba(nome));
      await waitFor(() => expect(endereco()).toBe(caminho));
      expect(aba(nome).getAttribute('aria-current')).toBe('page');
    }
    // Atalho do Resumo, depois atalho de dentro de uma aba ("Versões" → "configuração").
    fireEvent.click(await screen.findByText('Marca, tema e módulos definidos'));
    await waitFor(() => expect(endereco()).toBe('/clientes/c1/configuracao'));
    fireEvent.click(aba('Versões'));
    fireEvent.click(await screen.findByRole('link', { name: 'configuração' }));
    await waitFor(() => expect(endereco()).toBe('/clientes/c1/configuracao'));
  });
});
