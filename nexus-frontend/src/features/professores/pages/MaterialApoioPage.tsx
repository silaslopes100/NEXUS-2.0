import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  AlertCircle,
  BookOpen,
  Filter,
  GraduationCap,
  Layers,
  Loader2,
  PlayCircle,
  RefreshCw,
  Search,
  X,
} from 'lucide-react';
import { DisciplinaApoio, materialApoioApi, MaterialApoioResposta } from '@/features/ava/alunoApi';
import { apiErrorMessage } from '@/features/professores/api';

/** Material de Apoio: o professor consulta (sem editar) o conteúdo do AVA já cadastrado para montar o kit de aula. */
export const MaterialApoioPage: React.FC = () => {
  const [dados, setDados] = useState<MaterialApoioResposta | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [erro, setErro] = useState('');
  const [searchParams, setSearchParams] = useSearchParams();
  const filtroCurso = searchParams.get('curso') ?? '';
  const filtroDisciplina = searchParams.get('disciplina') ?? '';
  const busca = searchParams.get('q') ?? '';
  const soComConteudo = searchParams.get('com_conteudo') !== '0';

  const carregar = useCallback(async () => {
    setIsLoading(true);
    setErro('');
    try {
      setDados(await materialApoioApi.disciplinas());
    } catch (error) {
      setErro(apiErrorMessage(error, 'Não foi possível carregar o material de apoio.'));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void carregar();
  }, [carregar]);

  const alterarFiltro = (chave: string, valor: string) =>
    setSearchParams(
      (atual) => {
        const proximo = new URLSearchParams(atual);
        if (valor) proximo.set(chave, valor);
        else proximo.delete(chave);
        if (chave === 'curso') proximo.delete('disciplina');
        return proximo;
      },
      { replace: true },
    );

  const disciplinas = dados?.disciplinas ?? [];

  const cursos = useMemo(() => {
    const mapa = new Map<string, string>();
    disciplinas.forEach((d) => d.curso_id && mapa.set(d.curso_id, d.curso_nome || 'Curso sem nome'));
    return Array.from(mapa, ([id, nome]) => ({ id, nome })).sort((a, b) => a.nome.localeCompare(b.nome, 'pt-BR'));
  }, [disciplinas]);

  const opcoesDisciplina = useMemo(
    () => disciplinas.filter((d) => !filtroCurso || d.curso_id === filtroCurso),
    [disciplinas, filtroCurso],
  );

  const filtradas = useMemo(() => {
    const termo = busca.trim().toLocaleLowerCase('pt-BR');
    return opcoesDisciplina
      .filter((d) => !filtroDisciplina || d.id === filtroDisciplina)
      .filter((d) => !soComConteudo || d.tem_ava)
      .filter(
        (d) =>
          !termo ||
          d.nome.toLocaleLowerCase('pt-BR').includes(termo) ||
          (d.curso_nome ?? '').toLocaleLowerCase('pt-BR').includes(termo),
      );
  }, [opcoesDisciplina, filtroDisciplina, soComConteudo, busca]);

  const temFiltro = Boolean(filtroCurso || filtroDisciplina || busca || !soComConteudo);
  const todasDisciplinas = dados?.tipo_professor === 'ead' || dados?.tipo_professor === 'admin';

  return (
    <div className="max-w-7xl space-y-6">
      <header className="glass flex flex-col gap-4 rounded-2xl border border-slate-800 bg-gradient-to-r from-slate-900 via-slate-900/90 to-blue-950/40 p-6 shadow-xl sm:flex-row sm:items-center sm:justify-between sm:p-8">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight text-white sm:text-3xl">Material de Apoio</h1>
          <p className="mt-1 max-w-xl text-sm text-slate-400">
            Conteúdo do AVA já cadastrado para {todasDisciplinas ? 'as disciplinas' : 'suas disciplinas'}. Use como base
            para montar o seu kit de aula. Somente leitura.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void carregar()}
          disabled={isLoading}
          className="self-start rounded-xl border border-slate-700 bg-slate-800 p-2 text-slate-300 transition-colors hover:bg-slate-700 disabled:opacity-50 sm:self-auto"
          aria-label="Atualizar"
          title="Atualizar"
        >
          <RefreshCw className={`h-4 w-4 ${isLoading ? 'animate-spin' : ''}`} />
        </button>
      </header>

      {erro && (
        <div
          role="alert"
          className="flex items-center justify-between gap-3 rounded-xl border border-red-500/30 bg-red-500/10 p-4 text-sm text-red-200"
        >
          <div className="flex items-center gap-2">
            <AlertCircle className="h-5 w-5 shrink-0 text-red-400" />
            <span>{erro}</span>
          </div>
          <button
            type="button"
            onClick={() => void carregar()}
            className="rounded-lg px-3 py-1.5 font-semibold text-red-100 hover:bg-red-500/15"
          >
            Tentar novamente
          </button>
        </div>
      )}

      {!isLoading && !erro && disciplinas.length > 0 && (
        <section
          aria-label="Filtros"
          className="glass grid gap-3 rounded-2xl border border-slate-800 bg-slate-900/80 p-4 md:grid-cols-[auto_1fr_1fr_1fr_auto] md:items-end"
        >
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-300 md:pb-2">
            <Filter className="h-4 w-4 text-nexus-yellow" />
            Filtros
          </div>
          <label className="flex flex-col gap-1 text-xs text-slate-400">
            Curso
            <select
              value={filtroCurso}
              onChange={(e) => alterarFiltro('curso', e.target.value)}
              className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-200 focus:border-nexus-yellow focus:outline-none"
            >
              <option value="">Todos os cursos</option>
              {cursos.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.nome}
                </option>
              ))}
            </select>
          </label>
          <label className="flex flex-col gap-1 text-xs text-slate-400">
            Disciplina
            <select
              value={filtroDisciplina}
              onChange={(e) => alterarFiltro('disciplina', e.target.value)}
              className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-200 focus:border-nexus-yellow focus:outline-none"
            >
              <option value="">Todas as disciplinas</option>
              {opcoesDisciplina.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.nome}
                </option>
              ))}
            </select>
          </label>
          <label className="flex flex-col gap-1 text-xs text-slate-400">
            Buscar
            <span className="relative">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
              <input
                value={busca}
                onChange={(e) => alterarFiltro('q', e.target.value)}
                placeholder="Nome da disciplina ou curso"
                className="w-full rounded-xl border border-slate-700 bg-slate-950 py-2 pl-9 pr-3 text-sm text-slate-200 focus:border-nexus-yellow focus:outline-none"
              />
            </span>
          </label>
          <div className="flex flex-wrap items-center gap-3 md:pb-2">
            <label className="flex items-center gap-2 text-xs text-slate-300">
              <input
                type="checkbox"
                checked={soComConteudo}
                onChange={(e) => alterarFiltro('com_conteudo', e.target.checked ? '' : '0')}
                className="accent-nexus-yellow"
              />
              Só com conteúdo
            </label>
            {temFiltro && (
              <button
                type="button"
                onClick={() => setSearchParams({}, { replace: true })}
                className="inline-flex items-center gap-1 rounded-xl border border-slate-700 px-3 py-1.5 text-xs text-slate-300 hover:bg-slate-800"
              >
                <X className="h-3.5 w-3.5" />
                Limpar
              </button>
            )}
          </div>
        </section>
      )}

      <section aria-label="Disciplinas com material de apoio">
        {isLoading ? (
          <div className="glass rounded-2xl border border-slate-800 bg-slate-900/80 py-16 text-center text-sm text-slate-400">
            <Loader2 className="mx-auto mb-3 h-6 w-6 animate-spin text-nexus-yellow" />
            Carregando material de apoio...
          </div>
        ) : erro ? null : disciplinas.length === 0 ? (
          <div className="glass rounded-2xl border border-slate-800 bg-slate-900/80 px-6 py-16 text-center">
            <BookOpen className="mx-auto mb-3 h-8 w-8 text-slate-500" />
            <h2 className="font-semibold text-white">Nenhuma disciplina vinculada</h2>
            <p className="mt-1 text-sm text-slate-400">
              Quando suas disciplinas forem vinculadas, o conteúdo do AVA aparecerá aqui.
            </p>
          </div>
        ) : filtradas.length === 0 ? (
          <div className="glass rounded-2xl border border-slate-800 bg-slate-900/80 px-6 py-16 text-center">
            <Filter className="mx-auto mb-3 h-8 w-8 text-slate-500" />
            <h2 className="font-semibold text-white">Nenhuma disciplina para os filtros</h2>
          </div>
        ) : (
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {filtradas.map((d) => (
              <CardDisciplina key={d.id} disciplina={d} />
            ))}
          </div>
        )}
      </section>
    </div>
  );
};

