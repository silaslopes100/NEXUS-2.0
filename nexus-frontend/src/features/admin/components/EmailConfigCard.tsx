import React, { useEffect, useState } from 'react';
import { Loader2, Mail, Save, Send } from 'lucide-react';
import { adminApi, EmailConfig } from '@/features/admin/api';

const inputCls = 'w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-xl text-xs text-white placeholder-slate-500 focus:outline-none focus:border-nexus-yellow';

const ORIGEM: Record<EmailConfig['origem'], string> = {
  banco: 'Em uso: servidor salvo nesta tela.',
  ambiente: 'Em uso: variáveis SMTP_* do servidor. Salvar aqui passa a valer no lugar delas.',
  nenhum: 'Nenhum servidor configurado: os e-mails (ex.: recuperação de senha) não são enviados, só registrados no log.',
};

/** Servidor SMTP usado em todos os e-mails da plataforma (recuperação de senha, avisos...). */
export const EmailConfigCard: React.FC<{ onSalvo: (msg: string, erro?: boolean) => void }> = ({ onSalvo }) => {
  const [cfg, setCfg] = useState<EmailConfig | null>(null);
  const [senha, setSenha] = useState('');
  const [salvando, setSalvando] = useState(false);
  const [para, setPara] = useState('');
  const [testando, setTestando] = useState(false);

  useEffect(() => {
    adminApi.getEmail().then(setCfg).catch((e) => onSalvo(e.response?.data?.detail || 'Não foi possível carregar o e-mail.', true));
  }, [onSalvo]);

  if (!cfg) return <Loader2 className="h-5 w-5 animate-spin text-slate-400" />;

  const salvar = async (e: React.FormEvent) => {
    e.preventDefault();
    setSalvando(true);
    try {
      setCfg(await adminApi.setEmail({ ...cfg, remetente_email: cfg.remetente_email || null, senha: senha || null }));
      setSenha('');
      onSalvo('Servidor de e-mail salvo.');
    } catch (err: any) {
      onSalvo(err.response?.data?.detail?.toString?.() || 'Não foi possível salvar o servidor de e-mail.', true);
    } finally {
      setSalvando(false);
    }
  };

  const testar = async () => {
    setTestando(true);
    try {
      onSalvo((await adminApi.testarEmail(para)).mensagem);
    } catch (err: any) {
      onSalvo(err.response?.data?.detail?.toString?.() || 'Falha no envio do e-mail de teste.', true);
    } finally {
      setTestando(false);
    }
  };

  const campo = (rotulo: string, chave: 'host' | 'usuario' | 'remetente_email' | 'remetente_nome', extra = '', props: React.InputHTMLAttributes<HTMLInputElement> = {}) => (
    <label className={`space-y-1 ${extra}`}>
      <span className="text-[11px] font-semibold text-slate-400">{rotulo}</span>
      <input className={inputCls} value={cfg[chave] || ''} onChange={(e) => setCfg({ ...cfg, [chave]: e.target.value })} {...props} />
    </label>
  );

  return (
    <form onSubmit={salvar} className="glass space-y-4 rounded-2xl border border-indigo-500/30 bg-slate-900/80 p-5 shadow-md">
      <div className="flex items-center justify-between gap-3">
        <div>
          <h2 className="flex items-center gap-2 text-sm font-bold text-white"><Mail className="h-4 w-4 text-indigo-300" /> Servidor de e-mail (SMTP)</h2>
          <p className="text-xs text-slate-500">{ORIGEM[cfg.origem]} Deixe o servidor vazio para voltar às variáveis do servidor.</p>
        </div>
        <button disabled={salvando} className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-on-accent disabled:opacity-50">
          {salvando ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Save className="h-3.5 w-3.5" />} Salvar
        </button>
      </div>
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {campo('Servidor (host)', 'host', 'col-span-2', { placeholder: 'smtp.gmail.com' })}
        <label className="space-y-1">
          <span className="text-[11px] font-semibold text-slate-400">Porta</span>
          <select className={inputCls} value={cfg.porta} onChange={(e) => setCfg({ ...cfg, porta: Number(e.target.value) })}>
            <option value={587}>587 (STARTTLS)</option>
            <option value={465}>465 (SSL)</option>
            <option value={25}>25 (sem criptografia)</option>
          </select>
        </label>
        {campo('Usuário', 'usuario', '', { autoComplete: 'off' })}
        <label className="col-span-2 space-y-1">
          <span className="text-[11px] font-semibold text-slate-400">Senha</span>
          <input type="password" autoComplete="new-password" className={inputCls} value={senha} onChange={(e) => setSenha(e.target.value)}
            placeholder={cfg.senha_configurada ? '•••••••• (mantida; preencha só para trocar)' : 'Senha ou senha de app'} />
        </label>
        {campo('E-mail do remetente', 'remetente_email', '', { type: 'email', placeholder: 'nao-responda@escola.com' })}
        {campo('Nome do remetente', 'remetente_nome', '', { placeholder: 'Nome da plataforma' })}
      </div>
      <div className="flex flex-wrap items-end gap-2 border-t border-slate-800 pt-4">
        <label className="space-y-1">
          <span className="text-[11px] font-semibold text-slate-400">Enviar e-mail de teste para</span>
          <input type="email" className={`${inputCls} w-64`} value={para} onChange={(e) => setPara(e.target.value)} placeholder="voce@escola.com" />
        </label>
        <button type="button" onClick={() => void testar()} disabled={!para || testando || cfg.origem === 'nenhum'}
          className="inline-flex items-center gap-2 rounded-xl bg-slate-800 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-700 disabled:opacity-50">
          {testando ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Send className="h-3.5 w-3.5" />} Testar
        </button>
        <span className="text-[11px] text-slate-500">Testa o servidor salvo (salve antes de testar mudanças).</span>
      </div>
    </form>
  );
};
