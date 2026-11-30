import React, { useState } from 'react';
import { KeyRound, Loader2, ShieldCheck } from 'lucide-react';
import { useSessao } from '@/sessao';

export const LoginPagina: React.FC = () => {
  const { entrar } = useSessao();
  const [email, setEmail] = useState('');
  const [senha, setSenha] = useState('');
  const [codigo, setCodigo] = useState('');
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  const enviar = async (e: React.FormEvent) => {
    e.preventDefault();
    setErro(null);
    setEnviando(true);
    try {
      await entrar(email, senha, codigo);
    } catch (err) {
      setErro((err as Error).message);
      setCodigo('');
    } finally {
      setEnviando(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center p-4">
      <form onSubmit={enviar} className="cartao w-full max-w-sm space-y-4">
        <div className="flex items-center gap-2 text-lg font-bold text-white">
          <ShieldCheck className="h-6 w-6 text-indigo-400" /> NEXUS Console
        </div>
        <p className="text-sm text-slate-400">Acesso restrito à equipe que gerencia as instalações dos clientes.</p>
        {erro && <p role="alert" className="rounded-lg border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-200">{erro}</p>}
        <div>
          <label className="rotulo" htmlFor="email">E-mail</label>
          <input id="email" className="campo" type="email" autoComplete="username" required value={email}
            onChange={(e) => setEmail(e.target.value)} />
        </div>
        <div>
          <label className="rotulo" htmlFor="senha">Senha</label>
          <input id="senha" className="campo" type="password" autoComplete="current-password" required value={senha}
            onChange={(e) => setSenha(e.target.value)} />
        </div>
        <div>
          <label className="rotulo" htmlFor="codigo">Código do app autenticador</label>
          <input id="codigo" className="campo text-center font-mono tracking-[0.4em]" inputMode="numeric"
            autoComplete="one-time-code" pattern="[0-9]{6}" maxLength={6} required value={codigo}
            onChange={(e) => setCodigo(e.target.value.replace(/\D/g, ''))} />
        </div>
        <button type="submit" className="botao w-full" disabled={enviando}>
          {enviando ? <Loader2 className="h-4 w-4 animate-spin" /> : <KeyRound className="h-4 w-4" />} Entrar
        </button>
      </form>
    </div>
  );
};
