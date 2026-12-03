import React, { useEffect, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import {
  AlertCircle,
  BookOpen,
  CalendarDays,
  CheckCircle2,
  Loader2,
  Pencil,
  Plus,
  Search,
  Trash2,
  X,
} from 'lucide-react';
import { Curso, cursosApi, cursosApiErrorMessage, ROTULO_NIVEL } from '@/features/cursos/api';
import { CursoFormModal } from '@/features/cursos/components/CursoFormModal';
import { useAuthStore } from '@/stores/authStore';

const nivelLabel = ROTULO_NIVEL;

const inputClass =
  'w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2.5 text-sm text-white outline-none placeholder:text-slate-500 focus:border-blue-500';
const PAGE_SIZE = 10;

export const CursosPage: React.FC = () => {
  const { perfil } = useAuthStore();
  const isAdmin = perfil?.nome?.toLowerCase() === 'admin';
  const { pathname } = useLocation();
  const [cursos, setCursos] = useState<Curso[]>([]);
  const [totalCursos, setTotalCursos] = useState(0);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [buscaAplicada, setBuscaAplicada] = useState('');
  const [offset, setOffset] = useState(0);
  const [isFormOpen, setIsFormOpen] = useState(false);
  const [editing, setEditing] = useState<Curso | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const [feedback, setFeedback] = useState<{ type: 'success' | 'error'; message: string } | null>(
    null
  );

  useEffect(() => {
    const busca = search.trim();
    if (busca === buscaAplicada) return;
    const timeout = window.setTimeout(() => {
      setOffset(0);
      setBuscaAplicada(busca);
    }, 300);
    return () => window.clearTimeout(timeout);
  }, [buscaAplicada, search]);

  useEffect(() => {
    let active = true;
    setIsLoading(true);
    setError('');
    cursosApi
      .listarPaginado({ q: buscaAplicada || undefined, limit: PAGE_SIZE, offset })
      .then((page) => {
        if (active) {
          setCursos(page.items);
          setTotalCursos(page.total);
        }
      })
      .catch((err: unknown) => {
        if (active) setError(cursosApiErrorMessage(err, 'Não foi possível carregar os cursos.'));
      })
      .finally(() => {
        if (active) setIsLoading(false);
      });
    return () => {
      active = false;
    };
  }, [buscaAplicada, offset, reloadKey]);

  const abrirCadastro = () => {
    setEditing(null);
    setFeedback(null);
    setIsFormOpen(true);
  };

  const abrirEdicao = (curso: Curso) => {
    setEditing(curso);
    setFeedback(null);
    setIsFormOpen(true);
  };

  const aoSalvar = (curso: Curso, qtdDisciplinas: number) => {
    setIsFormOpen(false);
    if (editing) {
      setReloadKey((current) => current + 1);
      setFeedback({ type: 'success', message: 'Curso atualizado com sucesso.' });
      return;
    }
    setSearch(curso.nome);
    setBuscaAplicada(curso.nome);
    setOffset(0);
    setReloadKey((current) => current + 1);
    setFeedback({
      type: 'success',
      message:
        qtdDisciplinas > 0
          ? `Curso cadastrado com ${qtdDisciplinas} disciplina(s) vinculada(s).`
          : 'Curso cadastrado com sucesso.',
    });
  };

  const excluirCurso = async (curso: Curso) => {
    if (!window.confirm(`Deseja excluir o curso "${curso.nome}"?`)) return;
    setDeletingId(curso.id);
    setFeedback(null);
    try {
      await cursosApi.excluir(curso.id);
      if (cursos.length === 1 && offset > 0) {
        setOffset((current) => Math.max(0, current - PAGE_SIZE));
      } else {
        setReloadKey((current) => current + 1);
      }
      setFeedback({ type: 'success', message: 'Curso excluído com sucesso.' });
    } catch (err) {
      setFeedback({
        type: 'error',
        message: cursosApiErrorMessage(
          err,
          'Não foi possível excluir o curso. Verifique se há vínculos acadêmicos.'
        ),
      });
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <header className="glass flex flex-col justify-between gap-4 rounded-2xl border border-slate-800 bg-gradient-to-r from-slate-900 to-blue-950/30 p-6 shadow-xl sm:flex-row sm:items-center sm:p-8">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight text-white sm:text-3xl">Cursos</h1>
          <p className="mt-1 text-sm text-slate-400">
            Consulte os cursos, seus níveis acadêmicos, disciplinas e turmas vinculadas.
          </p>
        </div>
        {isAdmin && (
          <button
            type="button"
            disabled={isLoading}
            onClick={abrirCadastro}
            className="inline-flex shrink-0 items-center justify-center gap-2 rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-on-accent hover:bg-blue-500 disabled:cursor-not-allowed disabled:opacity-60"
          >
            <Plus size={17} />
            Cadastrar curso
          </button>
        )}
      </header>

      {feedback && (
        <div
          role={feedback.type === 'error' ? 'alert' : 'status'}
          className={`flex items-center justify-between gap-3 rounded-xl border p-3 text-sm ${
            feedback.type === 'success'
              ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-200'
              : 'border-red-500/30 bg-red-500/10 text-red-200'
          }`}
        >
          <span className="flex items-center gap-2">
            {feedback.type === 'success' ? <CheckCircle2 size={17} /> : <AlertCircle size={17} />}
            {feedback.message}
          </span>
          <button type="button" aria-label="Fechar mensagem" onClick={() => setFeedback(null)}>
            <X size={16} />
          </button>
        </div>
      )}

      <section className="glass overflow-hidden rounded-2xl border border-slate-800 bg-slate-900/80">
        <div className="flex flex-col gap-3 border-b border-slate-800 p-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
              <h2 className="font-bold text-white">Lista de cursos</h2>
              <p className="text-xs text-slate-500">{totalCursos} cursos</p>
          </div>
          <div className="relative w-full sm:max-w-sm">
            <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
            <input
              aria-label="Buscar curso"
              className={inputClass}
              placeholder="Buscar por nome ou descrição"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
            />
          </div>
        </div>

        {error && (
          <div role="alert" className="m-4 rounded-xl border border-red-500/30 bg-red-500/10 p-4 text-sm text-red-200">
            {error}
          </div>
        )}

        {isLoading ? (
          <div className="flex justify-center py-16 text-blue-400">
            <Loader2 className="animate-spin" />
          </div>
        ) : !error ? (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[760px] text-left text-sm">
              <thead className="border-b border-slate-800 text-xs uppercase text-slate-500">
                <tr>
                  <th className="p-4">Nome</th>
                  <th className="p-4">Descrição</th>
                  <th className="p-4">Nível Acadêmico</th>
                  <th className="p-4 text-center">Disciplinas</th>
                  <th className="p-4 text-center">Turmas</th>
                  {isAdmin && <th className="p-4 text-right">Ações</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {cursos.map((curso) => (
                  <tr key={curso.id} className="text-slate-300 hover:bg-slate-800/40">
                    <td className="p-4">
                      <Link to={`${pathname}/${curso.id}`} className="font-semibold text-white hover:text-nexus-yellow">
                        {curso.nome}
                      </Link>
                    </td>
                    <td className="max-w-sm p-4 text-slate-400">
                      <span className="line-clamp-2">{curso.descricao || '—'}</span>
                    </td>
                    <td className="p-4">
                      {curso.nivel_academico ? nivelLabel[curso.nivel_academico] : 'Não informado'}
                    </td>
                    <td className="p-4 text-center">
                      <Link
                        to={`${pathname}/${curso.id}?aba=disciplinas`}
                        className="inline-flex items-center gap-2 rounded-lg border border-blue-500/30 bg-blue-500/10 px-3 py-1.5 text-xs font-semibold text-blue-200 hover:bg-blue-500/20"
                      >
                        <BookOpen size={14} />
                        Ver disciplinas
                      </Link>
                    </td>
                    <td className="p-4 text-center">
                      <Link
                        to={`${pathname}/${curso.id}?aba=turmas`}
                        className="inline-flex items-center gap-2 rounded-lg border border-indigo-500/30 bg-indigo-500/10 px-3 py-1.5 text-xs font-semibold text-indigo-200 hover:bg-indigo-500/20"
                      >
                        <CalendarDays size={14} />
                        Ver turmas
                      </Link>
                    </td>
                    {isAdmin && (
                      <td className="p-4">
                        <div className="flex justify-end gap-2">
                          <button
                            type="button"
                            aria-label={`Editar ${curso.nome}`}
                            onClick={() => abrirEdicao(curso)}
                            className="rounded-lg border border-slate-700 p-2 text-slate-300 hover:bg-slate-800 hover:text-white"
                          >
                            <Pencil size={16} />
                          </button>
                          <button
                            type="button"
                            aria-label={`Excluir ${curso.nome}`}
                            disabled={deletingId === curso.id}
                            onClick={() => void excluirCurso(curso)}
                            className="rounded-lg border border-red-500/30 p-2 text-red-300 hover:bg-red-500/10 disabled:opacity-50"
                          >
                            {deletingId === curso.id ? (
                              <Loader2 size={16} className="animate-spin" />
                            ) : (
                              <Trash2 size={16} />
                            )}
                          </button>
                        </div>
                      </td>
                    )}
                  </tr>
                ))}
                {cursos.length === 0 && (
                  <tr>
                    <td colSpan={isAdmin ? 6 : 5} className="p-12 text-center text-slate-500">
                      {buscaAplicada
                        ? 'Nenhum curso corresponde à busca.'
                        : 'Nenhum curso cadastrado.'}
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        ) : null}
        {!isLoading && !error && totalCursos > 0 && (
          <footer className="flex flex-col gap-3 border-t border-slate-800 px-4 py-3 text-sm text-slate-400 sm:flex-row sm:items-center sm:justify-between">
            <span>
              Exibindo {offset + 1}–{Math.min(offset + cursos.length, totalCursos)} de {totalCursos}
            </span>
            <div className="flex items-center justify-between gap-3 sm:justify-end">
              <button
                type="button"
                disabled={offset === 0}
                onClick={() => setOffset((current) => Math.max(0, current - PAGE_SIZE))}
                className="rounded-lg border border-slate-700 px-3 py-1.5 text-slate-200 hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-40"
              >
                Anterior
              </button>
              <span>
                Página {Math.floor(offset / PAGE_SIZE) + 1} de {Math.ceil(totalCursos / PAGE_SIZE)}
              </span>
              <button
                type="button"
                disabled={offset + PAGE_SIZE >= totalCursos}
                onClick={() => setOffset((current) => current + PAGE_SIZE)}
                className="rounded-lg border border-slate-700 px-3 py-1.5 text-slate-200 hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-40"
              >
                Próxima
              </button>
            </div>
          </footer>
        )}
      </section>

      {isFormOpen && (
        <CursoFormModal
          curso={editing}
          onClose={() => setIsFormOpen(false)}
          onSaved={aoSalvar}
        />
      )}
    </div>
  );
};
