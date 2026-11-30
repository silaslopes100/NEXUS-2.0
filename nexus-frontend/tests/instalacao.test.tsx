// @vitest-environment jsdom
import React from 'react';
import { cleanup, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { modulosDaRota, rotaDisponivel } from '@/lib/modulos';
import { aplicarCoresDaMarca, contraste, gerarEscala, variaveisDoTema } from '@/lib/tema';
import { CONFIG_PADRAO, ConfigInstalacao, useInstalacaoStore } from '@/stores/instalacaoStore';
import { MarcaLogo } from '@/components/brand/NexusLogo';
import { RequireModulo } from '@/components/guards/RequireModulo';
import { LoginPage } from '@/features/auth/pages/LoginPage';
import {
  marcarIndexHtml,
  marcarManifest,
  marcarOffline,
  marcarServiceWorker,
} from '../vite-plugin-marca';

vi.mock('@/features/auth/components/InstalarAppBotao', () => ({ InstalarAppBotao: () => null }));

const configEad = (extra: Partial<ConfigInstalacao> = {}): ConfigInstalacao => ({
  ...CONFIG_PADRAO,
  versao: 3,
  edicao: 'ead',
  edicao_nome: 'Só EAD',
  marca: { nome: 'Escola Aurora', nome_curto: 'Aurora', subtitulo: 'EAD de verdade', instituicao: 'Instituto Aurora', prefixo_codigos: 'AU' },
  tema: { cor_primaria: '#0F766E', cor_destaque: '#F97316', padrao: 'claro', permitir_alternar: false },
  modulos_ativos: ['ead', 'ead_vendas', 'financeiro', 'chat'],
  perfis_ativos: ['financeiro'],
  ...extra,
});

beforeEach(() => useInstalacaoStore.setState({ config: CONFIG_PADRAO, doServidor: false }));
afterEach(cleanup);

describe('rotas e módulos', () => {
  it('mapeia rotas do frontend para os módulos', () => {
    expect(modulosDaRota('/polo/alunos')).toEqual(['presencial']);
    expect(modulosDaRota('/aluno/ava/ranking')).toEqual(expect.arrayContaining(['ead', 'gamificacao']));
    expect(modulosDaRota('/admin/chat')).toEqual(['chat']);
    expect(modulosDaRota('/admin/usuarios')).toEqual([]);
    expect(modulosDaRota('/matricula-ead?turma=1')).toEqual(['ead_vendas']);
  });

  it('rota só fica disponível com todos os módulos ligados', () => {
    const ativos = new Set(['ead']);
    const ativo = (m: string) => ativos.has(m);
    expect(rotaDisponivel('/aluno/ava', ativo)).toBe(true);
    expect(rotaDisponivel('/aluno/ava/ranking', ativo)).toBe(false);
    expect(rotaDisponivel('/admin/usuarios', ativo)).toBe(true);
  });

  it('sem config do servidor tudo fica liberado (instalação original)', () => {
    const { moduloAtivo, perfilAtivo } = useInstalacaoStore.getState();
    expect(moduloAtivo('presencial')).toBe(true);
    expect(perfilAtivo('polo')).toBe(true);
  });

  it('com config do servidor respeita módulos e perfis contratados', () => {
    useInstalacaoStore.setState({ config: configEad(), doServidor: true });
    const { moduloAtivo, perfilAtivo } = useInstalacaoStore.getState();
    expect(moduloAtivo('presencial')).toBe(false);
    expect(moduloAtivo('chat')).toBe(true);
    expect(perfilAtivo('polo')).toBe(false);
    expect(perfilAtivo('financeiro')).toBe(true);
    expect(perfilAtivo('admin')).toBe(true);
  });
});

describe('cores da marca', () => {
  it('cores padrão não geram variáveis (vale o CSS original)', () => {
    expect(variaveisDoTema('#2563eb', '#FFB800', 'dark')).toEqual({});
  });

  it('cor primária nova gera a escala e espelha os tons no tema claro', () => {
    const escuro = variaveisDoTema('#0F766E', '#FFB800', 'dark');
    const claro = variaveisDoTema('#0F766E', '#FFB800', 'light');
    expect(escuro['--c-blue-600']).toBe('15 118 110');
    expect(escuro['--marca-600']).toBe('15 118 110');
    expect(claro['--c-blue-50']).toBe(escuro['--c-blue-900']);
    expect(escuro['--destaque']).toBeUndefined();
    const escala = gerarEscala('#0F766E');
    expect(escala['50'][0]).toBeGreaterThan(escala['950'][0]);
  });

  it('aplica e remove as variáveis no elemento', () => {
    const el = document.createElement('div');
    aplicarCoresDaMarca('#0F766E', '#F97316', 'dark', el);
    expect(el.style.getPropertyValue('--destaque')).toBe('249 115 22');
    aplicarCoresDaMarca('#2563EB', '#FFB800', 'dark', el);
    expect(el.style.getPropertyValue('--destaque')).toBe('');
    expect(el.style.getPropertyValue('--c-blue-600')).toBe('');
  });

  it('calcula contraste WCAG', () => {
    expect(contraste('#000000', '#FFFFFF')).toBeCloseTo(21, 0);
    expect(contraste('#FFB800', '#FFB800')).toBeCloseTo(1, 5);
  });
});

describe('marca na interface', () => {
  it('sem logo enviado e com outra marca, mostra o nome em texto (nunca o logo NEXUS)', () => {
    useInstalacaoStore.setState({ config: configEad(), doServidor: true });
    render(<MarcaLogo />);
    expect(screen.getByText('Aurora')).toBeTruthy();
    expect(screen.queryByRole('img')).toBeNull();
  });

  it('com a marca original, mostra a arte NEXUS', () => {
    render(<MarcaLogo />);
    expect(screen.getByRole('img').getAttribute('alt')).toBe('NEXUS');
  });

  it('com logo enviado pelo Console, usa o arquivo da API', () => {
    useInstalacaoStore.setState({
      config: configEad({ logos: { logo: '/instalacao/assets/logo-0123456789abcdef.png', logo_negativo: null } }),
      doServidor: true,
    });
    render(<MarcaLogo />);
    expect(screen.getByRole('img').getAttribute('src')).toContain('/instalacao/assets/logo-0123456789abcdef.png');
  });

  it('RequireModulo bloqueia área não contratada', () => {
    useInstalacaoStore.setState({ config: configEad(), doServidor: true });
    render(
      <MemoryRouter>
        <RequireModulo modulo="presencial"><p>área presencial</p></RequireModulo>
      </MemoryRouter>,
    );
    expect(screen.queryByText('área presencial')).toBeNull();
    expect(screen.getByText('Recurso não disponível')).toBeTruthy();
  });

  it('login da edição EAD usa o nome da marca e esconde o acesso por licença', () => {
    useInstalacaoStore.setState({ config: configEad(), doServidor: true });
    render(<MemoryRouter><LoginPage /></MemoryRouter>);
    expect(screen.getByText(/acessar a plataforma Escola Aurora/)).toBeTruthy();
    expect(screen.queryByText('Entrar com número da licença')).toBeNull();
    expect(screen.getByText('Quero me matricular no EAD')).toBeTruthy();
  });

  it('login da instalação original mantém o acesso por licença', () => {
    render(<MemoryRouter><LoginPage /></MemoryRouter>);
    expect(screen.getByText('Entrar com número da licença')).toBeTruthy();
  });
});

describe('arquivos estáticos do build', () => {
  const cfg = {
    versao: 7,
    marca: { nome: 'Escola <Aurora>', nome_curto: 'Aurora', subtitulo: 'EAD' },
    tema: { padrao: 'claro' as const, cor_destaque: '#F97316' },
    icones: {},
  };

  it('marca index.html, manifest, offline e service worker', () => {
    const html = marcarIndexHtml(
      '<title>NEXUS 2.0 - Plataforma</title><meta name="apple-mobile-web-app-title" content="NEXUS" />' +
        '<meta name="theme-color" content="#0B0F19" media="(prefers-color-scheme: dark)" />',
      cfg,
    );
    expect(html).toContain('<title>Escola &lt;Aurora&gt; - EAD</title>');
    expect(html).toContain('content="Aurora"');
    expect(html).toContain('content="#F3EFE6" media="(prefers-color-scheme: dark)"');

    expect(marcarManifest({ name: 'NEXUS', icons: [] }, cfg)).toMatchObject({ name: 'Escola <Aurora> - EAD', short_name: 'Aurora', icons: [] });
    expect(marcarOffline('<title>Sem conexão · NEXUS</title><img alt="NEXUS" />background: #FFB800;', cfg))
      .toBe('<title>Sem conexão · Aurora</title><img alt="Aurora" />background: #F97316;');
    expect(marcarServiceWorker("const VERSAO = 'nexus-v2';", cfg)).toBe("const VERSAO = 'nexus-v2-m7';");
  });
});
