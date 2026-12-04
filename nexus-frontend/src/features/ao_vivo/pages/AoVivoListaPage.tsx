import React, { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Loader2, Plus, Radio, Search, Trash2 } from 'lucide-react';
import { erroApi } from '@/features/chat/api';
import { useAuthStore } from '@/stores/authStore';
import { AulaAoVivo, StatusAula, Vinculo, aoVivoApi } from '../api';

const ETIQUETA: Record<StatusAula, { texto: string; classe: string }> = {
  preparando: { texto: 'Preparando', classe: 'bg-slate-700 text-slate-200' },
  ao_vivo: { texto: 'Ao vivo', classe: 'bg-red-600 text-white' },
  encerrada: { texto: 'Encerrada', classe: 'bg-slate-800 text-slate-400' },
};

const dataHora = (iso?: string | null) =>
  iso ? new Date(iso).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' }) : '';

export const AoVivoListaPage: React.FC = () => {
  const navigate = useNavigate();
  const ehAdmin = useAuthStore((s) => s.hasRole(['admin']));
  const [vinculos, setVinculos] = useState<Vinculo[] | null>(null);
  const [aulas, setAulas] = useState<AulaAoVivo[] | null>(null);
  const [busca, setBusca] = useState('');
  const [vinculoId, setVinculoId] = useState('');
  const [titulo, setTitulo] = useState('');
  const [criando, setCriando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [excluindo, setExcluindo] = useState<string | null>(null);

  useEffect(() => {
    aoVivoApi.listar().then(setAulas).catch((e) => setErro(erroApi(e)));
  }, []);

  useEffect(() => {
    const t = window.setTimeout(
      () => aoVivoApi.minhasTurmas(busca).then(setVinculos).catch((e) => setErro(erroApi(e))),
      busca ? 300 : 0,
    );
    return () => window.clearTimeout(t);
  }, [busca]);

  const escolhido = useMemo(() => vinculos?.find((v) => v.vinculo_id === vinculoId), [vinculos, vinculoId]);

  const criar = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!vinculoId || !titulo.trim()) return;
    setCriando(true);
    setErro(null);
    try {
      const aula = await aoVivoApi.criar(vinculoId, titulo.trim());
      navigate(`/professor/ao-vivo/${aula.id}`);
    } catch (err) {
      setErro(erroApi(err, 'Não foi possível criar a aula.'));
      setCriando(false);
    }
  };

  const excluir = async (a: AulaAoVivo) => {
    if (!window.confirm(`Excluir a aula "${a.titulo}"? Esta ação não pode ser desfeita.`)) return;
    setExcluindo(a.id);
    setErro(null);
    try {
      await aoVivoApi.excluir(a.id);
      setAulas((atual) => atual?.filter((x) => x.id !== a.id) ?? null);
    } catch (err) {
      setErro(erroApi(err, 'Não foi possível excluir a aula.'));
    } finally {
      setExcluindo(null);
    }
  };

  return (
    <div className="mx-auto max-w-5xl space-y-6 p-4 md:p-6">
      <div>
        <h1 className="flex items-center gap-2 text-2xl font-bold text-white">
          <Radio className="h-6 w-6 text-red-500" /> Aulas ao vivo
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          Transmita para o YouTube direto do navegador: tela, slides em PDF e câmera. Os alunos da turma assistem em
          “Aulas ao vivo”, com o chat da turma ao lado.
        </p>
      </div>

      {erro && <div className="rounded-xl border border-red-900 bg-red-950/50 px-4 py-3 text-sm text-red-300">{erro}</div>}

      <form onSubmit={criar} className="space-y-4 rounded-2xl border border-slate-800 bg-slate-900/80 p-5">
        <h2 className="text-lg font-semibold text-white">Nova aula</h2>
        {ehAdmin && (
          <label className="relative block">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
            <input
              className="w-full rounded-xl border border-slate-700 bg-slate-950 py-2 pl-9 pr-3 text-sm text-white"
              placeholder="Buscar turma, disciplina ou professor"
              value={busca}
              onChange={(e) => setBusca(e.target.value)}
            />
          </label>
        )}
        <div className="grid gap-4 md:grid-cols-2">
          <label className="block text-sm text-slate-300">
            Turma e disciplina
            <select
              className="mt-1 w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              value={vinculoId}
              onChange={(e) => setVinculoId(e.target.value)}
              required
            >
              <option value="">{vinculos === null ? 'Carregando…' : vinculos.length ? 'Escolha' : 'Nenhuma turma'}</option>
              {vinculos?.map((v) => (
                <option key={v.vinculo_id} value={v.vinculo_id}>
                  {v.turma_nome} · {v.disciplina_nome}
                  {ehAdmin && v.professor_nome ? ` (${v.professor_nome})` : ''}
                </option>
              ))}
            </select>
          </label>
          <label className="block text-sm text-slate-300">
            Título
            <input
              className="mt-1 w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
              value={titulo}
              maxLength={200}
              onChange={(e) => setTitulo(e.target.value)}
              placeholder={escolhido ? `${escolhido.disciplina_nome}: aula de hoje` : 'Assunto da aula'}
              required
            />
          </label>
        </div>
        <button
          type="submit"
          disabled={criando || !vinculoId || !titulo.trim()}
          className="inline-flex items-center gap-2 rounded-xl bg-red-600 px-4 py-2.5 text-sm font-bold text-white hover:bg-red-500 disabled:opacity-50"
        >
          {criando ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />} Criar e abrir o estúdio
        </button>
      </form>

      <section className="rounded-2xl border border-slate-800 bg-slate-900/80 p-5">
        <h2 className="mb-3 text-lg font-semibold text-white">Minhas aulas</h2>
        {aulas === null ? (
          <Loader2 className="h-5 w-5 animate-spin text-slate-400" />
        ) : aulas.length === 0 ? (
          <p className="text-sm text-slate-400">Nenhuma aula ao vivo criada ainda.</p>
        ) : (
          <ul className="divide-y divide-slate-800">
            {aulas.map((a) => (
              <li key={a.id} className="flex flex-wrap items-center gap-3 py-3">
                <span className={`rounded-full px-2.5 py-0.5 text-xs font-bold ${ETIQUETA[a.status].classe}`}>
                  {ETIQUETA[a.status].texto}
                </span>
                <div className="min-w-0 flex-1">
                  <p className="truncate font-medium text-white">{a.titulo}</p>
                  <p className="truncate text-xs text-slate-400">
                    {a.turma_nome} · {a.disciplina_nome}
                    {ehAdmin && a.professor_nome ? ` · ${a.professor_nome}` : ''} ·{' '}
                    {dataHora(a.iniciada_em || a.criado_em)}
                  </p>
                </div>
                {a.status !== 'encerrada' && (
                  <Link
                    to={`/professor/ao-vivo/${a.id}`}
                    className="rounded-xl border border-slate-700 bg-slate-800 px-3 py-1.5 text-sm font-semibold text-white hover:bg-slate-700"
                  >
                    Abrir estúdio
                  </Link>
                )}
                <button
                  type="button"
                  onClick={() => excluir(a)}
                  disabled={a.status === 'ao_vivo' || excluindo === a.id}
                  title={a.status === 'ao_vivo' ? 'Encerre a transmissão antes de excluir' : 'Excluir aula'}
                  aria-label={`Excluir a aula ${a.titulo}`}
                  className="rounded-xl border border-slate-700 bg-slate-800 p-2 text-slate-300 hover:border-red-800 hover:bg-red-950 hover:text-red-300 disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:border-slate-700 disabled:hover:bg-slate-800 disabled:hover:text-slate-300"
                >
                  {excluindo === a.id ? <Loader2 className="h-4 w-4 animate-spin" /> : <Trash2 className="h-4 w-4" />}
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
};