const CardDisciplina: React.FC<{ disciplina: DisciplinaApoio }> = ({ disciplina: d }) => (
  <article className="glass flex flex-col overflow-hidden rounded-2xl border border-slate-800 bg-slate-900/80 shadow-md">
    <div className="relative h-28 bg-gradient-to-br from-slate-800 to-blue-950/60">
      {d.capa_url && <img src={d.capa_url} alt="" className="h-full w-full object-cover opacity-80" />}
      {d.vinculada && (
        <span className="absolute left-3 top-3 rounded-full bg-emerald-500/90 px-2 py-0.5 text-[10px] font-bold uppercase text-white">
          Minha disciplina
        </span>
      )}
    </div>
    <div className="flex flex-1 flex-col gap-2 p-4">
      <h2 className="font-bold text-white">{d.nome}</h2>
      {d.curso_nome && (
        <p className="flex items-center gap-1 text-xs text-slate-400">
          <GraduationCap className="h-3.5 w-3.5" />
          {d.curso_nome}
          {d.semestre ? ` · ${d.semestre}º semestre` : ''}
        </p>
      )}
      <p className="flex items-center gap-1 text-xs text-slate-400">
        <Layers className="h-3.5 w-3.5" />
        {d.tem_ava ? `${d.total_capitulos} módulo(s) · ${d.total_aulas} aula(s)` : 'AVA ainda não cadastrado'}
      </p>
      <div className="mt-auto pt-2">
        {d.tem_ava ? (
          <Link
            to={`/professor/material-apoio/disciplinas/${d.id}`}
            className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-nexus-yellow px-3 py-2 text-sm font-bold text-slate-900 hover:brightness-110"
          >
            <PlayCircle className="h-4 w-4" />
            Abrir material
          </Link>
        ) : (
          <span className="inline-flex w-full cursor-not-allowed items-center justify-center rounded-xl border border-slate-700 px-3 py-2 text-sm text-slate-500">
            Sem conteúdo publicado
          </span>
        )}
      </div>
    </div>
  </article>
);
