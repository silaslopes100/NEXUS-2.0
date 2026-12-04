<<<<<<< HEAD
import React, { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { CheckCircle2, Layers, Loader2, Plus, Radio, Search, Users } from 'lucide-react';
import { erroApi } from '@/features/chat/api';
import { DisciplinaApoio, materialApoioApi } from '@/features/ava/alunoApi';
import { useAuthStore } from '@/stores/authStore';
import { AulaAoVivo, StatusAula, Vinculo, aoVivoApi, baseAoVivo } from '../api';

/** Valor do select "Turma e disciplina" para a aula aberta a todos os alunos (só Admin). */
const TODOS = '__todos__';
=======
import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { CalendarClock, ExternalLink, Loader2, Pencil, Plus, Radio, Search, Trash2, Youtube } from 'lucide-react';
import { erroApi } from '@/features/chat/api';
import { urlArquivo } from '@/lib/uploadDireto';
import { useAuthStore } from '@/stores/authStore';
import { AulaAoVivo, CanalYoutube, StatusAula, Vinculo, aoVivoApi, doInputLocal } from '../api';
import { CamposAula, ValoresAula, valoresIniciais } from '../components/CamposAula';
import { CanalYoutubeCard } from '../components/CanalYoutubeCard';
import { EditarAulaModal } from '../components/EditarAulaModal';
>>>>>>> 2da4f1d1b7626be37f38cf151b145d94dae79947

const ETIQUETA: Record<StatusAula, { texto: string; classe: string }> = {
  preparando: { texto: 'Preparando', classe: 'bg-slate-700 text-slate-200' },
  ao_vivo: { texto: 'Ao vivo', classe: 'bg-red-600 text-white' },
  encerrada: { texto: 'Encerrada', classe: 'bg-slate-800 text-slate-400' },
};

const dataHora = (iso?: string | null) =>
  iso ? new Date(iso).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' }) : '';

const acao =
  'inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-800 px-3 py-1.5 text-sm font-semibold text-white hover:bg-slate-700 disabled:cursor-not-allowed disabled:opacity-40';

export const AoVivoListaPage: React.FC = () => {
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const ehAdmin = useAuthStore((s) => s.hasRole(['admin']));
  const podeIncluirAva = useAuthStore((s) => s.hasRole(['admin']) || s.user?.professor_tipo === 'ead');
  const base = baseAoVivo(ehAdmin);
  const [disciplinas, setDisciplinas] = useState<DisciplinaApoio[] | null>(null);
  const [disciplinaId, setDisciplinaId] = useState('');
  const [vinculos, setVinculos] = useState<Vinculo[] | null>(null);
  const [aulas, setAulas] = useState<AulaAoVivo[] | null>(null);
  const [canal, setCanal] = useState<CanalYoutube | null>(null);
  const [busca, setBusca] = useState('');
  const [vinculoId, setVinculoId] = useState('');
  const [titulo, setTitulo] = useState('');
  const [valores, setValores] = useState<ValoresAula>(() => valoresIniciais());
  const [agendarNoYoutube, setAgendarNoYoutube] = useState(true);
  const [enviandoCapa, setEnviandoCapa] = useState(false);
  const [criando, setCriando] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);
  const [ocupada, setOcupada] = useState<string | null>(null);
  const [editando, setEditando] = useState<AulaAoVivo | null>(null);

  const carregarCanal = useCallback(() => {
    aoVivoApi.canalYoutube().then(setCanal).catch(() => setCanal(null));
  }, []);

  useEffect(() => {
    aoVivoApi.listar().then(setAulas).catch((e) => setErro(erroApi(e)));
    carregarCanal();
  }, [carregarCanal]);

  // Volta do Google depois de conectar o canal.
  useEffect(() => {
    const resultado = params.get('youtube');
    if (!resultado) return;
    if (resultado === 'conectado') setAviso('Canal do YouTube conectado. As próximas aulas já podem ser agendadas nele.');
    else setErro(params.get('mensagem') || 'Não foi possível conectar o canal do YouTube.');
    setParams({}, { replace: true });
  }, [params, setParams]);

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
<<<<<<< HEAD
  const disciplinaAberta = disciplinas?.find((d) => d.id === disciplinaId);
  const prontoParaCriar = Boolean(titulo.trim() && (aberta ? disciplinaId : vinculoId));
=======
  const youtubePronto = !!canal?.configurado && !!canal.conectado && !canal.erro;
  const vaiProYoutube = youtubePronto && agendarNoYoutube;

  const trocar = (nova: AulaAoVivo) => setAulas((atual) => atual?.map((a) => (a.id === nova.id ? nova : a)) ?? null);
>>>>>>> 2da4f1d1b7626be37f38cf151b145d94dae79947

  const criar = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!prontoParaCriar) return;
    setCriando(true);
    setErro(null);
    setAviso(null);
    try {
<<<<<<< HEAD
      const aula = await aoVivoApi.criar(
        aberta
          ? { publico: 'todos', disciplina_id: disciplinaId, titulo: titulo.trim() }
          : { publico: 'turma', vinculo_id: vinculoId, titulo: titulo.trim() },
      );
      navigate(`${base}/${aula.id}`);
=======
      const aula = await aoVivoApi.criar({
        vinculo_id: vinculoId,
        titulo: titulo.trim(),
        descricao: valores.descricao.trim() || undefined,
        agendada_para: doInputLocal(valores.quando),
        visibilidade: valores.visibilidade,
        capa: valores.capa ?? undefined,
        publicar_youtube: vaiProYoutube,
      });
      const agendada = !!aula.agendada_para && new Date(aula.agendada_para).getTime() > Date.now() + 15 * 60_000;
      if (!aula.youtube_aviso && !agendada) {
        navigate(`/professor/ao-vivo/${aula.id}`);
        return;
      }
      // Aula para depois (ou com aviso do YouTube): fica na lista.
      setAulas((atual) => [aula, ...(atual ?? [])]);
      setTitulo('');
      setValores(valoresIniciais());
      if (!aula.youtube_aviso) {
        setAviso(
          aula.youtube_broadcast_id
            ? `Aula agendada no YouTube para ${dataHora(aula.agendada_para)}.`
            : `Aula agendada para ${dataHora(aula.agendada_para)}.`,
        );
      }
>>>>>>> 2da4f1d1b7626be37f38cf151b145d94dae79947
    } catch (err) {
      setErro(erroApi(err, 'Não foi possível criar a aula.'));
    } finally {
      setCriando(false);
    }
  };

  const agendar = async (a: AulaAoVivo) => {
    setOcupada(a.id);
    setErro(null);
    try {
      trocar(await aoVivoApi.agendarYoutube(a.id));
    } catch (err) {
      setErro(erroApi(err, 'Não foi possível agendar no YouTube.'));
    } finally {
      setOcupada(null);
    }
  };

  const excluir = async (a: AulaAoVivo) => {
    const extra =
      a.youtube_broadcast_id && a.status === 'preparando'
        ? ' A transmissão agendada no YouTube também será apagada.'
        : a.youtube_broadcast_id
          ? ' A gravação continua no canal do YouTube.'
          : '';
    if (!window.confirm(`Excluir a aula "${a.titulo}"? Esta ação não pode ser desfeita.${extra}`)) return;
    setOcupada(a.id);
    setErro(null);
    try {
      await aoVivoApi.excluir(a.id);
      setAulas((atual) => atual?.filter((x) => x.id !== a.id) ?? null);
    } catch (err) {
      setErro(erroApi(err, 'Não foi possível excluir a aula.'));
    } finally {
      setOcupada(null);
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
      {aviso && (
        <div className="rounded-xl border border-emerald-900 bg-emerald-950/40 px-4 py-3 text-sm text-emerald-300">{aviso}</div>
      )}

      <CanalYoutubeCard canal={canal} ehAdmin={ehAdmin} onMudou={carregarCanal} />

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
            {vaiProYoutube && titulo.length > 100 && (
              <span className="mt-1 block text-[11px] text-amber-300">O YouTube mostra só os primeiros 100 caracteres.</span>
            )}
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

        <CamposAula valores={valores} onChange={setValores} onEnviando={setEnviandoCapa} comVisibilidade={vaiProYoutube} />

        {youtubePronto && (
          <label className="flex items-center gap-2 text-sm text-slate-300">
            <input
              type="checkbox"
              className="h-4 w-4 accent-red-600"
              checked={agendarNoYoutube}
              onChange={(e) => setAgendarNoYoutube(e.target.checked)}
            />
            Criar a transmissão no canal do YouTube da escola
            {canal?.canal_titulo ? ` (${canal.canal_titulo})` : ''}
          </label>
        )}

        <button
          type="submit"
<<<<<<< HEAD
          disabled={criando || !prontoParaCriar}
=======
          disabled={criando || enviandoCapa || !vinculoId || !titulo.trim()}
>>>>>>> 2da4f1d1b7626be37f38cf151b145d94dae79947
          className="inline-flex items-center gap-2 rounded-xl bg-red-600 px-4 py-2.5 text-sm font-bold text-white hover:bg-red-500 disabled:opacity-50"
        >
          {criando ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : valores.quando ? (
            <CalendarClock className="h-4 w-4" />
          ) : (
            <Plus className="h-4 w-4" />
          )}
          {valores.quando ? (vaiProYoutube ? 'Agendar no YouTube' : 'Agendar aula') : 'Criar e abrir o estúdio'}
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
<<<<<<< HEAD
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
=======
            {aulas.map((a) => {
              const encerrada = a.status === 'encerrada';
              return (
                <li key={a.id} className="flex flex-wrap items-center gap-3 py-3">
                  <div className="aspect-video w-28 shrink-0 overflow-hidden rounded-lg bg-slate-800">
                    {a.capa_url ? (
                      <img src={urlArquivo(a.capa_url)} alt="" className="h-full w-full object-cover" />
                    ) : (
                      <div className="flex h-full items-center justify-center">
                        <Radio className="h-5 w-5 text-slate-600" />
                      </div>
                    )}
                  </div>
                  <div className="min-w-0 flex-1">
                    <p className="flex items-center gap-2">
                      <span className={`shrink-0 rounded-full px-2.5 py-0.5 text-xs font-bold ${ETIQUETA[a.status].classe}`}>
                        {ETIQUETA[a.status].texto}
                      </span>
                      <span className="truncate font-medium text-white">{a.titulo}</span>
                    </p>
                    <p className="mt-0.5 truncate text-xs text-slate-400">
                      {a.turma_nome} · {a.disciplina_nome}
                      {ehAdmin && a.professor_nome ? ` · ${a.professor_nome}` : ''}
                    </p>
                    <p className="mt-0.5 flex flex-wrap items-center gap-x-3 text-xs text-slate-400">
                      {a.status === 'preparando' && a.agendada_para ? (
                        <span className="inline-flex items-center gap-1 text-sky-300">
                          <CalendarClock className="h-3.5 w-3.5" /> {dataHora(a.agendada_para)}
                        </span>
                      ) : (
                        <span>{dataHora(a.iniciada_em || a.criado_em)}</span>
                      )}
                      {a.youtube_broadcast_id && a.youtube_url && (
                        <a
                          href={a.youtube_url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 text-red-300 hover:underline"
                        >
                          <Youtube className="h-3.5 w-3.5" /> Ver no YouTube <ExternalLink className="h-3 w-3" />
                        </a>
                      )}
                    </p>
                    {a.youtube_aviso && <p className="mt-1 text-xs text-amber-300">{a.youtube_aviso}</p>}
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    {!encerrada && youtubePronto && !a.youtube_broadcast_id && (
                      <button type="button" className={acao} disabled={ocupada === a.id} onClick={() => void agendar(a)}>
                        {ocupada === a.id ? <Loader2 className="h-4 w-4 animate-spin" /> : <Youtube className="h-4 w-4 text-red-500" />}
                        Agendar no YouTube
                      </button>
                    )}
                    {!encerrada && (
                      <Link to={`/professor/ao-vivo/${a.id}`} className={acao}>
                        Abrir estúdio
                      </Link>
                    )}
                    {!encerrada && (
                      <button
                        type="button"
                        className={`${acao} px-2`}
                        onClick={() => setEditando(a)}
                        title="Editar"
                        aria-label={`Editar a aula ${a.titulo}`}
                      >
                        <Pencil className="h-4 w-4" />
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => void excluir(a)}
                      disabled={a.status === 'ao_vivo' || ocupada === a.id}
                      title={a.status === 'ao_vivo' ? 'Encerre a transmissão antes de excluir' : 'Excluir aula'}
                      aria-label={`Excluir a aula ${a.titulo}`}
                      className="rounded-xl border border-slate-700 bg-slate-800 p-2 text-slate-300 hover:border-red-800 hover:bg-red-950 hover:text-red-300 disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:border-slate-700 disabled:hover:bg-slate-800 disabled:hover:text-slate-300"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </li>
              );
            })}
>>>>>>> 2da4f1d1b7626be37f38cf151b145d94dae79947
          </ul>
        )}
      </section>

      {editando && (
        <EditarAulaModal
          aula={editando}
          onFechar={() => setEditando(null)}
          onSalva={(nova) => {
            trocar(nova);
            setEditando(null);
          }}
        />
      )}
    </div>
  );
};
