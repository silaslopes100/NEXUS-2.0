// @vitest-environment jsdom
import React from 'react';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { aulasApi } from '@/features/aulas/api';
import { avaliacoesApi } from '@/features/avaliacoes/api';
import { cursosApi } from '@/features/cursos/api';
import { DisciplinaDetalhePage } from '@/features/cursos/pages/DisciplinaDetalhePage';
import { DisciplinasPage } from '@/features/cursos/pages/DisciplinasPage';
import { notasHistoricoApi } from '@/features/notas_historico/api';

const renderizar = (url: string) =>
  render(
    <MemoryRouter initialEntries={[url]}>
      <Routes>
        <Route path="/admin/disciplinas" element={<DisciplinasPage />} />
        <Route path="/admin/disciplinas/:disciplinaId" element={<DisciplinaDetalhePage />} />
      </Routes>
    </MemoryRouter>,
  );

beforeEach(() => {
  vi.spyOn(cursosApi, 'listarDisciplinas').mockResolvedValue([
    { id: 'd1', curso_id: 'c1', nome: 'PENTATEUCO', semestre: 1, ordem: 0, carga_horaria: 40, ativo: true },
  ]);
  vi.spyOn(cursosApi, 'listar').mockResolvedValue([{ id: 'c1', nome: 'Formação Teológica' }]);
  vi.spyOn(cursosApi, 'listarProfessoresDisciplina').mockResolvedValue([
    { professor_id: 'p1', nome: 'Ana Souza', quantidade_aulas: 3 },
  ]);
  vi.spyOn(avaliacoesApi, 'listar').mockResolvedValue([]);
  vi.spyOn(aulasApi, 'resumoDisciplinas').mockRejectedValue(new Error('fora do ar'));
  vi.spyOn(notasHistoricoApi, 'listarNotasAdmin').mockResolvedValue({
    items: [{ id: 'n1', aluno_id: 'a1', aluno_nome: 'Bruna Lima', origem: 'ava', valor: 9.5 }],
    total: 45, limit: 30, offset: 0,
  });
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

it('mostra dados e professores, mesmo com o resumo de aulas fora do ar', async () => {
  renderizar('/admin/disciplinas/d1');
  expect(await screen.findByRole('heading', { name: 'PENTATEUCO' })).toBeTruthy();
  expect(screen.getByText('Formação Teológica')).toBeTruthy();
  expect(await screen.findByText('Não cadastrada')).toBeTruthy();
  fireEvent.click(await screen.findByRole('tab', { name: 'Professores (1)' }));
  expect(screen.getByText('Ana Souza')).toBeTruthy();
});

it('lista as notas só da disciplina, com busca e paginação', async () => {
  renderizar('/admin/disciplinas/d1?aba=notas');
  expect(await screen.findByText('9,5')).toBeTruthy();
  expect(screen.getByText('1–30 de 45 nota(s)')).toBeTruthy();
  fireEvent.click(screen.getByRole('button', { name: 'Próxima' }));
  await waitFor(() => expect(notasHistoricoApi.listarNotasAdmin)
    .toHaveBeenLastCalledWith({ disciplina_id: 'd1', q: undefined, offset: 30 }));
  fireEvent.change(screen.getByLabelText('Buscar aluno'), { target: { value: ' bruna ' } });
  fireEvent.click(screen.getByRole('button', { name: 'Buscar' }));
  await waitFor(() => expect(notasHistoricoApi.listarNotasAdmin)
    .toHaveBeenLastCalledWith({ disciplina_id: 'd1', q: 'bruna', offset: 0 }));
});

it('avisa quando a disciplina não existe', async () => {
  renderizar('/admin/disciplinas/outra');
  expect(await screen.findByText('Disciplina não encontrada.')).toBeTruthy();
});

it('Editar abre o formulário da disciplina na lista', async () => {
  renderizar('/admin/disciplinas/d1');
  fireEvent.click(await screen.findByRole('link', { name: 'Editar disciplina' }));
  expect(await screen.findByRole('dialog', { name: 'Editar disciplina' })).toBeTruthy();
  expect(screen.getByDisplayValue('PENTATEUCO')).toBeTruthy();
});
