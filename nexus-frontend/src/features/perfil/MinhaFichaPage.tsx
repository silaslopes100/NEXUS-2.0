import React, { useEffect, useRef, useState } from 'react';
import { CheckCircle2, ImagePlus, KeyRound, Loader2, Save, UserRound } from 'lucide-react';
import { apiClient } from '@/api/client';
import { apiErrorMessage } from '@/features/alunos/api';
import { formatPhone, onlyDigits } from '@/features/alunos/profileSchema';
import { UsuarioAvatarProprio } from '@/components/layout/UsuarioAvatarProprio';
import { useAuthStore } from '@/stores/authStore';

/** Dados do próprio usuário (GET/PUT /perfil, comum a todos os perfis). */
interface Perfil {
  id: string;
  nome: string;
  sobrenome?: string | null;
  email?: string | null;
  telefone?: string | null;
  celular?: string | null;
  foto_url?: string | null;
  perfil_nome?: string | null;
}

const campo =
  'w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-white outline-none placeholder:text-slate-600 focus:border-nexus-yellow disabled:opacity-60';
const rotulo = 'mb-1 block text-xs font-semibold text-slate-300';
const botao =
  'inline-flex items-center gap-2 rounded-xl bg-nexus-yellow px-4 py-2 text-sm font-bold text-ink hover:bg-nexus-yellow-hover disabled:opacity-50';
const cartao = 'space-y-4 rounded-2xl border border-slate-800 bg-slate-900/80 p-5';

