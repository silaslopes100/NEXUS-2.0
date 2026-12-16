import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { AlertCircle, Check, Eye, EyeOff, GraduationCap, Loader2, ShieldCheck } from 'lucide-react';
import { mensagemErro } from '@/features/comunicacao/api';
import { soltarConfete } from '@/features/ava/utils/confete';
import { useAuthStore } from '@/stores/authStore';
import { AlvoInscricao, vitrineApi } from '../api';
import { DocumentoFields } from '@/components/forms/DocumentoFields';
import { TelefoneInput } from '@/components/forms/TelefoneInput';
import { DocInternacional, cpfValido, docParaApi, mascaraCpf } from '@/lib/documentos';

const campo =
  'w-full rounded-xl border border-slate-700 bg-slate-950/70 px-3 py-2.5 text-sm text-white placeholder-slate-500 focus:border-nexus-yellow focus:outline-none focus:ring-1 focus:ring-nexus-yellow/30';
const rotulo = 'mb-1 block text-xs font-semibold uppercase tracking-wider text-slate-400';

const soDigitos = (v: string) => v.replace(/\D/g, '');

interface Props {
  /** Onde o aluno novo fica vinculado: uma Turma EAD ou um curso livre. */
  alvo: AlvoInscricao;
  textoBotao: string;
}

