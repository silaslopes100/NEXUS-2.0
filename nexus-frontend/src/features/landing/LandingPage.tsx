import React, { useEffect, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  AlertCircle, ArrowRight, BookOpen, CalendarDays, GraduationCap, Laptop, Loader2, Mail, MapPin, MessageCircle, Phone, X,
} from 'lucide-react';
import { mensagemErro } from '@/features/comunicacao/api';
import { FormularioLogin } from '@/features/auth/components/FormularioLogin';
import { CabecalhoPublico } from '@/features/ead_vendas/components/CabecalhoPublico';
import { CursoLivreVitrine, TurmaVitrine, brl, dataBr, vitrineApi } from '@/features/ead_vendas/api';
import { useAuthStore } from '@/stores/authStore';
import { urlArquivo } from '@/lib/uploadDireto';
import { useInstalacaoStore, useMarca, useModuloAtivo } from '@/stores/instalacaoStore';
import { LandingConteudo, landingApi } from './api';
import { ICONES_LANDING } from './icones';
import { Novidades } from './Novidades';

const CardTurma: React.FC<{ t: TurmaVitrine }> = ({ t }) => {
  const ultimas = t.vagas_restantes != null && t.vagas_restantes > 0 && t.vagas_restantes <= 10;
  const lotada = t.vagas_restantes === 0;
  return (
    <article className="group flex flex-col overflow-hidden rounded-3xl border border-slate-800 bg-slate-900/70 shadow-xl transition hover:-translate-y-1 hover:border-nexus-yellow/50 hover:shadow-nexus-glow">
      <div className="relative bg-gradient-to-br from-blue-900 via-indigo-950 to-slate-950 p-6">
        <div className="pointer-events-none absolute -right-10 -top-10 h-36 w-36 rounded-full bg-nexus-yellow/10 blur-2xl" />
        <div className="relative flex items-start justify-between gap-3">
          <span className="rounded-full bg-white/10 px-3 py-1 text-[11px] font-bold uppercase tracking-wider text-nexus-yellow">
            {t.codigo || 'Turma EAD'}
          </span>
          {lotada ? (
            <span className="rounded-full bg-red-500/20 px-3 py-1 text-[11px] font-bold text-red-200">Vagas esgotadas</span>
          ) : ultimas ? (
            <span className="animate-pulse rounded-full bg-amber-500/20 px-3 py-1 text-[11px] font-bold text-amber-200">
              Últimas {t.vagas_restantes} vagas
            </span>
          ) : null}
        </div>
        <h3 className="relative mt-4 text-2xl font-extrabold text-white">{t.nome}</h3>
        <p className="relative mt-1 text-sm font-semibold text-blue-200">{t.curso_nome}</p>
      </div>
      <div className="flex flex-1 flex-col gap-4 p-6">
        {t.curso_descricao && <p className="line-clamp-3 text-sm text-slate-400">{t.curso_descricao}</p>}
        <ul className="grid grid-cols-2 gap-3 text-xs text-slate-300">
          <li className="flex items-center gap-2"><CalendarDays size={14} className="text-nexus-yellow" />
            {t.data_inicio ? `Início ${dataBr(t.data_inicio)}` : 'Início imediato'}</li>
          <li className="flex items-center gap-2"><BookOpen size={14} className="text-nexus-yellow" /> {t.total_disciplinas} disciplinas</li>
          {t.semestres ? <li className="flex items-center gap-2"><GraduationCap size={14} className="text-nexus-yellow" /> {t.semestres} semestres</li> : null}
          <li className="flex items-center gap-2"><Laptop size={14} className="text-nexus-yellow" /> 100% online</li>
        </ul>
        <div className="mt-auto flex items-end justify-between gap-3 border-t border-slate-800 pt-4">
          <div>
            <p className="text-[11px] uppercase tracking-wider text-slate-500">Matrícula gratuita</p>
            <p className="text-sm text-slate-300">
              <span className="text-2xl font-extrabold text-white">{brl(t.valor_minimo ?? 45)}</span> / disciplina
            </p>
          </div>
        </div>
        <Link to={`/matricula-ead/${t.id}`}
          className={`inline-flex items-center justify-center gap-2 rounded-2xl px-4 py-3.5 text-sm font-extrabold transition ${
            lotada ? 'pointer-events-none border border-slate-700 text-slate-500' : 'bg-nexus-yellow text-ink hover:bg-nexus-yellow-hover group-hover:gap-3'}`}>
          {lotada ? 'Turma lotada' : <>Matricule-se na {t.nome} <ArrowRight size={16} /></>}
        </Link>
      </div>
    </article>
  );
};

