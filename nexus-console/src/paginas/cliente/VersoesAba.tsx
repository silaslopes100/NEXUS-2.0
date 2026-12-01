import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, Loader2, Send } from 'lucide-react';
import { api, Cliente, dataHora, ResultadoPublicacao, VersaoConfig } from '@/lib/api';
import { rotaCliente } from '@/lib/rotas';

const SELO: Record<VersaoConfig['status'], string> = {
  rascunho: 'border-slate-600 text-slate-300',
  publicada: 'border-emerald-500/50 text-emerald-300',
  falhou: 'border-red-500/50 text-red-300',
};

export const VersoesAba: React.FC<{ cliente: Cliente; aoPublicar: () => void }> = ({ cliente, aoPublicar }) => {
  const [versoes, setVersoes] = useState<VersaoConfig[] | null>(null);
  const [publicando, setPublicando] = useState<number | null>(null);
  const [resultado, setResultado] = useState<ResultadoPublicacao | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  const carregar = useCallback(() => {
    api.get<VersaoConfig[]>(`/clientes/${cliente.id}/configuracoes`).then(setVersoes).catch((e) => setErro(e.message));
  }, [cliente.id]);
  useEffect(carregar, [carregar]);

  const publicar = async (versao: number) => {
    if (!window.confirm(`Publicar a versão ${versao} na instalação de ${cliente.nome}? A mudança vale para todos os usuários do cliente.`)) return;
    setPublicando(versao);
    setErro(null);
    setResultado(null);
    try {
      setResultado(await api.post<ResultadoPublicacao>(`/clientes/${cliente.id}/configuracoes/${versao}/publicar`));
      aoPublicar();
    } catch (e) {
      setErro((e as Error).message);
    } finally {
      setPublicando(null);
      carregar();
    }
  };

  if (!versoes) return erro ? <p className="text-sm text-red-300">{erro}</p> : <Loader2 className="h-5 w-5 animate-spin text-slate-400" />;
  if (!versoes.length) {
    return <p className="cartao text-sm text-slate-400">Nenhuma versão ainda. Defina a <Link to={rotaCliente(cliente.id, 'configuracao')} className="text-indigo-300 underline">configuração</Link>.</p>;
  }

  return (
    <div className="space-y-4">
      {resultado && (
        <div className="rounded-lg border border-emerald-500/40 bg-emerald-500/10 p-3 text-sm text-emerald-200">
          <p className="flex items-center gap-2 font-semibold"><CheckCircle2 className="h-4 w-4" /> Versão {resultado.versao} publicada (v{resultado.versao_instalacao} na instalação).</p>
          <p className="mt-1 text-emerald-100/80">
            Telas, cores, logo e módulos mudam para os usuários em até 1 minuto.{' '}
            {resultado.redeploy_disparado
              ? 'Novo build do frontend iniciado para atualizar favicon, ícones do app e título.'
              : resultado.precisa_redeploy
                ? `Favicon, ícones do app e título mudaram: gere um novo deploy do frontend do cliente${resultado.erro_redeploy ? ` (o deploy hook falhou: ${resultado.erro_redeploy})` : ' (sem deploy hook cadastrado)'}.`
                : 'Não é preciso novo build do frontend.'}
          </p>
        </div>
      )}
      {erro && <p role="alert" className="rounded-lg border border-red-500/40 bg-red-500/10 p-3 text-sm text-red-200">{erro}</p>}

      <div className="overflow-x-auto rounded-xl border border-slate-800">
        <table className="w-full min-w-[640px] text-sm">
          <thead className="bg-slate-900 text-left text-xs uppercase tracking-wide text-slate-400">
            <tr>
              <th className="px-4 py-2">Versão</th>
              <th className="px-4 py-2">Situação</th>
              <th className="px-4 py-2">Criada</th>
              <th className="px-4 py-2">Publicada</th>
              <th className="px-4 py-2" />
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800">
            {versoes.map((v) => (
              <tr key={v.id}>
                <td className="px-4 py-2">
                  <span className="font-semibold text-white">v{v.versao}</span>
                  <div className="text-xs text-slate-500">{v.nome_plataforma} · {v.edicao === 'ead' ? 'Só EAD' : 'Completo'}</div>
                </td>
                <td className="px-4 py-2">
                  <span className={`rounded-full border px-2 py-0.5 text-xs ${SELO[v.status]}`}>{v.status}</span>
                  {v.erro && <div className="mt-1 max-w-xs text-xs text-red-300">{v.erro}</div>}
                </td>
                <td className="px-4 py-2 text-slate-400">{dataHora(v.criado_em)}<div className="text-xs">{v.criado_por_nome}</div></td>
                <td className="px-4 py-2 text-slate-400">
                  {v.publicada_em ? <>{dataHora(v.publicada_em)}<div className="text-xs">{v.publicada_por_nome}{v.redeploy_disparado && ' · novo build'}</div></> : '—'}
                </td>
                <td className="px-4 py-2 text-right">
                  <button type="button" className="botao !px-3 !py-1.5 text-xs" disabled={publicando !== null || !cliente.api_url}
                    onClick={() => void publicar(v.versao)}>
                    {publicando === v.versao ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Send className="h-3.5 w-3.5" />}
                    {v.status === 'publicada' ? 'Publicar de novo' : 'Publicar'}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
