import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertTriangle, CheckCircle2, Loader2, Plus } from 'lucide-react';
import { api, Cliente, dataBr, dataHora, SituacaoLicenca } from '@/lib/api';

export const SeloStatus: React.FC<{ cliente: Cliente }> = ({ cliente }) => {
  if (!cliente.api_url) return <span className="text-xs text-slate-500">Instalação não cadastrada</span>;
  if (!cliente.ultimo_status) return <span className="text-xs text-slate-500">Status não verificado</span>;
  return cliente.ultimo_status.ok ? (
    <span className="inline-flex items-center gap-1 text-xs text-emerald-300"><CheckCircle2 className="h-3.5 w-3.5" /> Conectada</span>
  ) : (
    <span className="inline-flex items-center gap-1 text-xs text-amber-300"><AlertTriangle className="h-3.5 w-3.5" /> Com problema</span>
  );
};

const SELO_LICENCA: Record<SituacaoLicenca, { texto: string; cor: string }> = {
  sem_licenca: { texto: 'Sem licença', cor: 'text-slate-500' },
  ativa: { texto: 'Em dia', cor: 'text-emerald-300' },
  aviso: { texto: 'Vence em breve', cor: 'text-amber-300' },
  carencia: { texto: 'Vencida (carência)', cor: 'text-orange-300' },
  suspensa: { texto: 'Suspensa', cor: 'text-red-300' },
};

export const SeloLicenca: React.FC<{ situacao: SituacaoLicenca; validaAte?: string | null }> = ({ situacao, validaAte }) => {
  const selo = SELO_LICENCA[situacao] ?? SELO_LICENCA.sem_licenca;
  return (
    <span className={`text-xs font-semibold ${selo.cor}`}>
      {selo.texto}{validaAte && <span className="block font-normal text-slate-500">até {dataBr(validaAte)}</span>}
    </span>
  );
};

export const ClientesPagina: React.FC = () => {
  const [clientes, setClientes] = useState<Cliente[] | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    api.get<Cliente[]>('/clientes').then(setClientes).catch((e) => setErro(e.message));
  }, []);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-white">Clientes</h1>
          <p className="text-sm text-slate-400">Cada cliente tem a sua instalação do NEXUS: marca, tema, edição e módulos.</p>
        </div>
        <Link to="/clientes/novo" className="botao"><Plus className="h-4 w-4" /> Novo cliente</Link>
      </div>

      {erro && <p className="text-sm text-red-300">{erro}</p>}
      {!clientes && !erro && <Loader2 className="h-5 w-5 animate-spin text-slate-400" />}
      {clientes?.length === 0 && (
        <div className="cartao text-center text-sm text-slate-400">Nenhum cliente ainda. Comece por “Novo cliente”.</div>
      )}

      {clientes && clientes.length > 0 && (
        <div className="overflow-x-auto rounded-xl border border-slate-800">
          <table className="w-full min-w-[760px] text-sm">
            <thead className="bg-slate-900 text-left text-xs uppercase tracking-wide text-slate-400">
              <tr>
                <th className="px-4 py-3">Cliente</th>
                <th className="px-4 py-3">Plataforma</th>
                <th className="px-4 py-3">Edição</th>
                <th className="px-4 py-3">Publicada</th>
                <th className="px-4 py-3">Instalação</th>
                <th className="px-4 py-3">Licença</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800">
              {clientes.map((c) => (
                <tr key={c.id} className="hover:bg-slate-900/60">
                  <td className="px-4 py-3">
                    <Link to={`/clientes/${c.id}`} className="font-semibold text-white hover:text-indigo-300">{c.nome}</Link>
                    <div className="text-xs text-slate-500">{c.slug}{c.status === 'suspenso' && ' · suspenso'}</div>
                  </td>
                  <td className="px-4 py-3 text-slate-300">{c.nome_plataforma ?? '—'}</td>
                  <td className="px-4 py-3 text-slate-300">{c.edicao === 'ead' ? 'Só EAD' : c.edicao === 'completo' ? 'Completo' : '—'}</td>
                  <td className="px-4 py-3 text-slate-300">
                    {c.versao_publicada ? `v${c.versao_publicada} · ${dataHora(c.publicada_em)}` : '—'}
                    {c.ultima_versao && c.ultima_versao !== c.versao_publicada && (
                      <div className="text-xs text-amber-300">v{c.ultima_versao} {c.ultima_status === 'falhou' ? 'falhou' : 'não publicada'}</div>
                    )}
                  </td>
                  <td className="px-4 py-3"><SeloStatus cliente={c} /></td>
                  <td className="px-4 py-3"><SeloLicenca situacao={c.licenca_situacao} validaAte={c.licenca_valida_ate} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};
