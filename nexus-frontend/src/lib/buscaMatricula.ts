/**
 * Busca por matrícula tolerante a formato (espelha app/core/busca.py do backend).
 * "20260001234", "2026 0001234" e "nx-2026-0001234" encontram "NX-2026-0001234".
 */
export const normalizarMatricula = (texto?: string | null): string =>
  (texto ?? '').toLowerCase().replace(/[^0-9a-z]/g, '');

export const matriculaContem = (numero: string | null | undefined, termo: string): boolean => {
  const normalizado = normalizarMatricula(termo);
  return normalizado !== '' && normalizarMatricula(numero).includes(normalizado);
};