/** Cadastro público do aluno EAD em duas etapas; ao concluir, entra logado na loja. */
export const FormularioInscricao: React.FC<Props> = ({ alvo, textoBotao }) => {
  const navigate = useNavigate();
  const setSession = useAuthStore((s) => s.setSession);
  const [etapa, setEtapa] = useState<1 | 2>(1);
  const [form, setForm] = useState({ nome: '', sobrenome: '', cpf: '', data_nascimento: '', celular: '', email: '', senha: '', confirmar: '', site: '' });
  const [doc, setDoc] = useState<DocInternacional>({});
  const [aceite, setAceite] = useState(false);
  const [verSenha, setVerSenha] = useState(false);
  const [enviando, setEnviando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) => {
    let v = e.target.value;
    if (k === 'cpf') v = mascaraCpf(v);
    setForm((f) => ({ ...f, [k]: v }));
  };

  const docOk = doc.doc_internacional_numero?.trim()
    ? !!(doc.doc_internacional_tipo && doc.doc_internacional_pais)
    : cpfValido(form.cpf);
  const etapa1Ok = form.nome.trim().length >= 2 && form.sobrenome.trim() && docOk
    && form.data_nascimento && soDigitos(form.celular).length >= 10;
  const etapa2Ok = /\S+@\S+\.\S+/.test(form.email) && form.senha.length >= 8 && form.senha === form.confirmar && aceite;

  const inscrever = async () => {
    setEnviando(true);
    setErro(null);
    try {
      const r = await vitrineApi.inscrever({
        ...alvo, nome: form.nome.trim(), sobrenome: form.sobrenome.trim(), email: form.email.trim(),
        cpf: soDigitos(form.cpf) || null, ...docParaApi(doc),
        celular: form.celular, data_nascimento: form.data_nascimento,
        senha: form.senha, aceite_termos: aceite, site: form.site,
      });
      setSession(r.access_token, r.refresh_token, r.usuario, r.perfil || r.usuario.perfil, r.permissoes || []);
      soltarConfete(2600);
      navigate('/aluno/compras?bemvindo=1', { replace: true });
    } catch (e) {
      setErro(mensagemErro(e, 'Não foi possível concluir a inscrição.'));
    } finally {
      setEnviando(false);
    }
  };

  return (
    <form onSubmit={(e) => { e.preventDefault(); if (etapa === 1 && etapa1Ok) setEtapa(2); else if (etapa === 2 && etapa2Ok) void inscrever(); }}
      className="space-y-3">
      {erro && <p role="alert" className="flex items-start gap-2 rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-200"><AlertCircle size={16} className="mt-0.5 shrink-0" /> {erro}</p>}

      <div className="flex items-center gap-2 text-xs font-semibold">
        {(['Seus dados', 'Acesso'] as const).map((r, i) => (
          <React.Fragment key={r}>
            {i > 0 && <span className="h-px flex-1 bg-slate-700" />}
            <span className={`flex items-center gap-1.5 ${etapa === i + 1 ? 'text-nexus-yellow' : 'text-slate-500'}`}>
              <span className={`flex h-5 w-5 items-center justify-center rounded-full text-[10px] ${etapa > i + 1 ? 'bg-emerald-500 text-white' : etapa === i + 1 ? 'bg-nexus-yellow text-ink' : 'bg-slate-800'}`}>
                {etapa > i + 1 ? <Check size={11} /> : i + 1}
              </span>
              {r}
            </span>
          </React.Fragment>
        ))}
      </div>

      {/* honeypot: invisível para pessoas */}
      <input type="text" tabIndex={-1} autoComplete="off" value={form.site} onChange={set('site')}
        className="absolute -left-[9999px] h-0 w-0 opacity-0" aria-hidden="true" />

      {etapa === 1 ? (
        <>
          <div className="grid grid-cols-2 gap-3">
            <label><span className={rotulo}>Nome</span><input value={form.nome} onChange={set('nome')} className={campo} autoComplete="given-name" maxLength={120} /></label>
            <label><span className={rotulo}>Sobrenome</span><input value={form.sobrenome} onChange={set('sobrenome')} className={campo} autoComplete="family-name" maxLength={160} /></label>
          </div>
          <DocumentoFields inputCls={campo} labelCls={rotulo} cpf={form.cpf}
            onCpfChange={(cpf) => setForm((f) => ({ ...f, cpf }))} doc={doc} onDocChange={setDoc} />
          <div className="grid grid-cols-2 gap-3">
            <label><span className={rotulo}>Nascimento</span><input type="date" value={form.data_nascimento} onChange={set('data_nascimento')} className={campo} /></label>
            <label><span className={rotulo}>Celular</span><TelefoneInput value={form.celular} onChange={(celular) => setForm((f) => ({ ...f, celular }))} className={campo} autoComplete="tel" /></label>
          </div>
          <button type="submit" disabled={!etapa1Ok}
            className="w-full rounded-2xl bg-nexus-yellow py-3.5 text-sm font-extrabold text-ink hover:bg-nexus-yellow-hover disabled:opacity-50">
            Continuar
          </button>
        </>
      ) : (
        <>
          <label className="block"><span className={rotulo}>E-mail</span><input type="email" value={form.email} onChange={set('email')} className={campo} autoComplete="email" /></label>
          <label className="block">
            <span className={rotulo}>Crie uma senha</span>
            <span className="relative block">
              <input type={verSenha ? 'text' : 'password'} value={form.senha} onChange={set('senha')} className={`${campo} pr-10`} autoComplete="new-password" placeholder="Mínimo 8 caracteres" />
              <button type="button" tabIndex={-1} onClick={() => setVerSenha((v) => !v)} className="absolute inset-y-0 right-0 px-3 text-slate-500 hover:text-slate-300">
                {verSenha ? <EyeOff size={15} /> : <Eye size={15} />}
              </button>
            </span>
          </label>
          <label className="block">
            <span className={rotulo}>Confirme a senha</span>
            <input type={verSenha ? 'text' : 'password'} value={form.confirmar} onChange={set('confirmar')} className={campo} autoComplete="new-password" />
            {form.confirmar && form.confirmar !== form.senha && <span className="mt-1 block text-xs text-red-300">As senhas não conferem.</span>}
          </label>
          <label className="flex items-start gap-2 text-xs text-slate-300">
            <input type="checkbox" checked={aceite} onChange={(e) => setAceite(e.target.checked)} className="mt-0.5" />
            <span>
              Li e aceito os termos de matrícula e a{' '}
              {/* Nova aba: não perde o que já foi preenchido. */}
              <a href="/privacidade" target="_blank" rel="noreferrer" className="font-semibold text-nexus-yellow underline underline-offset-2">política de privacidade</a> (LGPD).
            </span>
          </label>
          <div className="flex gap-2">
            <button type="button" onClick={() => setEtapa(1)} className="rounded-2xl border border-slate-700 px-4 text-sm font-semibold text-slate-300 hover:bg-slate-800">Voltar</button>
            <button type="submit" disabled={!etapa2Ok || enviando}
              className="flex flex-1 items-center justify-center gap-2 rounded-2xl bg-nexus-yellow py-3.5 text-sm font-extrabold text-ink hover:bg-nexus-yellow-hover disabled:opacity-50">
              {enviando ? <Loader2 size={16} className="animate-spin" /> : <GraduationCap size={16} />} {textoBotao}
            </button>
          </div>
        </>
      )}
      <p className="flex items-center justify-center gap-1.5 text-[11px] text-slate-500"><ShieldCheck size={12} /> Seus dados ficam protegidos.</p>
      <p className="text-center text-xs text-slate-400">
        Já tem cadastro? <Link to="/inicio#entrar" className="font-semibold text-nexus-yellow">Entrar</Link>
      </p>
    </form>
  );
};
