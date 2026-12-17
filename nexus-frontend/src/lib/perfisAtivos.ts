import { normalizeUserRole } from '@/stores/authStore';
import type { PerfilAtribuido, User } from '@/types/auth';

/** Uma troca de perfil oferecida ao usuário. */
export interface OpcaoPerfil {
  /** Valor do header X-Perfil-Ativo; null volta ao perfil principal (sem header). */
  chave: string | null;
  rotulo: string;
}

const NOME_DO_PERFIL: Record<string, string> = {
  admin: 'Administrador',
  polo: 'Polo',
  escola: 'Escola',
  professor: 'Professor',
};

const nomeCanonico = (nome: string) => normalizeUserRole(nome) ?? nome.toLowerCase().trim();

/** Header X-Perfil-Ativo que seleciona o papel: "escola:<id>" e "polo:<id>" escolhem entre unidades. */
export const chaveDoPerfil = (p: PerfilAtribuido): string | null => {
  if (p.principal) return null;
  const nome = nomeCanonico(p.nome);
  if (nome === 'escola' && p.escola_id) return `escola:${p.escola_id}`;
  if (nome === 'polo' && p.polo_id) return `polo:${p.polo_id}`;
  return nome;
};

const rotuloDoPerfil = (p: PerfilAtribuido): string => {
  const nome = nomeCanonico(p.nome);
  const base = NOME_DO_PERFIL[nome] ?? p.nome;
  const unidade = nome === 'escola' ? p.escola_nome : nome === 'polo' ? p.polo_nome : null;
  const alvo = unidade ? `${base} — ${unidade}` : base;
  return p.principal ? `Voltar ao painel: ${alvo}` : `Entrar como ${alvo}`;
};

/** Trocas de perfil disponíveis agora (todas as do usuário, menos a que já está ativa). */
export const opcoesDePerfil = (user?: User | null): OpcaoPerfil[] => {
  if (!user) return [];
  const papeis = user.perfis_disponiveis ?? [];
  const opcoes = papeis.filter((p) => !p.ativo).map((p) => ({ chave: chaveDoPerfil(p), rotulo: rotuloDoPerfil(p) }));
  // Cadastro docente novo ainda sem papel de professor em usuario_perfis: o atalho antigo continua valendo.
  if (user.tambem_professor && !papeis.some((p) => nomeCanonico(p.nome) === 'professor')) {
    opcoes.push({ chave: 'professor', rotulo: 'Entrar como Professor' });
  }
  // Modo professor pelo atalho antigo e sem papéis listados: só resta voltar ao principal.
  if (user.perfil_principal && papeis.length === 0) {
    const principal = nomeCanonico(user.perfil_principal);
    opcoes.push({ chave: null, rotulo: `Voltar ao painel: ${NOME_DO_PERFIL[principal] ?? user.perfil_principal}` });
  }
  return opcoes;
};
