import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Loader2, Rocket } from 'lucide-react';
import { api, CargaCliente, Cliente, Job, SituacaoProvedores } from '@/lib/api';
import { rotaCliente } from '@/lib/rotas';
import { ProgressoJob, useJob } from '@/componentes/ProgressoJob';

/** Cria a instalação do cliente do zero: banco Neon, projetos Vercel, esquema, admin, marca e deploys. */
export const ProvisionamentoAba: React.FC<{ cliente: Cliente; aoMudar: () => void }> = ({ cliente, aoMudar }) => {
  const [jobId, setJobId] = useState<string | null>(null);
  const [carregado, setCarregado] = useState(false);
  const [provedores, setProvedores] = useState<SituacaoProvedores | null>(null);
  const [carga, setCarga] = useState<CargaCliente | null>(null);
  const [form, setForm] = useState({ admin_nome: '', admin_email: '', dominio_front: '', dominio_api: '', regiao: '', dias_teste: '30' });
  const [enviando, setEnviando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const { job, setJob } = useJob(jobId, (j) => { if (j.status === 'concluido') aoMudar(); });

  useEffect(() => {
    Promise.all([api.get<Job[]>(`/clientes/${cliente.id}/jobs`), api.get<SituacaoProvedores>('/provedores')])
      .then(([jobs, prov]) => {
        const prov_ = jobs.find((j) => j.tipo === 'provisionamento' && j.status !== 'cancelado');
        setJobId(prov_?.id ?? null);
        setProvedores(prov);
        setForm((f) => ({ ...f, regiao: prov.regiao_neon }));
      })
      .then(() => api.get<CargaCliente>(`/clientes/${cliente.id}/carga`).then(setCarga))
      .catch((e) => setErro(e.message))
      .finally(() => setCarregado(true));
  }, [cliente.id]);

  if (!carregado) return <Loader2 className="h-5 w-5 animate-spin text-slate-400" />;
  if (jobId && job) {
    return <ProgressoJob job={job} slugCliente={cliente.slug} aoAtualizar={(j) => { setJob(j); if (j.status === 'cancelado') setJobId(null); }} />;
  }
  if (jobId) return <Loader2 className="h-5 w-5 animate-spin text-slate-400" />;

  if (cliente.api_url) {
    return <p className="cartao text-sm text-slate-400">Este cliente já tem instalação (veja a aba Instalação). O provisionamento automático é para clientes novos.</p>;
  }

  const iniciar = async (e: React.FormEvent) => {
    e.preventDefault();
    setEnviando(true);
    setErro(null);
    try {
      const novo = await api.post<Job>(`/clientes/${cliente.id}/provisionar`, {
        admin_nome: form.admin_nome,
        admin_email: form.admin_email,
        regiao: form.regiao || null,
        dominio_front: form.dominio_front || null,
        dominio_api: form.dominio_api || null,
        dias_teste: Number(form.dias_teste) || 30,
      });
      setJobId(novo.id);
    } catch (err) {
      setErro((err as Error).message);
    } finally {
      setEnviando(false);
    }
  };
  const campo = (chave: keyof typeof form) => ({
    value: form[chave],
    onChange: (e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, [chave]: e.target.value }),
  });
  const semConfig = !cliente.ultima_versao;

  return (
    <form onSubmit={iniciar} className="grid gap-5 lg:grid-cols-[1fr_340px]">
      <div className="cartao space-y-4">
        <h2 className="text-sm font-bold text-white">Criar a instalação automaticamente</h2>
        <p className="text-sm text-slate-400">
          O Console cria o banco na Neon, os projetos da API e do frontend na Vercel, as tabelas e o administrador,
          aplica a marca e publica tudo. Você acompanha passo a passo e só faz à mão a ligação do armazenamento de arquivos.
        </p>
        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label className="rotulo" htmlFor="adm-nome">Administrador da escola (nome)</label>
            <input id="adm-nome" className="campo" required minLength={3} {...campo('admin_nome')} />
          </div>
          <div>
            <label className="rotulo" htmlFor="adm-email">E-mail do administrador</label>
            <input id="adm-email" className="campo" type="email" required {...campo('admin_email')} />
          </div>
          <div>
            <label className="rotulo" htmlFor="dom-front">Domínio da plataforma (opcional)</label>
            <input id="dom-front" className="campo font-mono" placeholder="app.escola.com.br" {...campo('dominio_front')} />
          </div>
          <div>
            <label className="rotulo" htmlFor="dom-api">Domínio da API (opcional)</label>
            <input id="dom-api" className="campo font-mono" placeholder="api.escola.com.br" {...campo('dominio_api')} />
          </div>
          <div>
            <label className="rotulo" htmlFor="regiao">Região do banco (Neon)</label>
            <input id="regiao" className="campo font-mono" {...campo('regiao')} />
          </div>
          <div>
            <label className="rotulo" htmlFor="dias-teste">Licença inicial (dias)</label>
            <input id="dias-teste" className="campo" type="number" min={1} max={365} required {...campo('dias_teste')} />
            <p className="mt-1 text-xs text-slate-500">Período de teste ou até o primeiro pagamento.</p>
          </div>
        </div>
        <p className="text-xs text-slate-500">
          Sem domínio próprio, a plataforma fica em nexus-{cliente.slug}.vercel.app. Domínios informados são adicionados aos
          projetos; o DNS (CNAME para cname.vercel-dns.com) é configurado depois, por quem cuida do domínio.
        </p>
        {erro && <p role="alert" className="text-sm text-red-300">{erro}</p>}
        <button type="submit" className="botao" disabled={enviando || semConfig || !!provedores?.pendencias.length}>
          {enviando ? <Loader2 className="h-4 w-4 animate-spin" /> : <Rocket className="h-4 w-4" />} Criar instalação
        </button>
      </div>

      <aside className="cartao space-y-3 text-sm">
        <h3 className="font-bold text-white">Antes de começar</h3>
        <p className={semConfig ? 'text-amber-300' : 'text-emerald-300'}>
          {semConfig ? <>Defina a <Link to={rotaCliente(cliente.id, 'configuracao')} className="underline">configuração</Link> (marca, edição e módulos).</> : '✓ Configuração definida.'}
        </p>
        {provedores?.pendencias.length ? (
          <p className="text-amber-300">Falta configurar no Console: {provedores.pendencias.join(', ')}.</p>
        ) : (
          <p className="text-emerald-300">✓ Neon e Vercel configurados.</p>
        )}
        {carga && (carga.parametros.polo.ativo || carga.parametros.cursos.ativo) ? (
          <p className={carga.origem_configurada ? 'text-emerald-300' : 'text-amber-300'}>
            {carga.origem_configurada ? '✓ ' : ''}<Link to={rotaCliente(cliente.id, 'carga')} className="underline">Carga inicial</Link>:{' '}
            {[carga.parametros.polo.ativo && '1 polo com escolas, usuários, alunos e professores',
              carga.parametros.cursos.ativo && `${carga.parametros.cursos.curso_ids.length} curso(s) com disciplinas, avaliações e conteúdos`].filter(Boolean).join(' e ')}
            {carga.origem_configurada ? '.' : ' — falta configurar CONSOLE_NEXUS_ORIGEM_DSN.'}
          </p>
        ) : (
          <p className="text-slate-400">
            Sem <Link to={rotaCliente(cliente.id, 'carga')} className="underline">carga inicial</Link>: a instalação começa vazia (opcional).
          </p>
        )}
        {provedores && (
          <p className="text-xs text-slate-500">
            Versão instalada: {provedores.versao ? provedores.versao.slice(0, 8) : provedores.ref} de {provedores.repositorio ?? '—'}.
          </p>
        )}
      </aside>
    </form>
  );
};
