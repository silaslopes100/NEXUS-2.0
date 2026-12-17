import { describe, expect, it } from 'vitest';
import { chaveDoPerfil, opcoesDePerfil } from '@/lib/perfisAtivos';
import type { PerfilAtribuido, User } from '@/types/auth';

const papel = (p: Partial<PerfilAtribuido> & { nome: string }): PerfilAtribuido => ({ principal: false, ativo: false, ...p });
const usuario = (extra: Partial<User>): User => ({ id: 'u1', nome: 'Ana', status: 'ativo', permissoes: [], ...extra });

describe('chaveDoPerfil', () => {
  it('o principal não manda header; escola e polo escolhem a unidade; os demais vão pelo nome', () => {
    expect(chaveDoPerfil(papel({ nome: 'polo', principal: true, polo_id: 'P1' }))).toBeNull();
    expect(chaveDoPerfil(papel({ nome: 'escola', escola_id: 'E1' }))).toBe('escola:E1');
    expect(chaveDoPerfil(papel({ nome: 'coordenador_polo', polo_id: 'P2' }))).toBe('polo:P2');
    expect(chaveDoPerfil(papel({ nome: 'professor' }))).toBe('professor');
    expect(chaveDoPerfil(papel({ nome: 'admin' }))).toBe('admin');
  });
});

describe('opcoesDePerfil', () => {
  it('lista todos os papéis menos o ativo, com o nome da unidade', () => {
    const user = usuario({
      perfis_disponiveis: [
        papel({ nome: 'polo', principal: true, ativo: true, polo_id: 'P1', polo_nome: 'Polo A' }),
        papel({ nome: 'escola', escola_id: 'E1', escola_nome: 'Escola B' }),
        papel({ nome: 'professor' }),
      ],
    });
    expect(opcoesDePerfil(user)).toEqual([
      { chave: 'escola:E1', rotulo: 'Entrar como Escola — Escola B' },
      { chave: 'professor', rotulo: 'Entrar como Professor' },
    ]);
  });

  it('com outro papel ativo, oferece voltar ao principal (sem header)', () => {
    const user = usuario({
      perfil_principal: 'polo',
      perfis_disponiveis: [
        papel({ nome: 'polo', principal: true, polo_id: 'P1', polo_nome: 'Polo A' }),
        papel({ nome: 'professor', ativo: true }),
      ],
    });
    expect(opcoesDePerfil(user)).toEqual([{ chave: null, rotulo: 'Voltar ao painel: Polo — Polo A' }]);
  });

  it('cadastro docente novo, sem a linha de professor, mantém o atalho antigo', () => {
    const user = usuario({
      tambem_professor: true,
      perfis_disponiveis: [papel({ nome: 'polo', principal: true, ativo: true })],
    });
    expect(opcoesDePerfil(user)).toEqual([{ chave: 'professor', rotulo: 'Entrar como Professor' }]);
  });

  it('não repete professor quando a linha já existe', () => {
    const user = usuario({
      tambem_professor: true,
      perfis_disponiveis: [papel({ nome: 'polo', principal: true, ativo: true }), papel({ nome: 'professor' })],
    });
    expect(opcoesDePerfil(user).map((o) => o.chave)).toEqual(['professor']);
  });

  it('modo professor antigo, sem papéis listados, só oferece voltar', () => {
    expect(opcoesDePerfil(usuario({ perfil_principal: 'escola' }))).toEqual([
      { chave: null, rotulo: 'Voltar ao painel: Escola' },
    ]);
  });

  it('sem usuário ou sem papéis, não oferece nada', () => {
    expect(opcoesDePerfil(null)).toEqual([]);
    expect(opcoesDePerfil(usuario({}))).toEqual([]);
  });
});
