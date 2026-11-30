import { describe, expect, it } from 'vitest';
import { matriculaContem, normalizarMatricula } from '@/lib/buscaMatricula';

const MATRICULA = 'NX-2026-0001234';

describe('busca por matrícula', () => {
  it.each(['20260001234', '0001234', '1234', '2026 0001234', '2026-0001234', 'nx20260001234', MATRICULA])(
    'encontra a matrícula digitando "%s"',
    (termo) => expect(matriculaContem(MATRICULA, termo)).toBe(true),
  );

  it.each(['20261234', '9999', '', ' - ', 'Maria'])('não encontra com "%s"', (termo) =>
    expect(matriculaContem(MATRICULA, termo)).toBe(false),
  );

  it('ignora matrícula vazia', () => expect(matriculaContem(null, '2026')).toBe(false));

  it('normaliza removendo prefixo, hífens e caixa', () =>
    expect(normalizarMatricula(MATRICULA)).toBe('nx20260001234'));
});
