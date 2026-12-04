/**
 * Endereços das abas de um cliente. Sempre absolutos: no react-router 7, links relativos dentro de
 * "/clientes/:clienteId/*" são resolvidos a partir do endereço inteiro (ex.: estando em .../auditoria,
 * "versoes" viraria .../auditoria/versoes).
 */
export type AbaCliente = 'carga' | 'provisionamento' | 'instalacao' | 'configuracao' | 'versoes' | 'licenca' | 'auditoria';

export const rotaCliente = (clienteId: string, aba?: AbaCliente) =>
  aba ? `/clientes/${clienteId}/${aba}` : `/clientes/${clienteId}`;
