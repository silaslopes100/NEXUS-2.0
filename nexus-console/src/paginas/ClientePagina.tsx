import React, { useCallback, useEffect, useState } from 'react';
import { Link, NavLink, Route, Routes, useParams } from 'react-router-dom';
import { CheckCircle2, Circle, ExternalLink, Loader2, RefreshCw } from 'lucide-react';
import { api, Cliente, dataHora, TesteConexao } from '@/lib/api';
import { SeloStatus } from '@/paginas/ClientesPagina';
import { TabelaAuditoria } from '@/paginas/AuditoriaPagina';
import { InstalacaoAba } from '@/paginas/cliente/InstalacaoAba';
import { ConfiguracaoAba } from '@/paginas/cliente/ConfiguracaoAba';
import { VersoesAba } from '@/paginas/cliente/VersoesAba';
import { ProvisionamentoAba } from '@/paginas/cliente/ProvisionamentoAba';

const aba = ({ isActive }: { isActive: boolean }) =>
  `whitespace-nowrap border-b-2 px-3 py-2 text-sm font-medium ${isActive ? 'border-indigo-400 text-white' : 'border-transparent text-slate-400 hover:text-white'}`;

const Passo: React.FC<{ feito: boolean; titulo: string; para: string; descricao: string }> = ({ feito, titulo, para, descricao }) => (
  <Link to={para} className="flex items-start gap-3 rounded-lg p-3 hover:bg-slate-800/60">
    {feito ? <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-400" /> : <Circle className="mt-0.5 h-5 w-5 shrink-0 text-slate-600" />}
    <span>
      <span className={`block text-sm font-semibold ${feito ? 'text-slate-300' : 'text-white'}`}>{titulo}</span>
      <span className="block text-xs text-slate-500">{descricao}</span>
    </span>
  </Link>
);

const Resumo: React.FC<{ cliente: Cliente; recarregar: () => void }> = ({ cliente, recarregar }) => {
  const [verificando, setVerificando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const status = cliente.ultimo_status;

  const verificar = async () => {
    setVerificando(true);
    setErro(null);
    try {
      await api.post<TesteConexao>(`/clientes/${cliente.id}/status`);
      recarregar();
    } catch (e) {
      setErro((e as Error).message);
    } finally {
      setVerificando(false);
    }
  };

  return (
    <div className="grid gap-5 lg:grid-cols-2">
      <section className="cartao space-y-1">
        <h2 className="mb-2 text-sm font-bold text-white">Primeiros passos</h2>
        <Passo feito titulo="Cliente cadastrado" para="." descricao={`Identificador ${cliente.slug}`} />
        <Passo feito={!!cliente.ultima_versao} titulo="Marca, tema e módulos definidos" para="configuracao"
          descricao="Nome da plataforma, cores, logo, edição, perfis e módulos." />
        <Passo feito={!!cliente.api_url} titulo="Instalação criada" para={cliente.api_url ? 'instalacao' : 'provisionamento'}
          descricao="Automática (banco, projetos e deploys) ou conectando uma instalação feita à mão." />
        <Passo feito={!!cliente.versao_publicada} titulo="Configuração publicada" para="versoes"
          descricao="Envia a versão para a instalação do cliente." />
      </section>

      <section className="cartao space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-bold text-white">Instalação</h2>
          <SeloStatus cliente={cliente} />
        </div>
        {cliente.api_url ? (
          <dl className="grid grid-cols-3 gap-y-2 text-sm">
            <dt className="text-slate-500">API</dt><dd className="col-span-2 truncate font-mono text-xs text-slate-300">{cliente.api_url}</dd>
            <dt className="text-slate-500">Frontend</dt>
            <dd className="col-span-2 truncate text-slate-300">
              {cliente.front_url ? (
                <a href={cliente.front_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-indigo-300 hover:underline">
                  {cliente.front_url} <ExternalLink className="h-3 w-3" />
                </a>
              ) : '—'}
            </dd>
            <dt className="text-slate-500">Versão do app</dt><dd className="col-span-2 font-mono text-xs text-slate-300">{status?.versao_app ?? '—'}</dd>
            <dt className="text-slate-500">Config na instalação</dt><dd className="col-span-2 text-slate-300">{status?.versao_config != null ? `v${status.versao_config}` : '—'}</dd>
            <dt className="text-slate-500">Migrações</dt>
            <dd className="col-span-2 text-slate-300">
              {status?.migracoes ? `${status.migracoes.length} (última ${status.migracoes[status.migracoes.length - 1] ?? '—'})` : 'sem controle'}
            </dd>
            <dt className="text-slate-500">Verificado em</dt><dd className="col-span-2 text-slate-300">{dataHora(cliente.ultimo_status_em)}</dd>
          </dl>
        ) : (
          <p className="text-sm text-slate-400">Ainda não conectada.</p>
        )}
        {status && status.ok === false && <p className="text-sm text-amber-300">{status.erro}</p>}
        {erro && <p className="text-sm text-red-300">{erro}</p>}
        {cliente.api_url && (
          <button type="button" className="botao-secundario" onClick={() => void verificar()} disabled={verificando}>
            {verificando ? <Loader2 className="h-4 w-4 animate-spin" /> : <RefreshCw className="h-4 w-4" />} Verificar agora
          </button>
        )}
      </section>
    </div>
  );
};

export const ClientePagina: React.FC = () => {
  const { clienteId = '' } = useParams();
  const [cliente, setCliente] = useState<Cliente | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  const recarregar = useCallback(() => {
    api.get<Cliente>(`/clientes/${clienteId}`).then(setCliente).catch((e) => setErro(e.message));
  }, [clienteId]);
  useEffect(recarregar, [recarregar]);

  if (erro) return <p className="text-sm text-red-300">{erro}</p>;
  if (!cliente) return <Loader2 className="h-5 w-5 animate-spin text-slate-400" />;

  return (
    <div className="space-y-5">
      <div>
        <Link to="/" className="text-xs text-slate-500 hover:text-slate-300">← Clientes</Link>
        <h1 className="text-2xl font-bold text-white">{cliente.nome}</h1>
        <p className="text-sm text-slate-400">
          {cliente.nome_plataforma ? `${cliente.nome_plataforma} · ` : ''}
          {cliente.edicao === 'ead' ? 'Edição Só EAD' : cliente.edicao === 'completo' ? 'Edição Completo' : 'Sem configuração publicada'}
          {cliente.status === 'suspenso' && ' · suspenso'}
        </p>
      </div>
      <nav className="flex gap-1 overflow-x-auto border-b border-slate-800">
        <NavLink to="." end className={aba}>Resumo</NavLink>
        <NavLink to="provisionamento" className={aba}>Provisionamento</NavLink>
        <NavLink to="instalacao" className={aba}>Instalação</NavLink>
        <NavLink to="configuracao" className={aba}>Configuração</NavLink>
        <NavLink to="versoes" className={aba}>Versões</NavLink>
        <NavLink to="auditoria" className={aba}>Auditoria</NavLink>
      </nav>
      <Routes>
        <Route index element={<Resumo cliente={cliente} recarregar={recarregar} />} />
        <Route path="provisionamento" element={<ProvisionamentoAba cliente={cliente} aoMudar={recarregar} />} />
        <Route path="instalacao" element={<InstalacaoAba cliente={cliente} aoSalvar={setCliente} />} />
        <Route path="configuracao" element={<ConfiguracaoAba cliente={cliente} aoSalvar={recarregar} />} />
        <Route path="versoes" element={<VersoesAba cliente={cliente} aoPublicar={recarregar} />} />
        <Route path="auditoria" element={<TabelaAuditoria clienteId={cliente.id} />} />
      </Routes>
    </div>
  );
};
