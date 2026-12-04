import React, { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { CheckCircle2, Layers, Loader2, Plus, Radio, Search, Users } from 'lucide-react';
import { erroApi } from '@/features/chat/api';
import { DisciplinaApoio, materialApoioApi } from '@/features/ava/alunoApi';
import { useAuthStore } from '@/stores/authStore';
import { AulaAoVivo, StatusAula, Vinculo, aoVivoApi, baseAoVivo } from '../api';

/** Valor do select "Turma e disciplina" para a aula aberta a todos os alunos (só Admin). */
const TODOS = '__todos__';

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
  const podeIncluirAva = useAuthStore((s) => s.hasRole(['admin']) || s.user?.professor_tipo === 'ead');
  const base = baseAoVivo(ehAdmin);
  const [disciplinas, setDisciplinas] = useState<DisciplinaApoio[] | null>(null);
  const [disciplinaId, setDisciplinaId] = useState('');
  const [vinculos, setVinculos] = useState<Vinculo[] | null>(null);
  const [aulas, setAulas] = useState<AulaAoVivo[] | null>(null);
  const [busca, setBusca] = useState('');
  const [vinculoId, setVinculoId] = useState('');
  const [titulo, setTitulo] = useState('');
  const [criando, setCriando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);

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

  const aberta = vinculoId === TODOS;
  useEffect(() => {
    if (!aberta || disciplinas) return;
    // Para o Admin, o Material de Apoio já lista todas as disciplinas ativas.
    materialApoioApi
      .disciplinas()
      .then((r) => setDisciplinas(r.disciplinas))
      .catch((e) => setErro(erroApi(e, 'Não foi possível carregar as disciplinas.')));
  }, [aberta, disciplinas]);

  const escolhido = useMemo(() => vinculos?.find((v) => v.vinculo_id === vinculoId), [vinculos, vinculoId]);
  const disciplinaAberta = disciplinas?.find((d) => d.id === disciplinaId);
  const prontoParaCriar = Boolean(titulo.trim() && (aberta ? disciplinaId : vinculoId));

  const criar = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!prontoParaCriar) return;
    setCriando(true);
    setErro(null);
    try {
      const aula = await aoVivoApi.criar(
        aberta
          ? { publico: 'todos', disciplina_id: disciplinaId, titulo: titulo.trim() }
          : { publico: 'turma', vinculo_id: vinculoId, titulo: titulo.trim() },
      );
      navigate(`${base}/${aula.id}`);
    } catch (err) {
      setErro(erroApi(err, 'Não foi possível criar a aula.'));
      setCriando(false);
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
              {ehAdmin && <option value={TODOS}>Todos os alunos (aula aberta)</option>}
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
              placeholder={
                escolhido
                  ? `${escolhido.disciplina_nome}: aula de hoje`
                  : disciplinaAberta
                    ? `${disciplinaAberta.nome}: aula aberta`
                    : 'Assunto da aula'
              }
              required
            />
          </label>
          {aberta && (
            <label className="block text-sm text-slate-300 md:col-span-2">
              Disciplina (matéria da aula, aparece no calendário)
              <select
                className="mt-1 w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white"
                value={disciplinaId}
                onChange={(e) => setDisciplinaId(e.target.value)}
                required
              >
                <option value="">{disciplinas === null ? 'Carregando…' : 'Escolha a disciplina'}</option>
                {disciplinas?.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.nome}
                    {d.curso_nome ? ` (${d.curso_nome})` : ''}
                  </option>
                ))}
              </select>
              <span className="mt-1 block text-xs text-slate-500">
                Qualquer usuário logado (alunos, polos, escolas e professores) poderá assistir.
              </span>
            </label>
          )}
        </div>
        <button
          type="submit"
          disabled={criando || !prontoParaCriar}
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
                  <p className="flex items-center gap-2 truncate font-medium text-white">
                    {a.titulo}
                    {a.publico === 'todos' && (
                      <span className="inline-flex items-center gap-1 rounded-full bg-sky-500/15 px-2 py-0.5 text-[10px] font-bold uppercase text-sky-300">
                        <Users className="h-3 w-3" /> Para todos
                      </span>
                    )}
                  </p>
                  <p className="truncate text-xs text-slate-400">
                    {a.turma_nome} · {a.disciplina_nome}
                    {ehAdmin && a.professor_nome ? ` · ${a.professor_nome}` : ''} ·{' '}
                    {dataHora(a.iniciada_em || a.criado_em)}
                  </p>
                </div>
                {a.status !== 'encerrada' && (a.publico === 'turma' || ehAdmin) && (
                  <Link
                    to={`${base}/${a.id}`}
                    className="rounded-xl border border-slate-700 bg-slate-800 px-3 py-1.5 text-sm font-semibold text-white hover:bg-slate-700"
                  >
                    Abrir estúdio
                  </Link>
                )}
                {a.status === 'ao_vivo' && a.publico === 'todos' && !ehAdmin && (
                  <Link
                    to="/ao-vivo"
                    className="rounded-xl bg-red-600 px-3 py-1.5 text-sm font-semibold text-white hover:bg-red-500"
                  >
                    Assistir
                  </Link>
                )}
                {a.status === 'encerrada' && podeIncluirAva && (a.ava_aula_id ? (
                  <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-300">
                    <CheckCircle2 className="h-4 w-4" /> No AVA
                  </span>
                ) : (
                  <Link
                    to={`${base}/${a.id}/incluir-ava`}
                    className="inline-flex items-center gap-1 rounded-xl border border-emerald-700 bg-emerald-950/40 px-3 py-1.5 text-sm font-semibold text-emerald-200 hover:bg-emerald-900/40"
                  >
                    <Layers className="h-4 w-4" /> Incluir no AVA
                  </Link>
                ))}
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
};