const CardCursoLivre: React.FC<{ c: CursoLivreVitrine }> = ({ c }) => {
  const porDisciplina = c.modo_venda === 'disciplina';
  return (
    <article className="group flex flex-col overflow-hidden rounded-3xl border border-slate-800 bg-slate-900/70 shadow-xl transition hover:-translate-y-1 hover:border-nexus-yellow/50 hover:shadow-nexus-glow">
      <div className="relative bg-gradient-to-br from-emerald-900 via-teal-950 to-slate-950 p-6">
        <span className="rounded-full bg-white/10 px-3 py-1 text-[11px] font-bold uppercase tracking-wider text-nexus-yellow">Curso livre</span>
        <h3 className="mt-4 text-2xl font-extrabold text-white">{c.nome}</h3>
      </div>
      <div className="flex flex-1 flex-col gap-4 p-6">
        {c.descricao && <p className="line-clamp-3 text-sm text-slate-400">{c.descricao}</p>}
        <ul className="grid grid-cols-2 gap-3 text-xs text-slate-300">
          <li className="flex items-center gap-2"><BookOpen size={14} className="text-nexus-yellow" /> {c.total_disciplinas} disciplinas</li>
          {c.carga_horaria_total ? <li className="flex items-center gap-2"><CalendarDays size={14} className="text-nexus-yellow" /> {c.carga_horaria_total}h</li> : null}
          <li className="flex items-center gap-2"><Laptop size={14} className="text-nexus-yellow" /> 100% online, sem turma</li>
        </ul>
        <div className="mt-auto border-t border-slate-800 pt-4">
          <p className="text-[11px] uppercase tracking-wider text-slate-500">{porDisciplina ? 'Por disciplina' : 'Pagamento único'}</p>
          <p className="text-sm text-slate-300">
            <span className="text-2xl font-extrabold text-white">{brl((porDisciplina ? c.valor_minimo : c.valor_ead) ?? 0)}</span>
            {porDisciplina && ' / disciplina'}
          </p>
        </div>
        <Link to={`/curso-livre/${c.id}`}
          className="inline-flex items-center justify-center gap-2 rounded-2xl bg-nexus-yellow px-4 py-3.5 text-sm font-extrabold text-ink transition hover:bg-nexus-yellow-hover group-hover:gap-3">
          Conheça o curso <ArrowRight size={16} />
        </Link>
      </div>
    </article>
  );
};

/** "NEXUS 2.0 · ETADEMP — Educação a Distância" (sem a instituição, se não houver). */
const RodapeMarca: React.FC = () => {
  const marca = useMarca();
  return <>{[marca.nome, marca.instituicao].filter(Boolean).join(' · ')} — Educação a Distância</>;
};

const soDigitos = (texto: string) => texto.replace(/\D/g, '');
/** wa.me exige o DDI: número brasileiro digitado sem o 55 ganha o 55. */
const numeroWhatsapp = (texto: string) => (soDigitos(texto).length <= 11 ? `55${soDigitos(texto)}` : soDigitos(texto));

/**
 * Página inicial pública: apresentação da instituição (texto do Admin), cartão de login no topo
 * e as Turmas EAD abertas para matrícula (com o módulo de vendas EAD ativo).
 */
