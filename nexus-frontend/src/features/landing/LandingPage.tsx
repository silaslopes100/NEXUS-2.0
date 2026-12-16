import React, { useEffect, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  AlertCircle, ArrowRight, BookOpen, CalendarDays, GraduationCap, Laptop, Loader2,
} from 'lucide-react';
import { mensagemErro } from '@/features/comunicacao/api';
import { AvisoCookies } from '@/components/AvisoCookies';
import { CabecalhoPublico } from '@/features/ead_vendas/components/CabecalhoPublico';
import { CursoLivreVitrine, TurmaVitrine, brl, dataBr, vitrineApi } from '@/features/ead_vendas/api';
import { urlArquivo } from '@/lib/uploadDireto';
import { useInstalacaoStore, useModuloAtivo } from '@/stores/instalacaoStore';
import { LandingConteudo, landingApi } from './api';
import { Destaques } from './Destaques';
import { ICONES_LANDING } from './icones';
import { LoginPopup } from './LoginPopup';
import { Novidades } from './Novidades';
import { RodapePublico } from './RodapePublico';
import { TituloSecao } from './TituloSecao';

/** Capa do curso (decorativa: o nome vem logo abaixo). Curso sem capa não mostra nada. */
const Capa: React.FC<{ url?: string | null }> = ({ url }) =>
  url ? <img src={urlArquivo(url)} alt="" loading="lazy" className="aspect-video w-full object-cover" /> : null;

