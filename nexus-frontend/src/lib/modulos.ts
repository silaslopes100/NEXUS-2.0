/**
 * Rotas do frontend -> módulos da instalação (espelha app/core/modulos.py do backend).
 * Uma rota fica disponível só se TODOS os módulos a que pertence estiverem ligados.
 * Rotas fora desta lista são o núcleo (login, usuários, cursos, turmas, notas...).
 */
export type Modulo =
  | 'presencial'
  | 'transferencias'
  | 'professores'
  | 'ead'
  | 'ead_vendas'
  | 'gamificacao'
  | 'treinamentos'
  | 'financeiro'
  | 'cupons'
  | 'logistica'
  | 'estagios'
  | 'chat'
  | 'comunicacao'
  | 'avaliacoes'
  | 'ao_vivo';

export type PerfilOpcional = 'polo' | 'escola' | 'professor' | 'financeiro' | 'logistica';

const ROTAS: Array<[RegExp, Modulo]> = [
  [/^\/(polo|escola)(\/|$)/, 'presencial'],
  [/^\/admin\/(polos-escolas|escolas|licencas|presencas|aulas)(\/|$)/, 'presencial'],
  [/^\/aluno\/presenca(\/|$)/, 'presencial'],
  [/^\/professor\/(aulas|presencas|atas|calendario)(\/|$)/, 'presencial'],
  [/^\/(admin|aluno|polo|escola)\/transferencias(\/|$)/, 'transferencias'],
  [/^\/admin\/professores(\/|$)/, 'professores'],
  [/^\/professor(\/|$)/, 'professores'],
  [/^\/admin\/(ava|ead)(\/|$)/, 'ead'],
  [/^\/aluno\/ava(\/|$)/, 'ead'],
  [/^\/professor\/conteudos(\/|$)/, 'ead'],
  [/^\/aluno\/compras(\/|$)/, 'ead_vendas'],
  [/^\/matricula-ead(\/|$)/, 'ead_vendas'],
  [/^\/aluno\/ava\/(conquistas|ranking)(\/|$)/, 'gamificacao'],
  [/^\/(admin\/)?treinamentos(\/|$)/, 'treinamentos'],
  [/^\/admin\/(financeiro|gateways|regras-pagamento|vendas|pedidos)(\/|$)/, 'financeiro'],
  [/^\/financeiro(\/|$)/, 'financeiro'],
  [/^\/admin\/cupons(\/|$)/, 'cupons'],
  [/^\/admin\/(logistica|estoque|pedidos-livros)(\/|$)/, 'logistica'],
  [/^\/logistica(\/|$)/, 'logistica'],
  [/^\/(admin|polo|escola)\/estagios(\/|$)/, 'estagios'],
  [/^\/aluno\/estagio(\/|$)/, 'estagios'],
  [/^\/(admin\/)?chat(\/|$)/, 'chat'],
  [/^\/feed(\/|$)/, 'comunicacao'],
  [/^\/admin\/(feed|avisos)(\/|$)/, 'comunicacao'],
  [/^\/aluno\/avaliacoes(\/|$)/, 'avaliacoes'],
<<<<<<< HEAD
  [/^\/(admin|professor|aluno)\/ao-vivo(\/|$)/, 'ao_vivo'],
=======
  [/^\/((professor|aluno|admin)\/)?ao-vivo(\/|$)/, 'ao_vivo'],
>>>>>>> 9cb5ac6869a0fd4494dc8ae01a3fa28bf25f2544
];

export function modulosDaRota(caminho: string): Modulo[] {
  const caminhoSemQuery = caminho.split(/[?#]/)[0];
  return [...new Set(ROTAS.filter(([regex]) => regex.test(caminhoSemQuery)).map(([, m]) => m))];
}

export function rotaDisponivel(caminho: string, moduloAtivo: (m: Modulo) => boolean): boolean {
  return modulosDaRota(caminho).every(moduloAtivo);
}
