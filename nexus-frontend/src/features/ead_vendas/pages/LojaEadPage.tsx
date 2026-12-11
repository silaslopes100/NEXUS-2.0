import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import {
  AlertCircle, ArrowRight, BookMarked, CalendarClock, CheckCircle2, Clock, GraduationCap, Loader2, Lock, Package,
  PartyPopper, PlayCircle, Receipt, ShoppingBag, Sparkles, Truck,
} from 'lucide-react';
import { mensagemErro } from '@/features/comunicacao/api';
import { RegularizacaoEadModal } from '@/features/alunos/components/RegularizacaoEadModal';
import { urlArquivo } from '@/lib/uploadDireto';
import { useAuthStore } from '@/stores/authStore';
import { CheckoutDrawer, ItemCompra, itemCurso, itemDisciplina } from '../components/CheckoutDrawer';
import {
  CursoLivreLoja, CursoLivreVitrine, DisciplinaLoja, ESTADO, EstadoCurso, Loja, PedidoAluno, STATUS_PEDIDO, brl, dataBr, lojaApi,
} from '../api';

type Aba = 'disciplinas' | 'pedidos';

const CardDisciplina: React.FC<{ d: DisciplinaLoja; onComprar: () => void; onPagamento: () => void }> = ({ d, onComprar, onPagamento }) => {
  const navigate = useNavigate();
  const estado = ESTADO[d.estado];
  const destaque = d.estado === 'disponivel' || d.estado === 'recompra';
  return (
    <article className={`flex flex-col overflow-hidden rounded-2xl border bg-slate-900/70 transition ${
      destaque ? 'border-nexus-yellow/50 shadow-nexus-glow' : 'border-slate-800'}`}>
      <div className="relative aspect-[16/7] overflow-hidden">
        {d.capa_url ? <img src={urlArquivo(d.capa_url)} alt="" className="h-full w-full object-cover" /> : (
          <span className="flex h-full w-full items-center justify-center bg-gradient-to-br from-blue-800 via-indigo-900 to-slate-950 text-white/15"><GraduationCap size={42} /></span>
        )}
        <span className={`absolute left-3 top-3 rounded-full px-2.5 py-0.5 text-[11px] font-bold ${estado.classe}`}>{estado.rotulo}</span>
        {(d.estado === 'aguardando' || d.estado === 'em_breve') && (
          <span className="absolute inset-0 flex items-center justify-center bg-slate-950/60"><Lock className="text-slate-300" size={26} /></span>
        )}
      </div>
      <div className="flex flex-1 flex-col gap-3 p-4">
        <div>
          <h3 className="line-clamp-2 font-bold leading-snug text-white">{d.nome}</h3>
          <p className="mt-1 flex flex-wrap gap-x-3 text-[11px] text-slate-400">
            {d.total_aulas ? <span>{d.total_aulas} aulas</span> : null}
            {d.prazo_dias ? <span className="flex items-center gap-1"><Clock size={11} /> {d.prazo_dias} dias</span> : null}
            {d.livro_disponivel && <span className="flex items-center gap-1 text-nexus-yellow"><BookMarked size={11} /> livro disponível</span>}
          </p>
        </div>
        <div className="mt-auto space-y-2">
          {d.estado === 'aguardando' && (
            <p className="flex items-center gap-2 rounded-xl border border-slate-800 py-2.5 text-center text-xs text-slate-300">
              <CalendarClock size={14} className="ml-3 text-blue-300" />
              {d.libera_em ? `Libera em ${dataBr(d.libera_em)}` : 'Libera após a disciplina anterior'}
            </p>
          )}
          {d.estado === 'em_breve' && (
            <p className="rounded-xl border border-slate-800 py-2.5 text-center text-xs text-slate-300">Conteúdo em preparação</p>
          )}
          {destaque && (
            <button type="button" onClick={onComprar}
              className="flex w-full items-center justify-between rounded-xl bg-nexus-yellow px-4 py-3 text-sm font-extrabold text-ink hover:bg-nexus-yellow-hover">
              <span className="flex items-center gap-2"><ShoppingBag size={16} /> {d.estado === 'recompra' ? 'Comprar novamente' : 'Comprar'}</span>
              <span>{brl(d.valor_ead)}</span>
            </button>
          )}
          {d.estado === 'pendente' && (
            <button type="button" onClick={onPagamento}
              className="flex w-full items-center justify-center gap-2 rounded-xl border border-amber-500/50 py-3 text-sm font-bold text-amber-200 hover:bg-amber-500/10">
              <Receipt size={16} /> Ver pagamento
            </button>
          )}
          {d.estado === 'encerrada' && (
            <p className="rounded-xl border border-red-500/30 py-2.5 text-center text-xs text-red-200">Prazo encerrado — fale com a secretaria</p>
          )}
          {(d.estado === 'comprada' || d.estado === 'concluida' || d.estado === 'bolsa') && (
            <button type="button" onClick={() => navigate(`/aluno/ava/disciplinas/${d.id}`)}
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-emerald-500 py-3 text-sm font-bold text-white hover:bg-emerald-400">
              <PlayCircle size={16} /> {d.estado === 'concluida' ? 'Revisar' : 'Estudar'}
            </button>
          )}
          {d.estado === 'comprada' && d.data_limite && (
            <p className="text-center text-[11px] text-slate-500">Conclua até {dataBr(d.data_limite)}</p>
          )}
        </div>
      </div>
    </article>
  );
};