const CardTurma: React.FC<{ t: TurmaVitrine }> = ({ t }) => {
  const ultimas = t.vagas_restantes != null && t.vagas_restantes > 0 && t.vagas_restantes <= 10;
  const lotada = t.vagas_restantes === 0;
  return (
    <article className="group flex flex-col overflow-hidden rounded-3xl border border-slate-800 bg-slate-900 transition-colors hover:border-slate-600">
      <Capa url={t.capa_url} />
      <div className="p-6 pb-0">
        <div className="flex items-start justify-between gap-3">
          <span className="rounded-full bg-slate-800 px-3 py-1 text-xs font-medium text-slate-200">
            {t.codigo || 'Turma EAD'}
          </span>
          {lotada ? (
            <span className="rounded-full bg-red-500/20 px-3 py-1 text-[11px] font-bold text-red-200">Vagas esgotadas</span>
          ) : ultimas ? (
            <span className="rounded-full bg-amber-500/20 px-3 py-1 text-[11px] font-bold text-amber-200">
              Últimas {t.vagas_restantes} vagas
            </span>
          ) : null}
        </div>
        <h3 className="mt-6 font-display text-2xl font-semibold tracking-tight text-white">{t.nome}</h3>
        <p className="mt-1 text-sm font-medium text-slate-400">{t.curso_nome}</p>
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
        <div className="mt-auto flex items-end justify-between gap-3 border-t border-dashed border-slate-700 pt-4">
          <div>
            <p className="text-xs text-slate-400">Matrícula gratuita</p>
            <p className="text-sm text-slate-300">
              <span className="text-2xl font-extrabold text-white">{brl(t.valor_minimo ?? 45)}</span> / disciplina
            </p>
          </div>
        </div>
        <Link to={`/matricula-ead/${t.id}`}
          className={`inline-flex items-center justify-center gap-2 rounded-full px-5 py-3.5 text-sm font-bold transition ${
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
    <article className="group flex flex-col overflow-hidden rounded-3xl border border-slate-800 bg-slate-900 shadow-[0_8px_24px_rgba(15,23,42,0.1)] [html:not([data-theme='light'])_&]:bg-slate-800/60 transition-colors hover:border-slate-600">
      <Capa url={c.capa_url} />
      <div className="p-6 pb-0">
        <span className="rounded-full bg-slate-800 px-3 py-1 text-xs font-medium text-slate-200">Curso livre</span>
        <h3 className="mt-6 font-display text-2xl font-semibold tracking-tight text-white">{c.nome}</h3>
      </div>
      <div className="flex flex-1 flex-col gap-4 p-6">
        {c.descricao && <p className="line-clamp-3 text-sm text-slate-400">{c.descricao}</p>}
        <ul className="grid grid-cols-2 gap-3 text-xs text-slate-300">
          <li className="flex items-center gap-2"><BookOpen size={14} className="text-nexus-yellow" /> {c.total_disciplinas} disciplinas</li>
          {c.carga_horaria_total ? <li className="flex items-center gap-2"><CalendarDays size={14} className="text-nexus-yellow" /> {c.carga_horaria_total}h</li> : null}
          <li className="flex items-center gap-2"><Laptop size={14} className="shrink-0 text-nexus-yellow" /> 100% online, sem turma</li>
        </ul>
        <div className="mt-auto border-t border-dashed border-slate-700 pt-4">
          <p className="text-xs text-slate-400">{porDisciplina ? 'Por disciplina' : 'Pagamento único'}</p>
          <p className="text-sm text-slate-300">
            <span className="text-2xl font-extrabold text-white">{brl((porDisciplina ? c.valor_minimo : c.valor_ead) ?? 0)}</span>
            {porDisciplina && ' / disciplina'}
          </p>
        </div>
        <Link to={`/curso-livre/${c.id}`}
          className="inline-flex items-center justify-center gap-2 rounded-full bg-nexus-yellow px-5 py-3.5 text-sm font-bold text-ink transition hover:bg-nexus-yellow-hover group-hover:gap-3">
          Conheça o curso <ArrowRight size={16} />
        </Link>
      </div>
    </article>
  );
};

/**
 * Página inicial pública: apresentação da instituição (texto do Admin), login em pop-up (#entrar)
 * e as Turmas EAD abertas para matrícula (com o módulo de vendas EAD ativo).
 */
export const LandingPage: React.FC = () => {
  const vendasEad = useModuloAtivo('ead_vendas');
  const feedAtivo = useModuloAtivo('comunicacao');
  // undefined = carregando; null = falhou (a página segue com login e turmas, sem os textos).
  const [conteudo, setConteudo] = useState<LandingConteudo | null | undefined>(undefined);
  const [turmas, setTurmas] = useState<TurmaVitrine[] | null>(null);
  const [cursosLivres, setCursosLivres] = useState<CursoLivreVitrine[]>([]);
  const [erro, setErro] = useState<string | null>(null);
  const { hash, pathname, search } = useLocation();
  const navigate = useNavigate();
  // O endereço é quem abre e fecha o login: assim o botão Voltar e qualquer link #entrar funcionam.
  const fecharLogin = () => navigate(pathname + search, { replace: true });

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
  const destaques = c?.destaques?.mostrar
    ? c.destaques.itens.filter((i) => i.titulo || i.citacao || i.arquivo || i.embed_id) : [];
  const contato = c?.contato;
  const temContato = !!contato && Object.values(contato).some((v) => v.trim());
  const temCursos = vendasEad && cursosLivres.length > 0;
  const preco = brl(turmas?.length ? Math.min(...turmas.map((t) => t.valor_minimo ?? 45)) : 45);

  const links = [
    ...(mostrarTurmas ? [{ href: '#turmas', rotulo: 'Turmas' }] : []),
    ...(temCursos ? [{ href: '#cursos-livres', rotulo: 'Cursos livres' }] : []),
    ...(mostrarSobre ? [{ href: '#sobre', rotulo: c!.sobre.titulo || 'Sobre' }] : []),
  ];

  return (
    <div className="min-h-screen bg-nexus-page text-slate-100">
      <CabecalhoPublico links={links} entrarHref="#entrar" />

      {/* Banner: sempre escuro, nos dois temas, por isso usa cores fixas (ink/on-accent). */}
      <section className="px-2 pb-8 pt-2 sm:px-3 sm:pt-3 lg:pb-10">
        <div className="relative flex min-h-[34rem] overflow-hidden rounded-[1.75rem] bg-ink text-on-accent lg:min-h-[40rem]">
          {fundos.length > 0 ? (
            <>
              {fundos.map((url, i) => (
                <div key={url} aria-hidden="true"
                  className={`absolute inset-0 bg-cover bg-center transition-opacity duration-1000 ${i === atual ? 'opacity-100' : 'opacity-0'}`}
                  style={{ backgroundImage: `url(${JSON.stringify(url)})` }} />
              ))}
              {/* Escurece a foto para o texto continuar legível. */}
              <div className="absolute inset-0 bg-ink/60" aria-hidden="true" />
            </>
          ) : (
            <div className="absolute inset-0 bg-gradient-to-br from-nexus-blue-deep/70 to-ink" aria-hidden="true" />
          )}
          <div className="relative mx-auto flex w-full max-w-6xl flex-col justify-between gap-12 px-4 pb-16 pt-12 sm:pt-16 lg:pt-20">
            {c ? (
              <>
                <h1 className="max-w-4xl font-display text-4xl font-medium leading-[1.12] tracking-tight sm:text-6xl lg:text-7xl">
                  {c.destaque.titulo} <span className="text-[rgb(var(--destaque))]">{c.destaque.titulo_destaque}</span>
                </h1>
                <div className="max-w-xl">
                  {c.destaque.subtitulo && (
                    <p className="text-justify text-lg leading-relaxed text-on-accent/90">{c.destaque.subtitulo.split('{preco}').join(preco)}</p>
                  )}
                  <div className="mt-6 flex flex-wrap gap-3">
                    {mostrarTurmas && c.destaque.botao && (
                      <a href="#turmas" className="inline-flex min-h-12 items-center gap-2 rounded-full bg-nexus-yellow px-6 text-sm font-bold text-ink hover:bg-nexus-yellow-hover">
                        {c.destaque.botao} <ArrowRight size={16} />
                      </a>
                    )}
                    <a href="#entrar" className="inline-flex min-h-12 items-center rounded-full bg-on-accent px-6 text-sm font-bold text-ink hover:bg-on-accent/85">
                      Acessar minha conta
                    </a>
                  </div>
                </div>
              </>
            ) : c === undefined ? <Loader2 className="animate-spin text-on-accent/60" /> : null}
          </div>
          {fundos.length > 1 && (
            <div className="absolute inset-x-0 bottom-3 flex justify-center">
              {fundos.map((url, i) => (
                <button key={url} type="button" onClick={() => setSlide(i)} aria-label={`Foto ${i + 1} de ${fundos.length}`}
                  aria-current={i === atual} className="group flex h-8 min-w-6 items-center justify-center px-1">
                  <span className={`h-2 rounded-full transition-all ${i === atual ? 'w-6 bg-nexus-yellow' : 'w-2 bg-on-accent/50 group-hover:bg-on-accent'}`} />
                </button>
              ))}
            </div>
          )}
        </div>
      </section>

      {c?.mostrar_passos && c.passos.length > 0 && (
        <section className="mx-auto grid max-w-6xl gap-x-8 gap-y-10 px-4 py-8 sm:grid-cols-2 lg:grid-cols-4 lg:py-10">
          {c.passos.map((p, i) => {
            const Icone = ICONES_LANDING[p.icone]?.icone ?? ICONES_LANDING.estrela.icone;
            return (
              <div key={i}>
                <div className="flex items-end justify-between border-b border-dashed border-slate-600 pb-4">
                  <span className="font-display text-5xl font-medium tracking-tight text-white">{i + 1}</span>
                  <Icone size={22} className="text-nexus-yellow" aria-hidden="true" />
                </div>
                <p className="mt-4 font-semibold text-white">{p.titulo}</p>
                <p className="mt-1 text-sm leading-relaxed text-slate-400">{p.texto}</p>
              </div>
            );
          })}
        </section>
      )}

      {mostrarTurmas && (
        <section id="turmas" className="mx-auto max-w-6xl scroll-mt-20 px-4 py-8 lg:py-10">
          <TituloSecao titulo={c?.turmas.titulo ?? 'Turmas EAD abertas'} subtitulo={c?.turmas.subtitulo} />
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

      {destaques.length > 0 && <Destaques titulo={c!.destaques!.titulo} itens={destaques} />}

      {temCursos && (
        <section id="cursos-livres" className="mx-auto max-w-6xl scroll-mt-20 px-4 py-8 lg:py-10">
          <div className="rounded-[2rem] border border-slate-800 bg-slate-900 p-4 sm:p-8">
            <TituloSecao titulo="Cursos livres" subtitulo="Comece quando quiser, sem turma e no seu ritmo." />
            <div className="mt-8 grid gap-6 md:grid-cols-2 lg:grid-cols-3">
              {cursosLivres.map((cl) => <CardCursoLivre key={cl.id} c={cl} />)}
            </div>
          </div>
        </section>
      )}

      {mostrarNovidades && <Novidades titulo={c!.novidades.titulo} subtitulo={c!.novidades.subtitulo} />}

      {mostrarSobre && (
        <section id="sobre" className="mx-auto max-w-6xl scroll-mt-20 px-4 py-8 lg:py-10">
          <TituloSecao titulo={c!.sobre.titulo} />
          <p className="mt-6 max-w-3xl whitespace-pre-line text-justify text-lg leading-relaxed text-slate-300">{c!.sobre.texto}</p>
        </section>
      )}

      <RodapePublico contato={contato} temContato={temContato} temTurmas={mostrarTurmas} temCursos={temCursos} temFeed={feedAtivo} />

      <AvisoCookies />
      {hash === '#entrar' && <LoginPopup onFechar={fecharLogin} temTurmas={mostrarTurmas} />}
    </div>
  );
};
