import React, { useEffect, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { AlertCircle, ArrowLeft, Edit2, Loader2, Search } from 'lucide-react';
import { aulasApi, DisciplinaAulasResumo } from '@/features/aulas/api';
import { avaliacoesApi, AvaliacaoResumo } from '@/features/avaliacoes/api';
import {
  cursosApi,
  cursosApiErrorMessage,
  Disciplina,
  ProfessorVinculadoDisciplina,
} from '@/features/cursos/api';
import { AdminNotaListResponse, mensagemErroNotas, notasHistoricoApi } from '@/features/notas_historico/api';
import { formatarData } from '@/features/turmas/api';

type Aba = 'dados' | 'professores' | 'notas';

const BASE = '/admin/disciplinas';
const POR_PAGINA = 30; // fixo na API

const formatBRL = (valor: number) =>
  new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' }).format(valor);

const ORIGEM_NOTA: Record<string, string> = { ava: 'AVA', prova: 'Prova', manual: 'Manual', legado: 'Legado' };

const Dado: React.FC<{ label: string; children: React.ReactNode }> = ({ label, children }) => (
  <div className="min-w-0 rounded-xl border border-slate-800 bg-slate-950/60 p-3">
    <p className="text-[10px] uppercase tracking-wider text-slate-500">{label}</p>
    <div className="mt-1 break-words text-sm font-semibold text-white">{children}</div>
  </div>
);

const Erro: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <p role="alert" className="rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-sm text-red-200">{children}</p>
);

