import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Loader2 } from 'lucide-react';
import { api, dataHora, RegistroAuditoria } from '@/lib/api';

const ROTULOS: Record<string, string> = {
  login: 'Entrou no Console',
  login_falhou: 'Tentativa de login recusada',
  sessoes_encerradas: 'Encerrou todas as sessões',
  operador_criado: 'Operador criado',
  cliente_criado: 'Cliente cadastrado',
  cliente_editado: 'Cliente editado',
  cliente_excluido: 'Cliente excluído',
  contrato_salvo: 'Contrato salvo',
  cobranca_gerada: 'Cobrança gerada',
  cobranca_cancelada: 'Cobrança cancelada',
  pagamento_manual: 'Pagamento registrado à mão',
  licenca_ajustada: 'Validade da licença ajustada',
  webhook_asaas: 'Asaas avisou',
  instalacao_salva: 'Instalação salva',
  arquivo_enviado: 'Arquivo de marca enviado',
  config_salva: 'Configuração salva',
  config_publicada: 'Configuração publicada',
  publicacao_falhou: 'Publicação falhou',
};

const resumo = (r: RegistroAuditoria) => {
  const d = r.detalhes ?? {};
  if (r.acao === 'config_publicada') return `v${d.versao} → instalação v${d.versao_instalacao}${d.redeploy_disparado ? ' · novo build do frontend' : ''}`;
  if (r.acao === 'publicacao_falhou') return `v${d.versao}: ${d.erro}`;
  if (r.acao === 'config_salva') return `v${d.versao} (${d.edicao === 'ead' ? 'Só EAD' : 'Completo'})`;
  if (r.acao === 'arquivo_enviado') return String(d.tipo ?? '');
  if (r.acao === 'login_falhou') return String(d.email ?? '');
  if (r.acao === 'cliente_excluido') return `${d.nome} (${d.slug})`;
  if (r.acao === 'licenca_ajustada') return `licença ${d.numero} até ${String(d.valida_ate).split('-').reverse().join('/')} · ${d.observacao}`;
  if (r.acao === 'webhook_asaas') return `${d.evento}: ${d.resultado}`;
  if (r.acao === 'pagamento_manual') return String(d.observacao ?? '');
  if (r.acao === 'cobranca_gerada') return d.automatica ? 'automática (cron)' : '';
  return '';
};

export const TabelaAuditoria: React.FC<{ clienteId?: string }> = ({ clienteId }) => {
  const [registros, setRegistros] = useState<RegistroAuditoria[] | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    const filtro = clienteId ? `?cliente_id=${encodeURIComponent(clienteId)}&limite=200` : '?limite=300';
    api.get<RegistroAuditoria[]>(`/auditoria${filtro}`).then(setRegistros).catch((e) => setErro(e.message));
  }, [clienteId]);

  if (erro) return <p className="text-sm text-red-300">{erro}</p>;
  if (!registros) return <Loader2 className="h-5 w-5 animate-spin text-slate-400" />;
  if (!registros.length) return <p className="text-sm text-slate-400">Nada registrado ainda.</p>;
  return (
    <div className="overflow-x-auto rounded-xl border border-slate-800">
      <table className="w-full min-w-[640px] text-sm">
        <thead className="bg-slate-900 text-left text-xs uppercase tracking-wide text-slate-400">
          <tr>
            <th className="px-4 py-2">Quando</th>
            <th className="px-4 py-2">Quem</th>
            <th className="px-4 py-2">O quê</th>
            {!clienteId && <th className="px-4 py-2">Cliente</th>}
            <th className="px-4 py-2">IP</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-800">
          {registros.map((r) => (
            <tr key={r.id}>
              <td className="whitespace-nowrap px-4 py-2 text-slate-400">{dataHora(r.criado_em)}</td>
              <td className="px-4 py-2 text-slate-300">{r.operador_nome ?? '—'}</td>
              <td className="px-4 py-2">
                <span className={r.acao.includes('falhou') ? 'text-amber-300' : 'text-white'}>{ROTULOS[r.acao] ?? r.acao}</span>
                {resumo(r) && <div className="text-xs text-slate-400">{resumo(r)}</div>}
              </td>
              {!clienteId && (
                <td className="px-4 py-2">
                  {r.cliente_id ? <Link className="text-indigo-300 hover:underline" to={`/clientes/${r.cliente_id}`}>{r.cliente_nome}</Link>
                    : r.acao === 'cliente_excluido' ? <span className="text-slate-500 line-through">{String(r.detalhes?.nome ?? '')}</span> : '—'}
                </td>
              )}
              <td className="px-4 py-2 font-mono text-xs text-slate-500">{r.ip ?? '—'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
};

export const AuditoriaPagina: React.FC = () => (
  <div className="space-y-4">
    <div>
      <h1 className="text-2xl font-bold text-white">Auditoria</h1>
      <p className="text-sm text-slate-400">Tudo o que foi feito no Console, por quem e quando.</p>
    </div>
    <TabelaAuditoria />
  </div>
);
