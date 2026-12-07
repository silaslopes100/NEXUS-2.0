import React, { useEffect, useState } from 'react';
import { CheckCircle2, Copy, Loader2, PlugZap, XCircle } from 'lucide-react';
import { api, Cliente, TesteConexao } from '@/lib/api';

/** Liga o cliente à instalação dele: URL da API, INSTALACAO_ID, frontend e deploy hook. */
export const InstalacaoAba: React.FC<{ cliente: Cliente; aoSalvar: (c: Cliente) => void }> = ({ cliente, aoSalvar }) => {
  const [instalacaoId, setInstalacaoId] = useState(cliente.instalacao_id ?? cliente.slug);
  const [apiUrl, setApiUrl] = useState(cliente.api_url ?? '');
  const [frontUrl, setFrontUrl] = useState(cliente.front_url ?? '');
  const [hook, setHook] = useState('');
  const [removerHook, setRemoverHook] = useState(false);
  const [chavePublica, setChavePublica] = useState<string | null>(null);
  const [teste, setTeste] = useState<TesteConexao | null>(null);
  const [testando, setTestando] = useState(false);
  const [salvando, setSalvando] = useState(false);
  const [mensagem, setMensagem] = useState<{ erro: boolean; texto: string } | null>(null);

  useEffect(() => {
    api.get<{ chave_publica: string }>('/console/chave-publica')
      .then((r) => setChavePublica(r.chave_publica))
      .catch((e) => setChavePublica(`indisponível: ${e.message}`));
  }, []);

  const testar = async () => {
    setTestando(true);
    setTeste(null);
    try {
      setTeste(await api.post<TesteConexao>('/instalacoes/testar', { instalacao_id: instalacaoId, api_url: apiUrl }));
    } catch (e) {
      setTeste({ ok: false, erro: (e as Error).message });
    } finally {
      setTestando(false);
    }
  };

  const salvar = async (e: React.FormEvent) => {
    e.preventDefault();
    setSalvando(true);
    setMensagem(null);
    try {
      const atualizado = await api.put<Cliente>(`/clientes/${cliente.id}/instalacao`, {
        instalacao_id: instalacaoId,
        api_url: apiUrl,
        front_url: frontUrl || null,
        deploy_hook: removerHook ? '' : hook || null,
      });
      aoSalvar(atualizado);
      setHook('');
      setRemoverHook(false);
      setMensagem({ erro: false, texto: 'Instalação salva.' });
    } catch (err) {
      setMensagem({ erro: true, texto: (err as Error).message });
    } finally {
      setSalvando(false);
    }
  };

  return (
    <div className="grid gap-5 lg:grid-cols-[1fr_380px]">
      <form onSubmit={salvar} className="cartao space-y-4">
        <div>
          <label className="rotulo" htmlFor="iid">INSTALACAO_ID</label>
          <input id="iid" className="campo font-mono" required pattern="[a-z0-9][a-z0-9\-]{1,58}[a-z0-9]" value={instalacaoId}
            onChange={(e) => setInstalacaoId(e.target.value)} />
          <p className="mt-1 text-xs text-slate-500">O mesmo valor configurado na variável INSTALACAO_ID da API do cliente.</p>
        </div>
        <div>
          <label className="rotulo" htmlFor="api">URL da API do cliente</label>
          <input id="api" className="campo font-mono" required placeholder="https://api.escola.com.br" value={apiUrl}
            onChange={(e) => setApiUrl(e.target.value)} />
        </div>
        <div>
          <label className="rotulo" htmlFor="front">URL do frontend (opcional)</label>
          <input id="front" className="campo font-mono" placeholder="https://app.escola.com.br" value={frontUrl}
            onChange={(e) => setFrontUrl(e.target.value)} />
        </div>
        <div>
          <label className="rotulo" htmlFor="hook">Deploy Hook do frontend (Vercel)</label>
          <input id="hook" className="campo font-mono" type="password" autoComplete="off"
            placeholder={cliente.tem_deploy_hook ? 'configurado (preencha só para trocar)' : 'https://api.vercel.com/v1/integrations/deploy/...'}
            value={hook} onChange={(e) => setHook(e.target.value)} disabled={removerHook} />
          <p className="mt-1 text-xs text-slate-500">
            Projeto do frontend na Vercel → Settings → Git → Deploy Hooks. Com ele, publicar uma marca nova gera o build com
            favicon, ícones e título atualizados. Fica guardado cifrado.
          </p>
          {cliente.tem_deploy_hook && (
            <label className="mt-2 flex items-center gap-2 text-xs text-slate-400">
              <input type="checkbox" checked={removerHook} onChange={(e) => setRemoverHook(e.target.checked)} /> Remover o deploy hook
            </label>
          )}
        </div>
        {mensagem && <p className={`text-sm ${mensagem.erro ? 'text-red-300' : 'text-emerald-300'}`}>{mensagem.texto}</p>}
        <div className="flex flex-wrap gap-2">
          <button type="button" className="botao-secundario" onClick={() => void testar()} disabled={testando || !apiUrl}>
            {testando ? <Loader2 className="h-4 w-4 animate-spin" /> : <PlugZap className="h-4 w-4" />} Testar conexão
          </button>
          <button type="submit" className="botao" disabled={salvando}>
            {salvando && <Loader2 className="h-4 w-4 animate-spin" />} Salvar instalação
          </button>
        </div>
        {teste && (
          <div className={`rounded-lg border p-3 text-sm ${teste.ok ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-200' : 'border-red-500/40 bg-red-500/10 text-red-200'}`}>
            {teste.ok ? (
              <span className="flex items-center gap-2"><CheckCircle2 className="h-4 w-4" />
                Conectada: versão {teste.status?.versao_app}, configuração v{teste.status?.versao_config}, edição {teste.status?.edicao}.
              </span>
            ) : (
              <span className="flex items-start gap-2"><XCircle className="mt-0.5 h-4 w-4 shrink-0" />
                {teste.etapa === 'assinatura' ? 'A API respondeu, mas recusou a assinatura. ' : ''}{teste.erro}
              </span>
            )}
          </div>
        )}
      </form>

      <aside className="cartao space-y-3 text-sm">
        <h2 className="font-bold text-white">Na API do cliente</h2>
        <p className="text-slate-400">Configure estas variáveis no projeto da API (Vercel → Settings → Environment Variables) e gere um novo deploy:</p>
        <div>
          <p className="rotulo">INSTALACAO_ID</p>
          <code className="block rounded bg-slate-950 p-2 font-mono text-xs text-slate-200">{instalacaoId || '—'}</code>
        </div>
        <div>
          <p className="rotulo">CONSOLE_PUBLIC_KEY</p>
          <div className="flex items-start gap-2">
            <code className="block min-w-0 flex-1 break-all rounded bg-slate-950 p-2 font-mono text-xs text-slate-200">{chavePublica ?? '…'}</code>
            {chavePublica && !chavePublica.startsWith('indisponível') && (
              <button type="button" className="botao-secundario !p-2" title="Copiar"
                onClick={() => void navigator.clipboard?.writeText(chavePublica)}>
                <Copy className="h-4 w-4" />
              </button>
            )}
          </div>
        </div>
        <p className="text-xs text-slate-500">
          A chave pública não é segredo: ela só permite à instalação conferir que as alterações vieram deste Console.
          No frontend do cliente, defina também <code className="text-slate-300">MARCA_OBRIGATORIA=1</code>.
        </p>
      </aside>
    </div>
  );
};
