import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, Loader2, RefreshCw, XCircle } from 'lucide-react';
import { api, dataHora, Lote, PainelAtualizacoes } from '@/lib/api';

const ROTULO_STATUS: Record<string, string> = {
  pendente: 'Na fila', em_andamento: 'Atualizando', concluido: 'Atualizado', falhou: 'Falhou',
  cancelado: 'Cancelado', aguardando_acao: 'Aguardando',
};

/** Leva a versão do NEXUS publicada no Console a cada cliente: migrações, API e frontend, um por vez. */
export const AtualizacoesPagina: React.FC = () => {
  const [painel, setPainel] = useState<PainelAtualizacoes | null>(null);
  const [selecionados, setSelecionados] = useState<Set<string>>(new Set());
  const [lote, setLote] = useState<Lote | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  const carregar = useCallback(() => {
    api.get<PainelAtualizacoes>('/atualizacoes').then(setPainel).catch((e) => setErro(e.message));
  }, []);
  useEffect(carregar, [carregar]);

  // Enquanto o lote tem clientes na fila, a tela vai puxando os passos.
  useEffect(() => {
    if (!lote || !lote.jobs.some((j) => ['pendente', 'em_andamento'].includes(j.status))) return;
    if (lote.jobs.some((j) => j.status === 'falhou')) return;
    const t = setTimeout(() => {
      api.post<Lote>(`/lotes/${lote.lote_id}/avancar`).then((l) => { setLote(l); if (!l.jobs.some((j) => j.status === 'em_andamento')) carregar(); })
        .catch((e) => setErro(e.message));
    }, 2500);
    return () => clearTimeout(t);
  }, [lote, carregar]);

  const iniciar = async () => {
    if (!window.confirm(`Atualizar ${selecionados.size} cliente(s) para ${painel?.versao?.slice(0, 8) ?? painel?.ref}? Um por vez; para no primeiro erro.`)) return;
    setEnviando(true);
    setErro(null);
    try {
      setLote(await api.post<Lote>('/atualizacoes', { clientes: [...selecionados] }));
      setSelecionados(new Set());
    } catch (e) {
      setErro((e as Error).message);
    } finally {
      setEnviando(false);
    }
  };

  if (!painel) return erro ? <p className="text-sm text-red-300">{erro}</p> : <Loader2 className="h-5 w-5 animate-spin text-slate-400" />;
  const versao = painel.versao ?? painel.ref;
  const alternar = (id: string) => {
    const novo = new Set(selecionados);
    if (novo.has(id)) novo.delete(id); else novo.add(id);
    setSelecionados(novo);
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-white">Atualizações</h1>
        <p className="text-sm text-slate-400">
          Versão disponível: <code className="text-slate-200">{versao.slice(0, 12)}</code>. Cada cliente recebe as migrações do
          banco, depois a API e o frontend dessa versão. Migrações precisam ser compatíveis com a versão anterior (só acrescentar).
        </p>
      </div>
      {painel.pendencias.length > 0 && <p className="text-sm text-amber-300">Falta configurar: {painel.pendencias.join(', ')}.</p>}
      {erro && <p role="alert" className="text-sm text-red-300">{erro}</p>}

      {lote && (
        <section className="cartao space-y-2">
          <h2 className="text-sm font-bold text-white">Atualização em andamento</h2>
          {lote.jobs.map((j) => (
            <div key={j.id} className="flex flex-wrap items-center gap-2 text-sm">
              {j.status === 'concluido' ? <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                : j.status === 'falhou' ? <XCircle className="h-4 w-4 text-red-400" />
                  : j.status === 'em_andamento' ? <Loader2 className="h-4 w-4 animate-spin text-indigo-300" />
                    : <span className="h-4 w-4" />}
              <Link className="text-white hover:underline" to={`/clientes/${j.cliente_id}`}>{j.cliente_nome}</Link>
              <span className="text-slate-400">— {ROTULO_STATUS[j.status]}{j.status === 'em_andamento' ? `: ${j.passos.find((p) => p.chave === j.passo)?.titulo}` : ''}</span>
              {j.erro && <span className="w-full text-xs text-red-300">{j.erro}</span>}
            </div>
          ))}
          {lote.jobs.some((j) => j.status === 'falhou') && (
            <div className="flex gap-2 pt-2">
              <button type="button" className="botao-secundario" onClick={() => void api.post(`/jobs/${lote.jobs.find((j) => j.status === 'falhou')!.id}/tentar-de-novo`)
                .then(() => api.get<Lote>(`/lotes/${lote.lote_id}`)).then(setLote).catch((e) => setErro(e.message))}>
                <RefreshCw className="h-4 w-4" /> Tentar de novo
              </button>
              <button type="button" className="botao-secundario" onClick={() => void api.post<Lote>(`/lotes/${lote.lote_id}/cancelar`).then(setLote)}>
                Cancelar os restantes
              </button>
            </div>
          )}
        </section>
      )}

      <div className="overflow-x-auto rounded-xl border border-slate-800">
        <table className="w-full min-w-[640px] text-sm">
          <thead className="bg-slate-900 text-left text-xs uppercase tracking-wide text-slate-400">
            <tr>
              <th className="px-4 py-2" />
              <th className="px-4 py-2">Cliente</th>
              <th className="px-4 py-2">Versão instalada</th>
              <th className="px-4 py-2">Verificado</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800">
            {painel.clientes.map((c) => {
              const automatico = c.tem_banco && c.tem_projetos;
              const atual = c.versao_publicada && c.versao_publicada === painel.versao;
              return (
                <tr key={c.cliente_id}>
                  <td className="px-4 py-2">
                    <input type="checkbox" aria-label={`Atualizar ${c.nome}`} disabled={!automatico || c.status === 'suspenso'}
                      checked={selecionados.has(c.cliente_id)} onChange={() => alternar(c.cliente_id)} />
                  </td>
                  <td className="px-4 py-2">
                    <Link className="font-semibold text-white hover:underline" to={`/clientes/${c.cliente_id}`}>{c.nome}</Link>
                    {!automatico && <div className="text-xs text-slate-500">Instalação manual: atualizar pelo procedimento manual</div>}
                  </td>
                  <td className="px-4 py-2 font-mono text-xs">
                    <span className={atual ? 'text-emerald-300' : 'text-amber-300'}>{c.versao_publicada?.slice(0, 12) ?? '—'}</span>
                  </td>
                  <td className="px-4 py-2 text-slate-400">{dataHora(c.ultimo_status_em)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <div className="flex justify-end">
        <button type="button" className="botao" disabled={!selecionados.size || enviando || painel.pendencias.length > 0} onClick={() => void iniciar()}>
          {enviando ? <Loader2 className="h-4 w-4 animate-spin" /> : <RefreshCw className="h-4 w-4" />} Atualizar selecionados
        </button>
      </div>
    </div>
  );
};
