import React, { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { AlertTriangle, CheckCircle2, Database, Loader2, Lock, Play, Save, Search, X } from 'lucide-react';
import { api, CargaCliente, CatalogoCarga, Cliente, CursoOrigem, dataHora, GrupoCarga, Job, ParametrosCarga, PoloOrigem } from '@/lib/api';
import { rotaCliente } from '@/lib/rotas';
import { ProgressoJob, useJob } from '@/componentes/ProgressoJob';

const normalizarTexto = (t: string) => t.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();

/** Tabela principal do grupo + as relacionadas, que vão junto obrigatoriamente (não dá para desmarcar). */
const TabelasDoGrupo: React.FC<{ grupo: GrupoCarga; ativo: boolean; aoMudar: (v: boolean) => void; contagens?: Record<string, string> }> = ({
  grupo, ativo, aoMudar, contagens = {},
}) => (
  <ul className="space-y-1.5 text-sm">
    <li>
      <label className="flex cursor-pointer items-center gap-2 font-semibold text-white">
        <input type="checkbox" className="h-4 w-4 accent-indigo-500" checked={ativo} onChange={(e) => aoMudar(e.target.checked)} />
        <code>{grupo.tabela}</code>
        {contagens[grupo.tabela] && <span className="text-xs font-normal text-slate-400">{contagens[grupo.tabela]}</span>}
      </label>
    </li>
    {grupo.relacionadas.map((r) => (
      <li key={r.tabela} className="ml-6 flex items-start gap-2" title="Tabela relacionada: vai junto obrigatoriamente">
        <input type="checkbox" className="mt-0.5 h-4 w-4 accent-indigo-500" checked={ativo} disabled aria-label={`${r.tabela} (obrigatória)`} />
        <span className={ativo ? 'text-slate-200' : 'text-slate-500'}>
          <code>{r.tabela}</code>
          <Lock className="ml-1 inline h-3 w-3 text-slate-500" />
          {contagens[r.tabela] && <span className="ml-2 text-xs text-slate-400">{contagens[r.tabela]}</span>}
          <span className="block text-xs text-slate-500">{r.motivo}</span>
        </span>
      </li>
    ))}
  </ul>
);

const Busca: React.FC<{ id: string; valor: string; aoMudar: (v: string) => void; placeholder: string }> = ({ id, valor, aoMudar, placeholder }) => (
  <div className="relative">
    <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
    <input id={id} className="campo !pl-9" placeholder={placeholder} value={valor} onChange={(e) => aoMudar(e.target.value)} />
  </div>
);

/** Parâmetros da carga inicial: o que vem da base atual do NEXUS para o banco novo do cliente, na implantação. */
export const CargaAba: React.FC<{ cliente: Cliente }> = ({ cliente }) => {
  const [catalogo, setCatalogo] = useState<CatalogoCarga | null>(null);
  const [salvo, setSalvo] = useState<CargaCliente | null>(null);
  const [params, setParams] = useState<ParametrosCarga | null>(null);
  const [polos, setPolos] = useState<PoloOrigem[] | null>(null);
  const [cursos, setCursos] = useState<CursoOrigem[] | null>(null);
  const [erroOrigem, setErroOrigem] = useState<string | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [buscaPolo, setBuscaPolo] = useState('');
  const [buscaCurso, setBuscaCurso] = useState('');
  const [salvando, setSalvando] = useState(false);
  const [salvoAgora, setSalvoAgora] = useState(false);
  const [jobId, setJobId] = useState<string | null>(null);
  const [confirmando, setConfirmando] = useState(false);
  const [iniciando, setIniciando] = useState(false);
  const [erroExecucao, setErroExecucao] = useState<string | null>(null);
  // Ao terminar, relê o resumo (resultado da última execução).
  const { job, setJob } = useJob(jobId, (j) => {
    if (j.status === 'concluido') api.get<CargaCliente>(`/clientes/${cliente.id}/carga`).then(setSalvo).catch(() => undefined);
  });

  useEffect(() => {
    Promise.all([api.get<CatalogoCarga>('/origem/catalogo'), api.get<CargaCliente>(`/clientes/${cliente.id}/carga`)])
      .then(([cat, carga]) => {
        setCatalogo(cat);
        setSalvo(carga);
        setParams(carga.parametros);
        setJobId(carga.job_atual);
        if (cat.configurada) {
          Promise.all([api.get<PoloOrigem[]>('/origem/polos'), api.get<CursoOrigem[]>('/origem/cursos')])
            .then(([p, c]) => { setPolos(p); setCursos(c); })
            .catch((e) => setErroOrigem(e.message));
        }
      })
      .catch((e) => setErro(e.message));
  }, [cliente.id]);

  const polosFiltrados = useMemo(() => {
    const q = normalizarTexto(buscaPolo.trim());
    return (polos ?? []).filter((p) => !q || normalizarTexto(`${p.nome} ${p.cidade ?? ''} ${p.uf ?? ''}`).includes(q));
  }, [polos, buscaPolo]);
  const cursosFiltrados = useMemo(() => {
    const q = normalizarTexto(buscaCurso.trim());
    return (cursos ?? []).filter((c) => !q || normalizarTexto(c.nome).includes(q));
  }, [cursos, buscaCurso]);

  if (erro) return <p role="alert" className="text-sm text-red-300">{erro}</p>;
  if (!catalogo || !params || !salvo) return <Loader2 className="h-5 w-5 animate-spin text-slate-400" />;

  const grupoPolo = catalogo.grupos.find((g) => g.chave === 'polo')!;
  const grupoCursos = catalogo.grupos.find((g) => g.chave === 'cursos')!;
  const poloEscolhido = polos?.find((p) => p.id === params.polo.polo_id) ?? null;
  const cursosEscolhidos = (cursos ?? []).filter((c) => params.cursos.curso_ids.includes(c.id));
  const totalDisciplinas = cursosEscolhidos.reduce((s, c) => s + Number(c.disciplinas), 0);
  const totalAvaliacoes = cursosEscolhidos.reduce((s, c) => s + Number(c.avaliacoes), 0);
  const totalMateriais = cursosEscolhidos.reduce((s, c) => s + Number(c.materiais), 0);
  const totalAulasAva = cursosEscolhidos.reduce((s, c) => s + Number(c.aulas_ava), 0);
  const totalCalendarios = new Set(cursosEscolhidos.map((c) => c.calendario).filter(Boolean)).size;

  const mudar = (novo: ParametrosCarga) => { setParams(novo); setSalvoAgora(false); };
  const alternarCurso = (id: string) => {
    const ids = params.cursos.curso_ids.includes(id) ? params.cursos.curso_ids.filter((c) => c !== id) : [...params.cursos.curso_ids, id];
    mudar({ ...params, cursos: { ...params.cursos, curso_ids: ids } });
  };
  const marcarFiltrados = (marcar: boolean) => {
    const filtrados = new Set(cursosFiltrados.map((c) => c.id));
    const ids = marcar
      ? Array.from(new Set([...params.cursos.curso_ids, ...filtrados]))
      : params.cursos.curso_ids.filter((c) => !filtrados.has(c));
    mudar({ ...params, cursos: { ...params.cursos, curso_ids: ids } });
  };

  const pendencias: string[] = [];
  if (params.polo.ativo && !params.polo.polo_id) pendencias.push('Escolha o polo.');
  if (params.cursos.ativo && params.cursos.curso_ids.length === 0) pendencias.push('Escolha pelo menos um curso.');
  const mudou = JSON.stringify(params) !== JSON.stringify(salvo.parametros);
  const temCargaSalva = salvo.parametros.polo.ativo || salvo.parametros.cursos.ativo;
  const executando = !!job && ['pendente', 'em_andamento'].includes(job.status);

  const executar = async () => {
    setIniciando(true);
    setErroExecucao(null);
    try {
      const novo = await api.post<Job>(`/clientes/${cliente.id}/carga/executar`);
      setJob(null);
      setJobId(novo.id);
      setConfirmando(false);
    } catch (e) {
      setErroExecucao((e as Error).message);
    } finally {
      setIniciando(false);
    }
  };

  const salvar = async () => {
    setSalvando(true);
    setErro(null);
    try {
      const r = await api.put<CargaCliente>(`/clientes/${cliente.id}/carga`, {
        polo: { ativo: params.polo.ativo, polo_id: params.polo.polo_id },
        cursos: { ativo: params.cursos.ativo, curso_ids: params.cursos.curso_ids },
      });
      setSalvo(r);
      setParams(r.parametros);
      setSalvoAgora(true);
    } catch (e) {
      setErro((e as Error).message);
    } finally {
      setSalvando(false);
    }
  };

  return (
    <div className="space-y-5">
      <section className="cartao space-y-2">
        <h2 className="flex items-center gap-2 text-sm font-bold text-white"><Database className="h-4 w-4 text-indigo-400" /> Carga inicial da implantação</h2>
        <p className="text-sm text-slate-400">
          Escolha o que vem da <strong className="text-slate-200">base atual do NEXUS</strong> para o banco novo deste cliente. A carga roda no
          provisionamento, logo depois de criar as tabelas (passo “Carga inicial”). Tabelas relacionadas
          (<Lock className="inline h-3 w-3" />) vão junto obrigatoriamente.
        </p>
        {!catalogo.configurada && (
          <p className="flex items-start gap-2 text-sm text-amber-300">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
            Base atual não configurada no Console: defina <code>CONSOLE_NEXUS_ORIGEM_DSN</code> para listar polos e cursos.
          </p>
        )}
        {erroOrigem && <p role="alert" className="text-sm text-red-300">{erroOrigem}</p>}
        {catalogo.configurada && params.cursos.ativo && !salvo.origem_arquivos_configurada && (
          <p className="flex items-start gap-2 text-sm text-amber-300">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
            Para copiar os arquivos dos materiais, configure <code>CONSOLE_NEXUS_ORIGEM_BLOB_TOKEN</code> (Blob privado da base atual).
            Sem ele, o passo de cópia de arquivos para e pede a configuração.
          </p>
        )}
        {!cliente.api_url && (
          <p className="text-xs text-slate-500">
            Os parâmetros salvos são aplicados no <Link className="underline" to={rotaCliente(cliente.id, 'provisionamento')}>provisionamento</Link>.
          </p>
        )}
        {salvo.execucao && (
          <div className="rounded-lg border border-emerald-500/30 p-3 text-sm">
            <p className="mb-2 flex items-center gap-2 font-semibold text-emerald-300"><CheckCircle2 className="h-4 w-4" />
              {salvo.execucao.tipo === 'provisionamento' ? 'Carga executada na implantação' : `Última carga executada em ${dataHora(salvo.execucao.concluido_em)}`}
            </p>
            <table className="text-xs text-slate-300">
              <thead><tr className="text-slate-500"><th className="pr-6 text-left">Tabela</th><th className="pr-6 text-right">Lidos</th><th className="text-right">Inseridos</th></tr></thead>
              <tbody>
                {Object.entries(salvo.execucao.resultado).map(([t, r]) => (
                  <tr key={t}><td className="pr-6 font-mono">{t}</td><td className="pr-6 text-right">{r.lidos}</td><td className="text-right">{r.inseridos}</td></tr>
                ))}
              </tbody>
            </table>
            {salvo.execucao.arquivos && salvo.execucao.arquivos.total > 0 && (
              <p className={`mt-2 text-xs ${salvo.execucao.arquivos.falhas ? 'text-amber-300' : 'text-slate-300'}`}>
                Arquivos: {salvo.execucao.arquivos.copiados} de {salvo.execucao.arquivos.total} copiado(s)
                {salvo.execucao.arquivos.falhas ? ` · ${salvo.execucao.arquivos.falhas} com falha (veja o registro da tarefa)` : ''}.
              </p>
            )}
          </div>
        )}
      </section>

      <div className="grid gap-5 lg:grid-cols-2">
        {/* ---------------------------------------------------------------- Polo */}
        <section className="cartao space-y-4">
          <div>
            <h3 className="text-sm font-bold text-white">{grupoPolo.titulo}</h3>
            <p className="text-xs text-slate-500">{grupoPolo.descricao}</p>
          </div>
          <TabelasDoGrupo grupo={grupoPolo} ativo={params.polo.ativo}
            aoMudar={(v) => mudar({ ...params, polo: { ...params.polo, ativo: v } })}
            contagens={poloEscolhido ? { polos: '1 polo', escolas: `${poloEscolhido.escolas} escola(s)`, usuarios: `${poloEscolhido.usuarios} usuário(s) + coordenador e secretários`,
              alunos: `${poloEscolhido.alunos} aluno(s), matrícula no padrão do cliente`,
              professores: `${poloEscolhido.professores} professor(es)` } : {}} />
          {params.polo.ativo && (
            <div className="space-y-2">
              <label className="rotulo" htmlFor="busca-polo">Polo da base atual</label>
              <Busca id="busca-polo" valor={buscaPolo} aoMudar={setBuscaPolo} placeholder="Buscar por nome, cidade ou UF" />
              {!polos && catalogo.configurada && !erroOrigem && <Loader2 className="h-4 w-4 animate-spin text-slate-400" />}
              {polos && (
                <ul role="radiogroup" aria-label="Polos" className="max-h-72 space-y-1 overflow-y-auto rounded-lg border border-slate-800 p-1">
                  {polosFiltrados.length === 0 && <li className="p-2 text-xs text-slate-500">Nenhum polo encontrado.</li>}
                  {polosFiltrados.map((p) => (
                    <li key={p.id}>
                      <label className={`flex cursor-pointer items-start gap-2 rounded-md p-2 text-sm hover:bg-slate-800/60 ${params.polo.polo_id === p.id ? 'bg-slate-800' : ''}`}>
                        <input type="radio" name="polo" className="mt-0.5 accent-indigo-500" checked={params.polo.polo_id === p.id}
                          onChange={() => mudar({ ...params, polo: { ...params.polo, polo_id: p.id } })} />
                        <span className="min-w-0">
                          <span className="block truncate text-white">{p.nome}</span>
                          <span className="block text-xs text-slate-500">
                            {[p.cidade, p.uf].filter(Boolean).join('/') || 'sem cidade'} · {p.escolas} escola(s) · {p.usuarios} usuário(s) · {p.alunos} aluno(s) · {p.professores} professor(es)
                            {p.status && p.status !== 'ativo' ? ` · ${p.status}` : ''}
                          </span>
                        </span>
                      </label>
                    </li>
                  ))}
                </ul>
              )}
              {params.polo.polo_id && polos && !poloEscolhido && (
                <p className="text-xs text-amber-300">O polo salvo não existe mais na base atual. Escolha outro.</p>
              )}
            </div>
          )}
        </section>

        {/* ---------------------------------------------------------------- Cursos */}
        <section className="cartao space-y-4">
          <div>
            <h3 className="text-sm font-bold text-white">{grupoCursos.titulo}</h3>
            <p className="text-xs text-slate-500">{grupoCursos.descricao}</p>
          </div>
          <TabelasDoGrupo grupo={grupoCursos} ativo={params.cursos.ativo}
            aoMudar={(v) => mudar({ ...params, cursos: { ...params.cursos, ativo: v } })}
            contagens={cursosEscolhidos.length ? {
              cursos: `${cursosEscolhidos.length} curso(s)`,
              disciplinas: `${totalDisciplinas} disciplina(s)`,
              avaliacoes: `${totalAvaliacoes} avaliação(ões), com questões e alternativas`,
              disciplina_conteudos: `${totalMateriais} material(is)`,
              ava_aulas: `${totalAulasAva} aula(s) no AVA`,
              calendarios_academicos: `${totalCalendarios} calendário(s)`,
            } : {}} />
          {params.cursos.ativo && (
            <div className="space-y-2">
              <label className="rotulo" htmlFor="busca-curso">Cursos da base atual</label>
              <Busca id="busca-curso" valor={buscaCurso} aoMudar={setBuscaCurso} placeholder="Buscar curso" />
              {!cursos && catalogo.configurada && !erroOrigem && <Loader2 className="h-4 w-4 animate-spin text-slate-400" />}
              {cursos && (
                <>
                  <div className="flex gap-3 text-xs">
                    <button type="button" className="text-indigo-300 hover:underline" onClick={() => marcarFiltrados(true)}>Marcar {buscaCurso ? 'filtrados' : 'todos'}</button>
                    <button type="button" className="text-slate-400 hover:underline" onClick={() => marcarFiltrados(false)}>Desmarcar {buscaCurso ? 'filtrados' : 'todos'}</button>
                  </div>
                  <ul aria-label="Cursos" className="max-h-72 space-y-1 overflow-y-auto rounded-lg border border-slate-800 p-1">
                    {cursosFiltrados.length === 0 && <li className="p-2 text-xs text-slate-500">Nenhum curso encontrado.</li>}
                    {cursosFiltrados.map((c) => (
                      <li key={c.id}>
                        <label className={`flex cursor-pointer items-start gap-2 rounded-md p-2 text-sm hover:bg-slate-800/60 ${params.cursos.curso_ids.includes(c.id) ? 'bg-slate-800' : ''}`}>
                          <input type="checkbox" className="mt-0.5 h-4 w-4 accent-indigo-500" checked={params.cursos.curso_ids.includes(c.id)}
                            onChange={() => alternarCurso(c.id)} />
                          <span className="min-w-0">
                            <span className="block truncate text-white">{c.nome}</span>
                            <span className="block text-xs text-slate-500">
                              {c.disciplinas} disciplina(s) · {c.avaliacoes} avaliação(ões) · {c.materiais} material(is) · {c.aulas_ava} aula(s) no AVA{c.modalidade ? ` · ${c.modalidade}` : ''}{c.calendario ? ` · calendário ${c.calendario}` : ''}
                              {c.status && c.status !== 'ativo' ? ` · ${c.status}` : ''}
                            </span>
                          </span>
                        </label>
                      </li>
                    ))}
                  </ul>
                </>
              )}
            </div>
          )}
        </section>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <button type="button" className="botao" onClick={() => void salvar()} disabled={salvando || !mudou || pendencias.length > 0}>
          {salvando ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />} Salvar parâmetros
        </button>
        {pendencias.map((p) => <span key={p} className="text-sm text-amber-300">{p}</span>)}
        {salvoAgora && !mudou && <span role="status" className="text-sm text-emerald-300">Parâmetros salvos.</span>}
        {salvo.atualizado_em && (
          <span className="text-xs text-slate-500">Última alteração: {dataHora(salvo.atualizado_em)}{salvo.atualizado_por_nome ? ` por ${salvo.atualizado_por_nome}` : ''}</span>
        )}
      </div>

      {cliente.api_url && (
        <section className="cartao space-y-3">
          <h3 className="flex items-center gap-2 text-sm font-bold text-white"><Play className="h-4 w-4 text-indigo-400" /> Executar a carga agora</h3>
          <p className="text-sm text-slate-400">
            Copia agora, para o banco da instalação de <strong className="text-slate-200">{cliente.nome}</strong>, o que está salvo acima.
            Registros que já existem lá são ignorados; dá para repetir sem duplicar.
          </p>
          {salvo.impedimento_execucao ? (
            <p className="flex items-start gap-2 text-sm text-amber-300"><AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" /> {salvo.impedimento_execucao}</p>
          ) : !temCargaSalva ? (
            <p className="text-sm text-amber-300">Marque e salve o polo e/ou os cursos antes de executar.</p>
          ) : mudou ? (
            <p className="text-sm text-amber-300">Há alterações não salvas: salve os parâmetros antes de executar.</p>
          ) : null}
          {confirmando ? (
            <div className="space-y-2 rounded-lg border border-amber-500/40 bg-amber-500/10 p-3 text-sm text-amber-100">
              <p>
                Confirma a gravação no banco da instalação em produção?
                {salvo.parametros.polo.ativo && ' Polo com escolas, usuários, perfis, alunos (matrículas renumeradas no padrão do cliente, com as notas do legado) e professores.'}
                {salvo.parametros.cursos.ativo && ` ${salvo.parametros.cursos.curso_ids.length} curso(s) com disciplinas, avaliações, conteúdos do AVA e calendários (os arquivos dos materiais e anexos também são copiados).`}
              </p>
              <div className="flex gap-2">
                <button type="button" className="botao" onClick={() => void executar()} disabled={iniciando}>
                  {iniciando ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />} Confirmar e executar
                </button>
                <button type="button" className="botao-secundario" onClick={() => setConfirmando(false)} disabled={iniciando}>Cancelar</button>
              </div>
            </div>
          ) : (
            <button type="button" className="botao" onClick={() => { setConfirmando(true); setErroExecucao(null); }}
              disabled={!!salvo.impedimento_execucao || !temCargaSalva || mudou || executando}>
              {executando ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />} {executando ? 'Carga em execução…' : 'Executar carga agora'}
            </button>
          )}
          {erroExecucao && <p role="alert" className="text-sm text-red-300">{erroExecucao}</p>}
        </section>
      )}

      {jobId && job && (
        <div className="space-y-2">
          {!executando && (
            <div className="flex justify-end">
              <button type="button" className="botao-secundario !px-3 !py-1.5" onClick={() => { setJobId(null); setJob(null); }}>
                <X className="h-4 w-4" /> Fechar acompanhamento
              </button>
            </div>
          )}
          <ProgressoJob job={job} aoAtualizar={setJob} />
        </div>
      )}
    </div>
  );
};
