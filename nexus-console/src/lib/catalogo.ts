/**
 * Seleção de módulos e perfis a partir do catálogo da instalação (mesmas regras de
 * nexus-backend/app/core/modulos.py; a API do Console e a instalação validam de novo).
 */
import type { Catalogo } from './api';

export type Edicao = Catalogo['edicoes'][number];

export const edicaoDe = (cat: Catalogo, chave: string): Edicao | undefined => cat.edicoes.find((e) => e.chave === chave);

/** Ligar um módulo liga também o que ele exige (em cascata). */
export function ligarModulo(cat: Catalogo, ativos: string[], chave: string): string[] {
  const porChave = new Map(cat.modulos.map((m) => [m.chave, m]));
  const resultado = new Set(ativos);
  const pilha = [chave];
  while (pilha.length) {
    const atual = pilha.pop()!;
    if (resultado.has(atual) && atual !== chave) continue;
    resultado.add(atual);
    for (const dep of porChave.get(atual)?.depende_de ?? []) if (!resultado.has(dep)) pilha.push(dep);
  }
  return [...resultado].sort();
}

/** Desligar um módulo desliga também o que depende dele (em cascata). */
export function desligarModulo(cat: Catalogo, ativos: string[], chave: string): string[] {
  const resultado = new Set(ativos);
  const pilha = [chave];
  while (pilha.length) {
    const atual = pilha.pop()!;
    if (!resultado.delete(atual)) continue;
    for (const m of cat.modulos) if (m.depende_de.includes(atual) && resultado.has(m.chave)) pilha.push(m.chave);
  }
  return [...resultado].sort();
}

/** Perfis que ainda fazem sentido com os módulos ativos e a edição. */
export function perfisValidos(cat: Catalogo, edicao: string, modulos: string[], perfis: string[]): string[] {
  const e = edicaoDe(cat, edicao);
  const exige = new Map(cat.perfis_opcionais.map((p) => [p.chave, p.modulo]));
  return perfis
    .filter((p) => e?.perfis_permitidos.includes(p))
    .filter((p) => {
      const modulo = exige.get(p);
      return !modulo || modulos.includes(modulo);
    })
    .sort();
}

/** Erros da seleção (vazio = válida). Espelha validar_selecao do backend. */
export function errosSelecao(cat: Catalogo, edicao: string, modulos: string[], perfis: string[]): string[] {
  const e = edicaoDe(cat, edicao);
  if (!e) return [`Edição desconhecida: ${edicao}`];
  const erros: string[] = [];
  const porChave = new Map(cat.modulos.map((m) => [m.chave, m]));
  const proibidos = modulos.filter((m) => !e.modulos_permitidos.includes(m));
  if (proibidos.length) erros.push(`Módulos não disponíveis na edição ${e.nome}: ${proibidos.join(', ')}`);
  const faltando = e.modulos_obrigatorios.filter((m) => !modulos.includes(m));
  if (faltando.length) erros.push(`Módulos obrigatórios na edição ${e.nome}: ${faltando.join(', ')}`);
  for (const m of modulos) {
    const semDep = (porChave.get(m)?.depende_de ?? []).filter((d) => !modulos.includes(d));
    if (semDep.length) erros.push(`O módulo ${m} depende de: ${semDep.join(', ')}`);
  }
  const exige = new Map(cat.perfis_opcionais.map((p) => [p.chave, p.modulo]));
  for (const p of perfis) {
    if (!e.perfis_permitidos.includes(p)) erros.push(`Perfil não disponível na edição ${e.nome}: ${p}`);
    const modulo = exige.get(p);
    if (modulo && !modulos.includes(modulo)) erros.push(`O perfil ${p} exige o módulo ${modulo}`);
  }
  return erros;
}

export const NOMES_PERFIS: Record<string, string> = {
  polo: 'Polo',
  escola: 'Escola',
  professor: 'Professor',
  financeiro: 'Financeiro',
  logistica: 'Logística',
};