const NotasDisciplina: React.FC<{ disciplinaId: string }> = ({ disciplinaId }) => {
  const [busca, setBusca] = useState('');
  const [filtro, setFiltro] = useState({ q: '', offset: 0 });
  const [pagina, setPagina] = useState<AdminNotaListResponse | null>(null);
  const [carregando, setCarregando] = useState(true);
  const [erro, setErro] = useState('');

  useEffect(() => {
    let ativo = true;
    setCarregando(true);
    setErro('');
    notasHistoricoApi
      .listarNotasAdmin({ disciplina_id: disciplinaId, q: filtro.q || undefined, offset: filtro.offset })
      .then((p) => ativo && setPagina(p))
      .catch((e) => ativo && setErro(mensagemErroNotas(e, 'Não foi possível carregar as notas.')))
      .finally(() => ativo && setCarregando(false));
    return () => {
      ativo = false;
    };
  }, [disciplinaId, filtro]);

  const total = pagina?.total ?? 0;

  return (
    <>
      <form
        className="flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          setFiltro({ q: busca.trim(), offset: 0 });
        }}
      >
        <input
          aria-label="Buscar aluno"
          maxLength={100}
          placeholder="Nome, e-mail, matrícula ou CPF do aluno"
          value={busca}
          onChange={(e) => setBusca(e.target.value)}
          className="w-full max-w-md rounded-xl border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-white outline-none placeholder:text-slate-500 focus:border-blue-500"
        />
        <button type="submit" className="flex items-center gap-1.5 rounded-xl border border-slate-700 px-4 text-sm font-semibold text-slate-300 hover:bg-slate-800">
          <Search className="h-4 w-4" /> Buscar
        </button>
      </form>
      {erro && <Erro>{erro}</Erro>}
      {!erro && (
        <div className="glass overflow-x-auto rounded-2xl border border-slate-800 bg-slate-900/80">
          <table aria-busy={carregando} className={`w-full min-w-[640px] text-left text-sm ${carregando ? 'opacity-60' : ''}`}>
            <thead className="border-b border-slate-800 text-xs uppercase text-slate-500">
              <tr>
                <th className="p-4">Aluno</th>
                <th className="p-4">Matrícula</th>
                <th className="p-4 text-right">Nota</th>
                <th className="p-4">Origem</th>
                <th className="p-4">Lançada em</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800 text-slate-300">
              {pagina?.items.map((n) => (
                <tr key={n.id}>
                  <td className="p-4">
                    <p className="font-semibold text-white">{n.aluno_nome || '—'}</p>
                    <p className="break-all text-xs text-slate-500">{n.aluno_email}</p>
                  </td>
                  <td className="whitespace-nowrap p-4 font-mono text-xs text-slate-400">{n.aluno_matricula || '—'}</td>
                  <td className={`p-4 text-right font-bold tabular-nums ${n.valor >= 6 ? 'text-emerald-300' : 'text-red-300'}`}>
                    {n.valor.toLocaleString('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 2 })}
                  </td>
                  <td className="p-4">{ORIGEM_NOTA[n.origem] ?? n.origem}</td>
                  <td className="p-4 tabular-nums">
                    {n.lancado_em ? new Date(n.lancado_em).toLocaleDateString('pt-BR') : 'Sem data'}
                  </td>
                </tr>
              ))}
              {total === 0 && (
                <tr>
                  <td colSpan={5} className="p-10 text-center text-slate-500">
                    {carregando ? 'Carregando notas…' : filtro.q ? 'Nenhuma nota para esta busca.' : 'Nenhuma nota nesta disciplina.'}
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}
      {!erro && total > 0 && (
        <nav aria-label="Páginas de notas" className="flex items-center justify-between gap-3 text-xs text-slate-400">
          <span>
            {filtro.offset + 1}–{Math.min(filtro.offset + POR_PAGINA, total)} de {total.toLocaleString('pt-BR')} nota(s)
          </span>
          <span className="flex gap-2">
            <button type="button" disabled={carregando || filtro.offset === 0}
              onClick={() => setFiltro({ ...filtro, offset: filtro.offset - POR_PAGINA })}
              className="rounded-lg border border-slate-700 px-3 py-1.5 font-semibold text-slate-300 hover:bg-slate-800 disabled:opacity-40">
              Anterior
            </button>
            <button type="button" disabled={carregando || filtro.offset + POR_PAGINA >= total}
              onClick={() => setFiltro({ ...filtro, offset: filtro.offset + POR_PAGINA })}
              className="rounded-lg border border-slate-700 px-3 py-1.5 font-semibold text-slate-300 hover:bg-slate-800 disabled:opacity-40">
              Próxima
            </button>
          </span>
        </nav>
      )}
    </>
  );
};

export const DisciplinaDetalhePage: React.FC = () => {
  const { disciplinaId = '' } = useParams<{ disciplinaId: string }>();
  const [params, setParams] = useSearchParams();
  const [disciplina, setDisciplina] = useState<Disciplina | null>(null);
  const [cursoNome, setCursoNome] = useState('');
  const [professores, setProfessores] = useState<ProfessorVinculadoDisciplina[] | null>(null);
  // undefined: ainda carregando ou a consulta falhou; null: não existe.
  const [avaliacao, setAvaliacao] = useState<AvaliacaoResumo | null>();
  const [aulas, setAulas] = useState<DisciplinaAulasResumo | null>();
  const [erro, setErro] = useState('');
  const [erroProfessores, setErroProfessores] = useState('');

  useEffect(() => {
    let ativo = true;
    setDisciplina(null);
    setProfessores(null);
    setErro('');
    setErroProfessores('');
    // A API não tem consulta de uma disciplina só; a lista é pequena e é a mesma da tela anterior.
    Promise.all([cursosApi.listarDisciplinas(), cursosApi.listar()])
      .then(([disciplinas, cursos]) => {
        if (!ativo) return;
        const achada = disciplinas.find((d) => d.id === disciplinaId);
        if (!achada) {
          setErro('Disciplina não encontrada.');
          return;
        }
        setCursoNome(cursos.find((c) => c.id === achada.curso_id)?.nome ?? '');
        setDisciplina(achada);
      })
      .catch((e) => ativo && setErro(cursosApiErrorMessage(e, 'Não foi possível carregar a disciplina.')));
    cursosApi
      .listarProfessoresDisciplina(disciplinaId)
      .then((p) => ativo && setProfessores(p))
      .catch((e) => ativo && setErroProfessores(cursosApiErrorMessage(e, 'Não foi possível carregar os professores vinculados.')));
    // Complementares: não bloqueiam a tela se falharem.
    avaliacoesApi
      .listar()
      .then((itens) => ativo && setAvaliacao(itens.find((a) => a.disciplina_id === disciplinaId) ?? null))
      .catch(() => undefined);
    aulasApi
      .resumoDisciplinas()
      .then((itens) => ativo && setAulas(itens.find((a) => a.disciplina_id === disciplinaId) ?? null))
      .catch(() => undefined);
    return () => {
      ativo = false;
    };
  }, [disciplinaId]);

  const abas: { id: Aba; rotulo: string }[] = [
    { id: 'dados', rotulo: 'Dados' },
    { id: 'professores', rotulo: professores ? `Professores (${professores.length})` : 'Professores' },
    { id: 'notas', rotulo: 'Notas' },
  ];
  const aba: Aba = abas.find((a) => a.id === params.get('aba'))?.id ?? 'dados';
  const trocarAba = (nova: Aba) => setParams(nova === 'dados' ? {} : { aba: nova }, { replace: true });

  if (erro) {
    return (
      <div className="mx-auto max-w-xl space-y-4 py-16 text-center">
        <AlertCircle className="mx-auto h-10 w-10 text-red-400" />
        <p role="alert" className="text-sm text-slate-300">{erro}</p>
        <Link to={BASE} className="text-sm font-semibold text-blue-400">Voltar para as disciplinas</Link>
      </div>
    );
  }
  if (!disciplina) {
    return <div className="flex justify-center py-24"><Loader2 className="h-8 w-8 animate-spin text-nexus-yellow" /></div>;
  }

  const ativa = disciplina.ativo !== false;

  return (
    <div className="space-y-6">
      <header className="glass space-y-4 rounded-2xl border border-slate-800 bg-slate-900/80 p-5 sm:p-6">
        <Link to={BASE} className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-400 hover:text-nexus-yellow">
          <ArrowLeft className="h-3.5 w-3.5" /> Voltar para as disciplinas
        </Link>
        <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
          <div className="min-w-0">
            <p className="text-xs text-slate-400">
              {disciplina.curso_id ? (
                <Link to={`/admin/cursos/${disciplina.curso_id}`} className="hover:text-nexus-yellow">{cursoNome || 'Ver curso'}</Link>
              ) : 'Sem curso'}
              {' · '}
<<<<<<< HEAD
              {disciplina.semestre == null ? 'Sem semestre' : `Semestre ${disciplina.semestre}`}
=======
              {disciplina.semestre == null ? 'Sem módulo' : `Módulo ${disciplina.semestre}`}
>>>>>>> 97711bcc462b9e0555865c4212ec66354f2d7cc8
            </p>
            <h1 className="mt-1 break-words text-2xl font-extrabold text-white">{disciplina.nome}</h1>
            <span className={`mt-2 inline-flex rounded-full border px-2 py-0.5 text-[11px] font-semibold ${
              ativa ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-200' : 'border-slate-600 bg-slate-800 text-slate-300'
            }`}>
              {ativa ? 'Ativa' : 'Inativa'}
            </span>
          </div>
          <Link to={BASE} state={{ editarId: disciplina.id }}
            className="flex items-center gap-1.5 self-start rounded-xl bg-nexus-yellow px-4 py-2 text-xs font-bold text-ink hover:bg-nexus-yellow-hover">
            <Edit2 className="h-3.5 w-3.5" /> Editar disciplina
          </Link>
        </div>
      </header>

      <div role="tablist" aria-label="Seções da disciplina" className="-mx-1 flex gap-1 overflow-x-auto border-b border-slate-800 px-1">
        {abas.map((a) => (
          <button
            key={a.id}
            type="button"
            role="tab"
            id={`aba-disciplina-${a.id}`}
            aria-selected={aba === a.id}
            aria-controls={`painel-disciplina-${a.id}`}
            onClick={() => trocarAba(a.id)}
            className={`-mb-px whitespace-nowrap border-b-2 px-4 py-2.5 text-xs font-bold transition-colors ${
              aba === a.id ? 'border-nexus-yellow text-white' : 'border-transparent text-slate-400 hover:text-slate-200'
            }`}
          >
            {a.rotulo}
          </button>
        ))}
      </div>

      <div role="tabpanel" id={`painel-disciplina-${aba}`} aria-labelledby={`aba-disciplina-${aba}`} className="space-y-4">
        {aba === 'dados' && (
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Dado label="Carga horária">{disciplina.carga_horaria == null ? '—' : `${disciplina.carga_horaria} h`}</Dado>
            <Dado label="Aulas previstas">{disciplina.qtd_aulas_prevista ?? '—'}</Dado>
            <Dado label="Aulas registradas">
              {aulas === undefined ? '—' : aulas === null ? 'Nenhuma' : (
                <Link to={`/admin/aulas?disciplina=${disciplina.id}`} className="text-blue-300 hover:text-blue-200">
                  {aulas.total_aulas} (última em {formatarData(aulas.ultima_aula)})
                </Link>
              )}
            </Dado>
            <Dado label="Avaliação">
              {avaliacao === undefined ? '—' : avaliacao === null ? 'Não cadastrada'
                : `${avaliacao.ativo ? 'Ativa' : 'Rascunho'} · ${avaliacao.total_questoes} questão(ões)`}
            </Dado>
            <Dado label="Tipo"><span className="capitalize">{disciplina.tipo || '—'}</span></Dado>
            <Dado label="Extra-grade">{disciplina.eh_extra_grade ? 'Sim' : 'Não'}</Dado>
            <Dado label="Ordem">{disciplina.ordem}</Dado>
            <Dado label="Prazo EAD">{disciplina.ead_prazo_dias == null ? 'Padrão do calendário' : `${disciplina.ead_prazo_dias} dias`}</Dado>
            <Dado label="Preço (livro + licença)">{disciplina.preco == null ? 'Não está à venda' : formatBRL(Number(disciplina.preco))}</Dado>
            <Dado label="SKU"><span className="break-all font-mono text-xs">{disciplina.sku || '—'}</span></Dado>
            <Dado label="Peso do livro">{disciplina.peso_livro_g == null ? '—' : `${disciplina.peso_livro_g} g`}</Dado>
            <Dado label="Conteúdo do AVA">
              <Link to={`/admin/ava/disciplinas/${disciplina.id}`} className="text-blue-300 hover:text-blue-200">Abrir editor</Link>
            </Dado>
          </div>
        )}

        {aba === 'professores' && (erroProfessores ? <Erro>{erroProfessores}</Erro> : (
          <div className="glass overflow-x-auto rounded-2xl border border-slate-800 bg-slate-900/80">
            <table className="w-full min-w-[640px] text-left text-sm">
              <thead className="border-b border-slate-800 text-xs uppercase text-slate-500">
                <tr>
                  <th className="p-4">Professor</th>
                  <th className="p-4">Polo</th>
                  <th className="p-4">Escola</th>
                  <th className="p-4 text-right">Valor hora/aula</th>
                  <th className="p-4 text-right">Aulas</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800 text-slate-300">
                {professores?.map((p) => (
                  <tr key={p.professor_id}>
                    <td className="p-4">
                      <p className="font-semibold text-white">{p.nome}</p>
                      <p className="break-all text-xs text-slate-500">{p.email || 'E-mail não informado'}</p>
                    </td>
                    <td className="p-4">{p.polo_nome || 'Não vinculado'}</td>
                    <td className="p-4">{p.escola_nome || 'Não vinculada'}</td>
                    <td className="p-4 text-right tabular-nums">{p.valor_hora_aula == null ? 'Não informado' : formatBRL(p.valor_hora_aula)}</td>
                    <td className="p-4 text-right tabular-nums">{p.quantidade_aulas}</td>
                  </tr>
                ))}
                {!professores?.length && (
                  <tr>
                    <td colSpan={5} className="p-10 text-center text-slate-500">
                      {professores ? 'Nenhum professor vinculado a esta disciplina.' : 'Carregando professores…'}
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        ))}

        {aba === 'notas' && <NotasDisciplina key={disciplina.id} disciplinaId={disciplina.id} />}
      </div>
    </div>
  );
};