export const LandingPage: React.FC = () => {
  const vendasEad = useModuloAtivo('ead_vendas');
  const feedAtivo = useModuloAtivo('comunicacao');
  const usuario = useAuthStore((s) => (s.isAuthenticated ? s.user : null));
  const painel = useAuthStore((s) => s.getDashboardPath());
  // undefined = carregando; null = falhou (a página segue com login e turmas, sem os textos).
  const [conteudo, setConteudo] = useState<LandingConteudo | null | undefined>(undefined);
  const [turmas, setTurmas] = useState<TurmaVitrine[] | null>(null);
  const [cursosLivres, setCursosLivres] = useState<CursoLivreVitrine[]>([]);
  const [erro, setErro] = useState<string | null>(null);
  // O cartão de login só aparece depois do clique em "Entrar" no cabeçalho (link #entrar).
  const { hash, pathname, search } = useLocation();
  const navigate = useNavigate();
  const [mostrarLogin, setMostrarLogin] = useState(hash === '#entrar');
  useEffect(() => { if (hash === '#entrar') setMostrarLogin(true); }, [hash]);
  // Tira o #entrar do endereço para que um novo clique em "Entrar" volte a abrir o cartão.
  const fecharLogin = () => { setMostrarLogin(false); navigate(pathname + search, { replace: true }); };

  useEffect(() => {
    document.title = useInstalacaoStore.getState().config.marca.nome_curto;
    landingApi.obter().then(setConteudo).catch(() => setConteudo(null));
  }, []);

  useEffect(() => {
    if (!vendasEad) return;
    vitrineApi.turmas().then(setTurmas).catch((e) => setErro(mensagemErro(e, 'Não foi possível carregar as turmas agora.')));
    vitrineApi.cursos().then(setCursosLivres).catch(() => setCursosLivres([]));  // sem cursos livres, a seção some
  }, [vendasEad]);

  const c = conteudo;
  const fundos = (c?.destaque.imagens ?? []).map((i) => urlArquivo(i.url));
  const [slide, setSlide] = useState(0);
  const atual = fundos.length ? slide % fundos.length : 0;
  // Troca a foto a cada 6 s; o timer recomeça quando o visitante escolhe uma foto pelos pontos.
  useEffect(() => {
    if (fundos.length < 2 || window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return undefined;
    const t = window.setTimeout(() => setSlide((atual + 1) % fundos.length), 6000);
    return () => window.clearTimeout(t);
  }, [atual, fundos.length]);
  const mostrarTurmas = vendasEad && (c?.turmas.mostrar ?? true);
  const mostrarNovidades = feedAtivo && !!c?.novidades?.mostrar;
  const mostrarSobre = !!c?.sobre.mostrar && !!c.sobre.texto.trim();
  const contato = c?.contato;
  const temContato = !!contato && Object.values(contato).some((v) => v.trim());
  const preco = brl(turmas?.length ? Math.min(...turmas.map((t) => t.valor_minimo ?? 45)) : 45);

  const links = [
    ...(mostrarTurmas ? [{ href: '#turmas', rotulo: 'Turmas' }] : []),
    ...(vendasEad && cursosLivres.length ? [{ href: '#cursos-livres', rotulo: 'Cursos livres' }] : []),
    ...(mostrarSobre ? [{ href: '#sobre', rotulo: c!.sobre.titulo || 'Sobre' }] : []),
    ...(temContato ? [{ href: '#contato', rotulo: 'Contato' }] : []),
  ];

  return (
    <div className="min-h-screen bg-nexus-page text-slate-100">
      <CabecalhoPublico links={links} entrarHref="#entrar" />

      <section className="relative overflow-hidden">
        {fundos.length > 0 && (
          <>
            {fundos.map((url, i) => (
              <div key={url} aria-hidden="true"
                className={`absolute inset-0 bg-cover bg-center transition-opacity duration-1000 ${i === atual ? 'opacity-100' : 'opacity-0'}`}
                style={{ backgroundImage: `url(${JSON.stringify(url)})` }} />
            ))}
            {/* Escurece a foto para o texto e o cartão de login continuarem legíveis. */}
            <div className="absolute inset-0 bg-gradient-to-r from-slate-950/90 via-slate-950/70 to-slate-950/50" aria-hidden="true" />
            {fundos.length > 1 && (
              <div className="absolute inset-x-0 bottom-4 z-10 flex justify-center gap-2">
                {fundos.map((url, i) => (
                  <button key={url} type="button" onClick={() => setSlide(i)} aria-label={`Foto ${i + 1} de ${fundos.length}`}
                    aria-current={i === atual}
                    className={`h-2 rounded-full transition-all ${i === atual ? 'w-6 bg-nexus-yellow' : 'w-2 bg-slate-400/60 hover:bg-slate-300'}`} />
                ))}
              </div>
            )}
          </>
        )}
        <div className="pointer-events-none absolute -left-40 top-0 h-[28rem] w-[28rem] rounded-full bg-blue-600/20 blur-3xl" />
        <div className="pointer-events-none absolute -right-32 top-20 h-80 w-80 rounded-full bg-nexus-yellow/10 blur-3xl" />
        <div className={`relative mx-auto grid max-w-6xl items-center gap-10 px-4 pb-14 pt-12 sm:pt-16 ${mostrarLogin ? 'lg:grid-cols-[minmax(0,1fr)_400px]' : ''}`}>
          <div className="text-center lg:text-left">
            {c ? (
              <>
                <h1 className="text-4xl font-extrabold leading-tight text-white sm:text-5xl">
                  {c.destaque.titulo} <span className="text-nexus-yellow">{c.destaque.titulo_destaque}</span>
                </h1>
                {c.destaque.subtitulo && (
                  <p className="mx-auto mt-4 max-w-2xl text-lg text-slate-300 lg:mx-0">{c.destaque.subtitulo.split('{preco}').join(preco)}</p>
                )}
                {mostrarTurmas && c.destaque.botao && (
                  <a href="#turmas" className="mt-8 inline-flex items-center gap-2 rounded-2xl bg-nexus-yellow px-6 py-4 text-base font-extrabold text-ink shadow-lg shadow-nexus-yellow/20 hover:bg-nexus-yellow-hover">
                    {c.destaque.botao} <ArrowRight size={18} />
                  </a>
                )}
              </>
            ) : c === undefined ? (
              <div className="flex justify-center py-16 text-blue-400 lg:justify-start"><Loader2 className="animate-spin" /></div>
            ) : null}
          </div>

          {mostrarLogin && <div id="entrar" className="auth-glass relative scroll-mt-24 rounded-2xl p-6 sm:p-8">
            <button type="button" onClick={fecharLogin} aria-label="Fechar"
              className="absolute right-3 top-3 rounded-lg p-1.5 text-slate-400 transition-colors hover:bg-slate-800 hover:text-white">
              <X size={18} />
            </button>
            {usuario ? (
              <>
                <h2 className="text-xl font-bold text-white">Olá, {usuario.nome.split(' ')[0]}!</h2>
                <p className="mb-5 mt-1 text-sm text-slate-400">Você já está conectado.</p>
                <Link to={painel} className="flex w-full items-center justify-center gap-2 rounded-xl bg-nexus-yellow py-3 text-sm font-bold text-ink hover:bg-nexus-yellow-hover">
                  Ir para o painel <ArrowRight size={16} />
                </Link>
              </>
            ) : (
              <>
                <h2 className="text-xl font-bold text-white">Já é aluno ou colaborador?</h2>
                <p className="mb-5 mt-1 text-sm text-slate-400">Entre na sua conta.</p>
                <FormularioLogin />
              </>
            )}
          </div>}
        </div>
      </section>

      {c?.mostrar_passos && c.passos.length > 0 && (
        <section className="mx-auto grid max-w-6xl gap-4 px-4 sm:grid-cols-2 lg:grid-cols-4">
          {c.passos.map((p, i) => {
            const Icone = ICONES_LANDING[p.icone]?.icone ?? ICONES_LANDING.estrela.icone;
            return (
              <div key={i} className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5">
                <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-500/15 text-blue-300"><Icone size={20} /></span>
                <p className="mt-3 text-[11px] font-bold uppercase tracking-wider text-slate-500">Passo {i + 1}</p>
                <p className="font-bold text-white">{p.titulo}</p>
                <p className="mt-1 text-sm text-slate-400">{p.texto}</p>
              </div>
            );
          })}
        </section>
      )}

      {mostrarTurmas && (
        <section id="turmas" className="mx-auto max-w-6xl scroll-mt-20 px-4 py-16">
          <h2 className="text-3xl font-extrabold text-white">{c?.turmas.titulo ?? 'Turmas EAD abertas'}</h2>
          {c?.turmas.subtitulo && <p className="mt-1 text-slate-400">{c.turmas.subtitulo}</p>}
          <div className="mt-8">
            {erro ? (
              <p role="alert" className="flex items-center gap-2 rounded-xl border border-red-500/30 bg-red-500/10 p-4 text-sm text-red-200">
                <AlertCircle size={18} /> {erro}
              </p>
            ) : !turmas ? (
              <div className="flex justify-center py-16 text-blue-400"><Loader2 className="animate-spin" /></div>
            ) : turmas.length === 0 ? (
              <div className="rounded-3xl border border-dashed border-slate-700 p-12 text-center">
                <GraduationCap className="mx-auto mb-3 text-slate-600" size={40} />
                <p className="text-slate-300">Nenhuma turma com inscrições abertas no momento. Volte em breve!</p>
              </div>
            ) : (
              <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
                {turmas.map((t) => <CardTurma key={t.id} t={t} />)}
              </div>
            )}
          </div>
        </section>
      )}

      {vendasEad && cursosLivres.length > 0 && (
        <section id="cursos-livres" className="mx-auto max-w-6xl scroll-mt-20 px-4 py-16">
          <h2 className="text-3xl font-extrabold text-white">Cursos livres</h2>
          <p className="mt-1 text-slate-400">Comece quando quiser, sem turma e no seu ritmo.</p>
          <div className="mt-8 grid gap-6 md:grid-cols-2 lg:grid-cols-3">
            {cursosLivres.map((cl) => <CardCursoLivre key={cl.id} c={cl} />)}
          </div>
        </section>
      )}

      {mostrarNovidades && <Novidades titulo={c!.novidades.titulo} subtitulo={c!.novidades.subtitulo} />}

      {mostrarSobre && (
        <section id="sobre" className="mx-auto max-w-4xl scroll-mt-20 px-4 py-16">
          <h2 className="text-3xl font-extrabold text-white">{c!.sobre.titulo}</h2>
          <p className="mt-4 whitespace-pre-line text-lg leading-relaxed text-slate-300">{c!.sobre.texto}</p>
        </section>
      )}

      <footer id="contato" className="scroll-mt-20 border-t border-slate-800 py-10 text-center text-sm text-slate-400">
        {temContato && (
          <ul className="mx-auto mb-6 flex max-w-4xl flex-wrap justify-center gap-x-8 gap-y-3 px-4">
            {contato!.whatsapp.trim() && (
              <li><a href={`https://wa.me/${numeroWhatsapp(contato!.whatsapp)}`} target="_blank" rel="noreferrer" className="inline-flex items-center gap-2 hover:text-white"><MessageCircle size={16} className="text-nexus-yellow" /> {contato!.whatsapp}</a></li>
            )}
            {contato!.telefone.trim() && (
              <li><a href={`tel:${soDigitos(contato!.telefone)}`} className="inline-flex items-center gap-2 hover:text-white"><Phone size={16} className="text-nexus-yellow" /> {contato!.telefone}</a></li>
            )}
            {contato!.email.trim() && (
              <li><a href={`mailto:${contato!.email.trim()}`} className="inline-flex items-center gap-2 hover:text-white"><Mail size={16} className="text-nexus-yellow" /> {contato!.email}</a></li>
            )}
            {contato!.endereco.trim() && (
              <li className="inline-flex items-center gap-2"><MapPin size={16} className="text-nexus-yellow" /> {contato!.endereco}</li>
            )}
          </ul>
        )}
        <p className="text-xs text-slate-500"><RodapeMarca /></p>
      </footer>
    </div>
  );
};
