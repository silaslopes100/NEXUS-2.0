import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { api, ErroApi, Operador } from '@/lib/api';

interface Sessao {
  operador: Operador | null;
  carregando: boolean;
  entrar: (email: string, senha: string, codigo: string) => Promise<void>;
  sair: (todas?: boolean) => Promise<void>;
}

const Contexto = createContext<Sessao | null>(null);

export const ProvedorSessao: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [operador, setOperador] = useState<Operador | null>(null);
  const [carregando, setCarregando] = useState(true);

  useEffect(() => {
    api
      .get<Operador>('/sessao')
      .then(setOperador)
      .catch((e) => {
        if (!(e instanceof ErroApi && e.status === 401)) console.error(e);
      })
      .finally(() => setCarregando(false));
  }, []);

  const entrar = useCallback(async (email: string, senha: string, codigo: string) => {
    setOperador(await api.post<Operador>('/sessao/login', { email, senha, codigo }));
  }, []);

  const sair = useCallback(async (todas = false) => {
    await api.post(todas ? '/sessao/sair-de-todas' : '/sessao/sair').catch(() => undefined);
    setOperador(null);
  }, []);

  return <Contexto.Provider value={{ operador, carregando, entrar, sair }}>{children}</Contexto.Provider>;
};

export function useSessao(): Sessao {
  const sessao = useContext(Contexto);
  if (!sessao) throw new Error('useSessao fora do ProvedorSessao');
  return sessao;
}