/** Ficha cadastral do próprio usuário (polo, escola, professor, financeiro e logística). */
export const MinhaFichaPage: React.FC = () => {
  const { user, setUser } = useAuthStore();
  const inputFoto = useRef<HTMLInputElement>(null);
  const [enviandoFoto, setEnviandoFoto] = useState(false);
  const [msgFoto, setMsgFoto] = useState<{ ok: boolean; texto: string } | null>(null);
  const [perfil, setPerfil] = useState<Perfil | null>(null);
  const [telefone, setTelefone] = useState('');
  const [celular, setCelular] = useState('');
  const [salvando, setSalvando] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; texto: string } | null>(null);
  const [senhaAtual, setSenhaAtual] = useState('');
  const [novaSenha, setNovaSenha] = useState('');
  const [trocandoSenha, setTrocandoSenha] = useState(false);
  const [msgSenha, setMsgSenha] = useState<{ ok: boolean; texto: string } | null>(null);

  const aplicar = (p: Perfil) => {
    setPerfil(p);
    setTelefone(formatPhone(p.telefone || ''));
    setCelular(formatPhone(p.celular || ''));
  };

  useEffect(() => {
    apiClient
      .get<Perfil>('/perfil')
      .then((r) => aplicar(r.data))
      .catch((e) => setMsg({ ok: false, texto: apiErrorMessage(e, 'Não foi possível carregar sua ficha.') }));
  }, []);

  const salvar = async (e: React.FormEvent) => {
    e.preventDefault();
    setSalvando(true);
    setMsg(null);
    try {
      const r = await apiClient.put<Perfil>('/perfil', { telefone: onlyDigits(telefone), celular: onlyDigits(celular) });
      aplicar(r.data);
      setMsg({ ok: true, texto: 'Dados de contato atualizados.' });
    } catch (err) {
      setMsg({ ok: false, texto: apiErrorMessage(err, 'Não foi possível salvar.') });
    } finally {
      setSalvando(false);
    }
  };

  const trocarSenha = async (e: React.FormEvent) => {
    e.preventDefault();
    setTrocandoSenha(true);
    setMsgSenha(null);
    try {
      await apiClient.put('/perfil/senha', { senha_atual: senhaAtual, nova_senha: novaSenha });
      setSenhaAtual('');
      setNovaSenha('');
      setMsgSenha({ ok: true, texto: 'Senha atualizada.' });
    } catch (err) {
      setMsgSenha({ ok: false, texto: apiErrorMessage(err, 'Não foi possível trocar a senha.') });
    } finally {
      setTrocandoSenha(false);
    }
  };

  const enviarFoto = async (arquivo: File) => {
    setEnviandoFoto(true);
    setMsgFoto(null);
    try {
      const dados = new FormData();
      dados.append('foto', arquivo);
      const r = await apiClient.post<{ foto_url: string }>('/perfil/foto', dados, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      // Atualiza o avatar do topo e o desta página.
      if (user) setUser({ ...user, foto_url: r.data.foto_url });
      setMsgFoto({ ok: true, texto: 'Foto atualizada.' });
    } catch (err) {
      setMsgFoto({ ok: false, texto: apiErrorMessage(err, 'Não foi possível enviar a foto.') });
    } finally {
      setEnviandoFoto(false);
    }
  };

  const aviso = (m: { ok: boolean; texto: string } | null) =>
    m && (
      <p className={`flex items-center gap-2 text-sm ${m.ok ? 'text-emerald-300' : 'text-red-300'}`}>
        {m.ok && <CheckCircle2 size={16} />} {m.texto}
      </p>
    );

  if (!perfil) {
    return (
      <div className="mx-auto max-w-3xl p-4">
        {msg ? aviso(msg) : <Loader2 className="mx-auto animate-spin text-nexus-yellow" />}
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <header className="flex items-center gap-4">
        <UsuarioAvatarProprio
          usuarioId={user?.id}
          fotoUrl={user?.foto_url}
          nome={perfil.nome}
          className="flex h-16 w-16 items-center justify-center rounded-2xl border border-slate-700 bg-slate-800 text-xl font-bold text-nexus-yellow"
        />
        <div>
          <h1 className="flex items-center gap-2 text-2xl font-bold text-white">
            <UserRound className="h-6 w-6 text-nexus-yellow" /> Minha ficha
          </h1>
          <p className="text-sm text-slate-400">{perfil.perfil_nome}</p>
          <input ref={inputFoto} type="file" hidden accept="image/jpeg,image/png,image/webp"
            onChange={(e) => { const f = e.target.files?.[0]; if (f) void enviarFoto(f); e.target.value = ''; }} />
          <button type="button" onClick={() => inputFoto.current?.click()} disabled={enviandoFoto}
            className="mt-2 inline-flex items-center gap-1.5 text-xs font-semibold text-nexus-yellow hover:underline disabled:opacity-50">
            {enviandoFoto ? <Loader2 size={14} className="animate-spin" /> : <ImagePlus size={14} />}
            {user?.foto_url ? 'Trocar foto' : 'Enviar foto'} <span className="font-normal text-slate-500">(JPG, PNG ou WEBP, até 4 MB)</span>
          </button>
          {aviso(msgFoto)}
        </div>
      </header>

      <form onSubmit={salvar} className={cartao}>
        <div className="grid gap-4 sm:grid-cols-2">
          <label>
            <span className={rotulo}>Nome</span>
            <input className={campo} value={[perfil.nome, perfil.sobrenome].filter(Boolean).join(' ')} disabled />
          </label>
          <label>
            <span className={rotulo}>E-mail</span>
            <input className={campo} value={perfil.email || ''} disabled />
          </label>
          <label>
            <span className={rotulo}>Telefone</span>
            <input className={campo} value={telefone} onChange={(e) => setTelefone(formatPhone(e.target.value))} placeholder="(00) 0000-0000" />
          </label>
          <label>
            <span className={rotulo}>Celular</span>
            <input className={campo} value={celular} onChange={(e) => setCelular(formatPhone(e.target.value))} placeholder="(00) 00000-0000" />
          </label>
        </div>
        <p className="text-[11px] text-slate-500">Nome e e-mail são alterados pela secretaria/administração.</p>
        {aviso(msg)}
        <button type="submit" className={botao} disabled={salvando}>
          {salvando ? <Loader2 size={16} className="animate-spin" /> : <Save size={16} />} Salvar
        </button>
      </form>

      <form onSubmit={trocarSenha} className={cartao}>
        <h2 className="flex items-center gap-2 font-semibold text-white">
          <KeyRound size={18} className="text-nexus-yellow" /> Trocar senha
        </h2>
        <div className="grid gap-4 sm:grid-cols-2">
          <label>
            <span className={rotulo}>Senha atual</span>
            <input type="password" autoComplete="current-password" required className={campo} value={senhaAtual}
              onChange={(e) => setSenhaAtual(e.target.value)} />
          </label>
          <label>
            <span className={rotulo}>Nova senha (mínimo 8 caracteres)</span>
            <input type="password" autoComplete="new-password" required minLength={8} className={campo} value={novaSenha}
              onChange={(e) => setNovaSenha(e.target.value)} />
          </label>
        </div>
        {aviso(msgSenha)}
        <button type="submit" className={botao} disabled={trocandoSenha}>
          {trocandoSenha && <Loader2 size={16} className="animate-spin" />} Trocar senha
        </button>
      </form>
    </div>
  );
};
