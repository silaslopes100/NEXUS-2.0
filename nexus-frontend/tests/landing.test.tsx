// @vitest-environment jsdom
import React from 'react';
import { MemoryRouter } from 'react-router-dom';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { LandingConteudo } from '@/features/landing/api';

const conteudo: LandingConteudo = {
  destaque: { selo: 'Matrículas 2027', titulo: 'Aprenda', titulo_destaque: 'com a gente.', subtitulo: 'Disciplinas a partir de {preco}.', botao: 'Quero estudar',
    imagens: ['fundo.jpg', 'turma.jpg'].map((nome) => ({ url: `https://loja.public.blob.vercel-storage.com/landing/${nome}`, pathname: `landing/${nome}`, nome, mime: 'image/jpeg', tamanho: 10 })) },
  mostrar_passos: false,
  passos: [{ icone: 'livro', titulo: 'Passo escondido', texto: 'x' }],
  turmas: { mostrar: true, titulo: 'Nossas turmas', subtitulo: '' },
  novidades: { mostrar: true, titulo: 'Acontece por aqui', subtitulo: '' },
  sobre: { mostrar: true, titulo: 'Quem somos', texto: 'Escola desde 1990.' },
  contato: { email: '', telefone: '', whatsapp: '(11) 98888-7777', endereco: '' },
};

const obter = vi.fn(async (): Promise<LandingConteudo> => conteudo);
vi.mock('@/features/landing/api', () => ({ landingApi: { obter: () => obter() } }));
vi.mock('@/features/ead_vendas/api', async (original) => ({
  ...(await original<typeof import('@/features/ead_vendas/api')>()),
  vitrineApi: {
    turmas: vi.fn(async () => []),
    cursos: vi.fn(async () => [{ id: 'c1', nome: 'Libras básico', descricao: null, carga_horaria_total: 40, total_disciplinas: 3,
      modo_venda: 'disciplina', valor_ead: null, valor_minimo: 39.9 }]),
  },
}));

vi.mock('@/features/comunicacao/api', async (original) => ({
  ...(await original<typeof import('@/features/comunicacao/api')>()),
  feedApi: { publico: vi.fn(async () => ({
    itens: [{ id: 'p1', autor_nome: 'Secretaria', conteudo_html: '<p>Formatura 2026!</p>', midias: [], links: [],
      fixado: true, criado_em: '2026-12-01T12:00:00Z' }],
    proximo_cursor: null,
  })) },
}));

const { LandingPage } = await import('@/features/landing/LandingPage');

afterEach(cleanup);

describe('página inicial', () => {
  it('mostra o conteúdo do Admin, o login no topo e esconde as seções desligadas', async () => {
    render(<MemoryRouter initialEntries={['/#entrar']}><LandingPage /></MemoryRouter>);
    expect(await screen.findByText('com a gente.')).toBeTruthy();
    expect(screen.queryByText('Matrículas 2027')).toBeNull(); // o selo não aparece mais na página
    expect(document.querySelector('[style*="landing/fundo.jpg"]')?.className).toContain('opacity-100');
    expect(document.querySelector('[style*="landing/turma.jpg"]')?.className).toContain('opacity-0');
    fireEvent.click(screen.getByRole('button', { name: 'Foto 2 de 2' }));
    expect(document.querySelector('[style*="landing/turma.jpg"]')?.className).toContain('opacity-100');
    expect(screen.getByText('Disciplinas a partir de R$ 45,00.')).toBeTruthy();
    expect(screen.getByRole('button', { name: /Entrar na Plataforma/ })).toBeTruthy();
    expect(screen.getByText('Escola desde 1990.')).toBeTruthy();
    expect(await screen.findByText('Formatura 2026!')).toBeTruthy();
    expect(screen.getByRole('heading', { name: 'Acontece por aqui' })).toBeTruthy();
    expect(screen.queryByText('Passo escondido')).toBeNull();
    expect(screen.getByRole('link', { name: /98888-7777/ }).getAttribute('href')).toBe('https://wa.me/5511988887777');
  });

  it('lista os cursos livres à venda, sem turma, com link para a página do curso', async () => {
    render(<MemoryRouter><LandingPage /></MemoryRouter>);
    expect(await screen.findByRole('heading', { name: 'Cursos livres' })).toBeTruthy();
    expect(screen.getByText('Libras básico')).toBeTruthy();
    expect(screen.getByText('R$ 39,90')).toBeTruthy();
    expect(screen.getByRole('link', { name: /Conheça o curso/ }).getAttribute('href')).toBe('/curso-livre/c1');
  });

  it('sem o conteúdo (API fora do ar ou resposta inválida) a página não quebra e o login continua', async () => {
    obter.mockRejectedValueOnce(new Error('Resposta inválida de /landing'));
    render(<MemoryRouter initialEntries={['/#entrar']}><LandingPage /></MemoryRouter>);
    expect(await screen.findByRole('button', { name: /Entrar na Plataforma/ })).toBeTruthy();
    expect(screen.queryByText('com a gente.')).toBeNull();
  });

  it('sem #entrar o cartão de login fica escondido; com ele aparece e fecha no X', async () => {
    render(<MemoryRouter><LandingPage /></MemoryRouter>);
    await screen.findByText('com a gente.');
    expect(screen.queryByRole('button', { name: /Entrar na Plataforma/ })).toBeNull();
    cleanup();
    render(<MemoryRouter initialEntries={['/#entrar']}><LandingPage /></MemoryRouter>);
    expect(await screen.findByRole('button', { name: /Entrar na Plataforma/ })).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Fechar' }));
    expect(screen.queryByRole('button', { name: /Entrar na Plataforma/ })).toBeNull();
  });
});
