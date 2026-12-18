export type UserRole = 'admin' | 'polo' | 'escola' | 'professor' | 'aluno' | 'financeiro' | 'logistica';

export interface Perfil {
  id?: string | null;
  nome: string;
  descricao?: string | null;
}

export interface Permissao {
  id?: string | null;
  chave: string;
  descricao?: string | null;
}

/** Um papel do usuário (perfil + polo/escola), para o seletor de perfil. */
export interface PerfilAtribuido {
  nome: string;
  polo_id?: string | null;
  polo_nome?: string | null;
  escola_id?: string | null;
  escola_nome?: string | null;
  principal: boolean;
  /** O papel em uso nesta requisição (o principal, se nenhum outro foi escolhido). */
  ativo: boolean;
}

export interface User {
  id: string;
  nome: string;
  sobrenome?: string;
  email?: string | null;
  cpf?: string | null;
  telefone?: string | null;
  celular?: string | null;
  foto_url?: string | null;
  status: string;
  perfil?: Perfil | null;
  polo_id?: string | null;
  escola_id?: string | null;
  permissoes: string[];
  ultimo_login_em?: string | null;
  tambem_aluno?: boolean;
  aluno_desistente?: boolean;
  /** Aluno da modalidade EAD: único perfil com acesso à Sala de Aula Virtual (AVA). */
  aluno_ead?: boolean;
  /** Professor: 'polo' (presencial) ou 'ead' (edita o conteúdo do AVA). */
  professor_tipo?: 'polo' | 'ead' | null;
  /** Usuário Polo que também atua como Escola: escolas acessíveis no mesmo login. */
  escolas_extras?: { id: string; nome?: string | null }[];
  tambem_escola?: boolean;
  /** Polo/Escola com cadastro ativo no Corpo Docente: pode alternar para o perfil professor. */
  tambem_professor?: boolean;
<<<<<<< HEAD
  /** Em modo professor: o perfil original ('polo' ou 'escola'). */
  perfil_principal?: string | null;
=======
  /** Quando outro papel está ativo: o perfil original do usuário. */
  perfil_principal?: string | null;
  /** Papéis que o usuário pode assumir (X-Perfil-Ativo). */
  perfis_disponiveis?: PerfilAtribuido[];
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
}

export interface LoginResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  usuario: User;
  perfil?: Perfil | null;
  permissoes: string[];
  /** Login por licença: disciplina (e avaliação ativa) para onde levar o aluno. */
  destino?: { disciplina_id?: string; avaliacao_id?: string | null } | null;
  via?: 'licenca' | null;
}

export interface RefreshTokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
}

export interface MessageResponse {
  message: string;
}