const ESTADO_CURSO: Record<EstadoCurso, { rotulo: string; classe: string }> = {
  disponivel: { rotulo: 'Para comprar', classe: 'bg-nexus-yellow/15 text-nexus-yellow' },
  em_breve: { rotulo: 'Em breve', classe: 'bg-slate-800 text-slate-300' },
  pendente: { rotulo: 'Aguardando pagamento', classe: 'bg-amber-500/15 text-amber-300' },
  comprado: { rotulo: 'Comprado', classe: 'bg-emerald-500/15 text-emerald-300' },
};

/** Curso livre sem turma vira "Curso livre · Nome" no lugar de "Turma · Curso". */
const origemCurso = (c: CursoLivreVitrine) => ({ nome: 'Curso livre', curso_nome: c.nome });

const ListaPedidos: React.FC<{ pedidos: PedidoAluno[] | null; onAbrir: (p: PedidoAluno) => void }> = ({ pedidos, onAbrir }) => {
  if (!pedidos) return <div className="flex justify-center py-12 text-blue-400"><Loader2 className="animate-spin" /></div>;
  if (!pedidos.length) {
    return (
      <div className="rounded-2xl border border-dashed border-slate-700 p-10 text-center">
        <Receipt className="mx-auto mb-3 text-slate-600" size={32} />
        <p className="text-slate-300">Você ainda não fez nenhum pedido.</p>
      </div>
    );
  }
  return (
    <ul className="space-y-3">
      {pedidos.map((p) => (
        <li key={p.id} className="flex flex-col gap-3 rounded-2xl border border-slate-800 bg-slate-900/70 p-4 sm:flex-row sm:items-center">
          <span className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${p.com_livro ? 'bg-amber-500/15 text-amber-300' : 'bg-blue-500/15 text-blue-300'}`}>
            {p.com_livro ? <Package size={18} /> : <GraduationCap size={18} />}
          </span>
          <div className="min-w-0 flex-1">
            <p className="font-semibold text-white">{p.disciplina_nome || 'Disciplina EAD'}{p.com_livro ? ' + livro físico' : ''}</p>
            <p className="text-xs text-slate-400">
              {p.numero} · {p.criado_em ? new Date(p.criado_em).toLocaleDateString('pt-BR') : ''} · {p.billing_type === 'BOLETO' ? 'Boleto' : 'Pix'}
            </p>
            {p.codigo_rastreio && (
              <p className="mt-1 flex items-center gap-1 text-xs text-emerald-300"><Truck size={12} /> {p.transportadora || 'Rastreio'}: {p.codigo_rastreio}</p>
            )}
          </div>
          <div className="flex items-center gap-3 sm:flex-col sm:items-end">
            <span className="font-bold text-white">{brl(p.valor_total)}</span>
            <span className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${
              p.status === 'cancelado' ? 'bg-slate-800 text-slate-400'
                : p.status === 'aguardando_pagamento' ? 'bg-amber-500/15 text-amber-300' : 'bg-emerald-500/15 text-emerald-300'}`}>
              {STATUS_PEDIDO[p.status] ?? p.status}
            </span>
          </div>
          {p.status === 'aguardando_pagamento' && (
            <button type="button" onClick={() => onAbrir(p)} className="rounded-xl border border-amber-500/50 px-3 py-2 text-xs font-bold text-amber-200 hover:bg-amber-500/10">
              Pagar
            </button>
          )}
        </li>
      ))}
    </ul>
  );
};

/** Curso livre do aluno: preço único (um botão) ou as disciplinas, uma a uma. */
const CursoLivreMeu: React.FC<{
  c: CursoLivreLoja;
  onComprar: (item: ItemCompra) => void;
  onPagamento: (item: ItemCompra, pedidoId?: string | null) => void;
}> = ({ c, onComprar, onPagamento }) => {
  const estado = ESTADO_CURSO[c.estado];
  if (c.modo_venda === 'disciplina') {
    return (
      <div className="space-y-3">
        <p className="font-semibold text-white">{c.nome}
          <span className="ml-2 text-xs font-normal text-slate-400">cada disciplina abre quando você conclui a anterior</span>
        </p>
        <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
          {c.disciplinas.map((d) => {
            const item = itemDisciplina(d, origemCurso(c));
            return <CardDisciplina key={d.id} d={d} onComprar={() => onComprar(item)} onPagamento={() => onPagamento(item, d.pedido_id)} />;
          })}
        </div>
      </div>
    );
  }
  return (
    <article className="flex flex-col gap-3 rounded-2xl border border-slate-800 bg-slate-900/70 p-5 sm:flex-row sm:items-center">
      <div className="min-w-0 flex-1">
        <p className="font-bold text-white">{c.nome}</p>
        <p className="text-xs text-slate-400">{c.total_disciplinas} disciplinas · {brl(c.valor_ead ?? 0)} o curso todo</p>
      </div>
      <span className={`self-start rounded-full px-2.5 py-0.5 text-[11px] font-bold sm:self-center ${estado.classe}`}>{estado.rotulo}</span>
      {c.estado === 'disponivel' && (
        <button type="button" onClick={() => onComprar(itemCurso(c))}
          className="flex items-center justify-center gap-2 rounded-xl bg-nexus-yellow px-4 py-2.5 text-sm font-extrabold text-ink hover:bg-nexus-yellow-hover">
          <ShoppingBag size={16} /> Comprar {brl(c.valor_ead ?? 0)}
        </button>
      )}
      {c.estado === 'pendente' && (
        <button type="button" onClick={() => onPagamento(itemCurso(c), c.pedido_id)}
          className="flex items-center justify-center gap-2 rounded-xl border border-amber-500/50 px-4 py-2.5 text-sm font-bold text-amber-200 hover:bg-amber-500/10">
          <Receipt size={16} /> Ver pagamento
        </button>
      )}
      {c.estado === 'comprado' && (
        <Link to="/aluno/ava" className="flex items-center justify-center gap-2 rounded-xl bg-emerald-500 px-4 py-2.5 text-sm font-bold text-white hover:bg-emerald-400">
          <PlayCircle size={16} /> Ir para a Sala de Aula
        </Link>
      )}
    </article>
  );
};

/** Loja do aluno EAD: compra progressiva das disciplinas da Turma EAD e os pedidos. */
export const LojaEadPage: React.FC = () => {
  const { user } = useAuthStore();
  const [params, setParams] = useSearchParams();
  const [loja, setLoja] = useState<Loja | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [aba, setAba] = useState<Aba>('disciplinas');
  const [turmaId, setTurmaId] = useState<string | null>(null);
  const [pedidos, setPedidos] = useState<PedidoAluno[] | null>(null);
  const [checkout, setCheckout] = useState<{ item: ItemCompra; pedido?: PedidoAluno | null } | null>(null);
  const [entrando, setEntrando] = useState<string | null>(null);
  const [regularizar, setRegularizar] = useState(!!user?.aluno_desistente);
  const bemvindo = params.get('bemvindo') === '1';

  const carregar = useCallback(async () => {
    try {
      const l = await lojaApi.loja();
      setLoja(l);
      setTurmaId((atual) => atual && l.turmas.some((t) => t.id === atual) ? atual : l.turmas[0]?.id ?? null);
    } catch (e) {
      setErro(mensagemErro(e, 'Não foi possível carregar a loja.'));
    }
  }, []);

  const carregarPedidos = useCallback(() => {
    lojaApi.pedidos().then(setPedidos).catch(() => setPedidos([]));
  }, []);

  useEffect(() => {
    if (user?.aluno_desistente) return;
    void carregar();
  }, [carregar, user?.aluno_desistente]);

  useEffect(() => {
    if (aba === 'pedidos') carregarPedidos();
  }, [aba, carregarPedidos]);

  const abrirPagamento = useCallback(async (item: ItemCompra, pedidoId?: string | null) => {
    if (!pedidoId) return;
    try {
      setCheckout({ item, pedido: await lojaApi.pedido(pedidoId) });
    } catch (e) {
      setErro(mensagemErro(e));
    }
  }, []);

  // Disciplinas à venda: das turmas e dos cursos livres vendidos por disciplina.
  const ofertas = useMemo(() => [
    ...(loja?.turmas ?? []).flatMap((t) => t.disciplinas.map((d) => ({ d, turmaId: t.id, item: itemDisciplina(d, t) }))),
    ...(loja?.cursos_livres ?? []).flatMap((c) => c.disciplinas.map((d) => ({ d, turmaId: null, item: itemDisciplina(d, origemCurso(c)) }))),
  ], [loja]);

  // "Liberar disciplina" no AVA: /aluno/compras?disciplina=:id abre o checkout direto.
  useEffect(() => {
    const alvo = params.get('disciplina');
    if (!alvo || !loja) return;
    const oferta = ofertas.find((o) => o.d.id === alvo);
    if (oferta) {
      if (oferta.turmaId) setTurmaId(oferta.turmaId);
      if (oferta.d.estado === 'disponivel' || oferta.d.estado === 'recompra') setCheckout({ item: oferta.item });
      else if (oferta.d.estado === 'pendente') void abrirPagamento(oferta.item, oferta.d.pedido_id);
    }
    params.delete('disciplina');
    setParams(params, { replace: true });
  }, [loja, ofertas, params, setParams, abrirPagamento]);

  // Página do curso livre: /aluno/compras?curso=:id compra (preço único) ou entra no curso (por disciplina).
  useEffect(() => {
    const alvo = params.get('curso');
    if (!alvo || !loja) return;
    params.delete('curso');
    setParams(params, { replace: true });
    const meu = loja.cursos_livres.find((c) => c.id === alvo);
    const outro = loja.outros_cursos_livres.find((c) => c.id === alvo);
    if (meu?.modo_venda === 'curso' && meu.estado === 'disponivel') setCheckout({ item: itemCurso(meu) });
    else if (meu?.estado === 'pendente') void abrirPagamento(itemCurso(meu), meu.pedido_id);
    else if (outro?.modo_venda === 'curso') setCheckout({ item: itemCurso(outro) });
    else if (outro) void entrarNoCurso(outro.id);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- entrarNoCurso só usa setters estáveis
  }, [loja, params, setParams, abrirPagamento]);

  const turma = loja?.turmas.find((t) => t.id === turmaId) ?? null;

  const semestres = useMemo(() => {
    const grupos = new Map<number, DisciplinaLoja[]>();
    (turma?.disciplinas ?? []).forEach((d) => grupos.set(d.semestre || 0, [...(grupos.get(d.semestre || 0) ?? []), d]));
    return [...grupos.entries()].sort(([a], [b]) => a - b);
  }, [turma]);

  const resumo = useMemo(() => {
    const l = turma?.disciplinas ?? [];
    return {
      liberadas: l.filter((d) => d.estado === 'comprada' || d.estado === 'concluida' || d.estado === 'bolsa').length,
      disponiveis: l.filter((d) => d.estado === 'disponivel' || d.estado === 'recompra').length,
      total: l.length,
    };
  }, [turma]);

  const abrirPedido = (p: PedidoAluno) => {
    const oferta = ofertas.find((o) => o.d.id === p.disciplina_id);
    const curso = loja?.cursos_livres.find((c) => c.pedido_id === p.id);
    if (oferta) setCheckout({ item: oferta.item, pedido: p });
    else if (curso) setCheckout({ item: itemCurso(curso), pedido: p });
  };

  const entrarNoCurso = async (id: string) => {
    setEntrando(id);
    setErro(null);
    try {
      setLoja(await lojaApi.entrarNoCurso(id));
    } catch (e) {
      setErro(mensagemErro(e, 'Não foi possível entrar no curso.'));
    } finally {
      setEntrando(null);
    }
  };

  const entrarNaTurma = async (id: string) => {
    setEntrando(id);
    setErro(null);
    try {
      const l = await lojaApi.entrarNaTurma(id);
      setLoja(l);
      setTurmaId(id);
    } catch (e) {
      setErro(mensagemErro(e, 'Não foi possível entrar na turma.'));
    } finally {
      setEntrando(null);
    }
  };

  const mudou = useCallback(() => {
    void carregar();
    if (aba === 'pedidos') carregarPedidos();
  }, [carregar, carregarPedidos, aba]);

  if (regularizar || user?.aluno_desistente) {
    return (
      <>
        <div className="mx-auto mt-10 max-w-xl rounded-2xl border border-amber-500/30 bg-amber-500/10 p-6 text-center text-sm text-amber-100">
          Sua matrícula precisa ser regularizada antes de comprar novas disciplinas.
        </div>
        {regularizar && <RegularizacaoEadModal onFechar={() => setRegularizar(false)} />}
      </>
    );
  }
  if (erro && !loja) {
    return (
      <div role="alert" className="mx-auto mt-10 flex max-w-xl items-start gap-2 rounded-xl border border-red-500/30 bg-red-500/10 p-4 text-sm text-red-200">
        <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-red-400" /> {erro}
      </div>
    );
  }
  if (!loja) return <div className="flex justify-center py-24 text-blue-400"><Loader2 className="animate-spin" /></div>;

  return (
    <div className="mx-auto max-w-7xl space-y-8">
      {bemvindo && (
        <div className="flex items-start gap-3 rounded-2xl border border-emerald-500/30 bg-emerald-500/10 p-4">
          <PartyPopper className="mt-0.5 shrink-0 text-emerald-300" />
          <div className="flex-1 text-sm text-emerald-100">
            <p className="font-bold">Matrícula confirmada! Bem-vindo(a) ao EAD.</p>
            <p>Compre a primeira disciplina liberada para começar a estudar. Você recebe acesso assim que o pagamento for confirmado.</p>
          </div>
          <button type="button" onClick={() => { params.delete('bemvindo'); setParams(params, { replace: true }); }}
            className="text-xs font-semibold text-emerald-200 hover:text-white">Fechar</button>
        </div>
      )}

      <section className="relative overflow-hidden rounded-3xl border border-slate-800 bg-gradient-to-br from-blue-950 via-slate-900 to-slate-950 p-6 shadow-2xl sm:p-8">
        <div className="pointer-events-none absolute -right-16 -top-16 h-64 w-64 rounded-full bg-nexus-yellow/10 blur-3xl" />
        <div className="relative flex flex-col justify-between gap-6 md:flex-row md:items-end">
          <div className="space-y-2">
            <p className="flex items-center gap-2 text-sm font-semibold text-nexus-yellow"><Sparkles size={16} /> Cursos & Matrículas EAD</p>
            <h1 className="text-3xl font-extrabold text-white">{turma ? turma.nome : 'Minhas matrículas'}</h1>
            {turma && <p className="text-slate-300">{turma.curso_nome}</p>}
            {turma?.bolsista && (
              <span className="inline-block rounded-full bg-violet-500/20 px-3 py-1 text-xs font-bold text-violet-200">
                Bolsista — as disciplinas são liberadas sem custo, conforme o calendário
              </span>
            )}
            {loja.turmas.length > 1 && (
              <div className="flex flex-wrap gap-2 pt-2">
                {loja.turmas.map((t) => (
                  <button key={t.id} type="button" onClick={() => setTurmaId(t.id)}
                    className={`rounded-full px-3 py-1 text-xs font-semibold ${t.id === turmaId ? 'bg-nexus-yellow text-ink' : 'border border-slate-700 text-slate-300 hover:bg-slate-800'}`}>
                    {t.nome}
                  </button>
                ))}
              </div>
            )}
          </div>
          {turma && (
            <div className="grid grid-cols-3 gap-2 text-center sm:gap-3 [&>div]:px-2 sm:[&>div]:px-4">
              {[['Liberadas', resumo.liberadas], ['Para comprar', resumo.disponiveis], ['Disciplinas', resumo.total]].map(([r, v]) => (
                <div key={r} className="rounded-2xl border border-slate-800 bg-slate-950/60 px-4 py-3">
                  <p className="text-2xl font-extrabold text-white">{v}</p>
                  <p className="text-[11px] text-slate-400">{r}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      </section>

      {erro && (
        <div role="alert" className="flex items-center gap-2 rounded-xl border border-red-500/30 bg-red-500/10 p-4 text-sm text-red-200">
          <AlertCircle className="h-5 w-5 shrink-0 text-red-400" /> {erro}
        </div>
      )}

      <div className="flex gap-1 self-start rounded-xl border border-slate-800 bg-slate-900/60 p-1">
        {([['disciplinas', 'Disciplinas'], ['pedidos', 'Meus pedidos']] as const).map(([v, r]) => (
          <button key={v} type="button" onClick={() => setAba(v)}
            className={`rounded-lg px-4 py-1.5 text-xs font-semibold ${aba === v ? 'bg-nexus-yellow text-ink' : 'text-slate-300 hover:bg-slate-800'}`}>
            {r}
          </button>
        ))}
      </div>

      {aba === 'pedidos' ? (
        <ListaPedidos pedidos={pedidos} onAbrir={abrirPedido} />
      ) : !turma ? (
        !loja.cursos_livres.length && <div className="rounded-2xl border border-dashed border-slate-700 p-10 text-center">
          <GraduationCap className="mx-auto mb-3 text-slate-600" size={36} />
          <p className="text-slate-300">Você ainda não está em nenhuma Turma EAD aberta. Escolha uma turma abaixo para começar.</p>
        </div>
      ) : (
        <div className="space-y-8">
          {semestres.map(([s, lista]) => (
            <section key={s} className="space-y-3">
              {s > 0 && <h2 className="text-sm font-bold uppercase tracking-wider text-slate-400">{s}º semestre</h2>}
              <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
                {lista.map((d) => (
                  <CardDisciplina key={d.id} d={d}
                    onComprar={() => setCheckout({ item: itemDisciplina(d, turma) })}
                    onPagamento={() => void abrirPagamento(itemDisciplina(d, turma), d.pedido_id)} />
                ))}
              </div>
            </section>
          ))}
          <p className="flex items-start gap-2 text-xs text-slate-500">
            <CheckCircle2 size={14} className="mt-0.5 shrink-0" />
            As disciplinas abrem para compra conforme o calendário da turma. Depois de liberada, cada uma tem um prazo para ser concluída.
          </p>
        </div>
      )}

      {aba === 'disciplinas' && loja.cursos_livres.length > 0 && (
        <section className="space-y-4">
          <h2 className="text-lg font-bold text-white">Meus cursos livres</h2>
          {loja.cursos_livres.map((c) => (
            <CursoLivreMeu key={c.id} c={c}
              onComprar={(item) => setCheckout({ item })}
              onPagamento={(item, pedidoId) => void abrirPagamento(item, pedidoId)} />
          ))}
        </section>
      )}

      {aba === 'disciplinas' && loja.outros_cursos_livres.length > 0 && (
        <section className="space-y-3">
          <h2 className="text-lg font-bold text-white">Cursos livres disponíveis</h2>
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {loja.outros_cursos_livres.map((c) => {
              const porDisciplina = c.modo_venda === 'disciplina';
              return (
                <article key={c.id} className="flex flex-col gap-3 rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
                  <div>
                    <p className="text-[11px] font-bold uppercase tracking-wider text-nexus-yellow">Curso livre</p>
                    <p className="font-bold text-white">{c.nome}</p>
                  </div>
                  <p className="text-xs text-slate-400">
                    {c.total_disciplinas} disciplinas · {porDisciplina ? `a partir de ${brl(c.valor_minimo ?? 0)} por disciplina` : `${brl(c.valor_ead ?? 0)} o curso todo`}
                  </p>
                  <div className="mt-auto flex gap-2">
                    <Link to={`/curso-livre/${c.id}`} className="rounded-xl border border-slate-700 px-3 py-2.5 text-xs font-semibold text-slate-300 hover:bg-slate-800">Detalhes</Link>
                    <button type="button" disabled={entrando === c.id}
                      onClick={() => (porDisciplina ? void entrarNoCurso(c.id) : setCheckout({ item: itemCurso(c) }))}
                      className="flex flex-1 items-center justify-center gap-2 rounded-xl bg-nexus-yellow py-2.5 text-xs font-bold text-ink hover:bg-nexus-yellow-hover disabled:opacity-50">
                      {entrando === c.id ? <Loader2 size={14} className="animate-spin" /> : porDisciplina ? <ArrowRight size={14} /> : <ShoppingBag size={14} />}
                      {porDisciplina ? 'Começar o curso' : 'Comprar'}
                    </button>
                  </div>
                </article>
              );
            })}
          </div>
        </section>
      )}

      {aba === 'disciplinas' && loja.outras_turmas.length > 0 && (
        <section className="space-y-3">
          <h2 className="text-lg font-bold text-white">{loja.turmas.length ? 'Outras turmas EAD abertas' : 'Turmas EAD abertas'}</h2>
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {loja.outras_turmas.map((t) => (
              <article key={t.id} className="flex flex-col gap-3 rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
                <div>
                  <p className="text-[11px] font-bold uppercase tracking-wider text-nexus-yellow">{t.codigo || 'Turma EAD'}</p>
                  <p className="font-bold text-white">{t.nome}</p>
                  <p className="text-sm text-slate-400">{t.curso_nome}</p>
                </div>
                <p className="text-xs text-slate-400">
                  {t.data_inicio ? `Início ${dataBr(t.data_inicio)} · ` : ''}{t.total_disciplinas} disciplinas · matrícula gratuita
                </p>
                <div className="mt-auto flex gap-2">
                  <Link to={`/matricula-ead/${t.id}`} className="rounded-xl border border-slate-700 px-3 py-2.5 text-xs font-semibold text-slate-300 hover:bg-slate-800">Detalhes</Link>
                  <button type="button" disabled={entrando === t.id || t.vagas_restantes === 0} onClick={() => void entrarNaTurma(t.id)}
                    className="flex flex-1 items-center justify-center gap-2 rounded-xl bg-nexus-yellow py-2.5 text-xs font-bold text-ink hover:bg-nexus-yellow-hover disabled:opacity-50">
                    {entrando === t.id ? <Loader2 size={14} className="animate-spin" /> : <ArrowRight size={14} />}
                    {t.vagas_restantes === 0 ? 'Turma lotada' : 'Entrar na turma'}
                  </button>
                </div>
              </article>
            ))}
          </div>
        </section>
      )}

      {checkout && (
        <CheckoutDrawer
          key={`${JSON.stringify(checkout.item.alvo)}-${checkout.pedido?.id ?? 'novo'}`}
          item={checkout.item}
          endereco={loja.endereco}
          temCpf={loja.tem_cpf}
          pedidoInicial={checkout.pedido}
          onFechar={() => setCheckout(null)}
          onMudou={mudou}
        />
      )}
    </div>
  );
};
