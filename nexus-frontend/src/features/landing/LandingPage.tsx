import React, { useEffect, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { AlertCircle, ArrowRight, GraduationCap, Loader2 } from 'lucide-react';
import { mensagemErro } from '@/features/comunicacao/api';
import { AvisoCookies } from '@/components/AvisoCookies';
import { CabecalhoPublico } from '@/features/ead_vendas/components/CabecalhoPublico';
import { CursoLivreVitrine, TurmaVitrine, brl, dataBr, vitrineApi } from '@/features/ead_vendas/api';
import { urlArquivo } from '@/lib/uploadDireto';
import { useInstalacaoStore, useModuloAtivo } from '@/stores/instalacaoStore';
import { LandingConteudo, landingApi } from './api';
import { DadosCartaoCurso, GradeCursos } from './CartaoCurso';
import { Destaques } from './Destaques';
import { ICONES_LANDING } from './icones';
import { LoginPopup } from './LoginPopup';
import { Novidades } from './Novidades';
import { RodapePublico } from './RodapePublico';
import { Surgir } from './Surgir';
import { TituloSecao } from './TituloSecao';

const contar = (n: number, um: string, varios: string) => `${n} ${n === 1 ? um : varios}`;

const cartaoTurma = (t: TurmaVitrine): DadosCartaoCurso => {
  const lotada = t.vagas_restantes === 0;
  const ultimas = t.vagas_restantes != null && t.vagas_restantes > 0 && t.vagas_restantes <= 10;
  const inicio = t.data_inicio ? `Início ${dataBr(t.data_inicio)}` : 'Início imediato';
  return {
    id: t.id,
    capa: t.capa_url,
    etiquetas: [t.codigo || 'Turma EAD', '100% online'],
    aviso: lotada ? { texto: 'Vagas esgotadas' }
      : ultimas ? { texto: t.vagas_restantes === 1 ? 'Última vaga' : `Últimas ${t.vagas_restantes} vagas`, urgente: true } : undefined,
    titulo: t.nome,
    subtitulo: t.curso_nome,
    descricao: t.curso_descricao,
    detalhes: [inicio, contar(t.total_disciplinas, 'disciplina', 'disciplinas'), ...(t.semestres ? [contar(t.semestres, 'semestre', 'semestres')] : []), 'Matrícula gratuita'],
    rotuloPreco: 'Por disciplina',
    preco: brl(t.valor_minimo ?? 45),
    botao: lotada ? 'Turma lotada' : 'Matricule-se',
    rotuloBotao: `Matricule-se na ${t.nome}`,
    para: lotada ? undefined : `/matricula-ead/${t.id}`,
  };
};

const cartaoCursoLivre = (c: CursoLivreVitrine): DadosCartaoCurso => {
  const porDisciplina = c.modo_venda === 'disciplina';
  return {
    id: c.id,
    capa: c.capa_url,
    etiquetas: ['Curso livre', '100% online'],
    titulo: c.nome,
    descricao: c.descricao,
    detalhes: [contar(c.total_disciplinas, 'disciplina', 'disciplinas'), ...(c.carga_horaria_total ? [`${c.carga_horaria_total}h`] : []), 'Sem turma'],
    rotuloPreco: porDisciplina ? 'Por disciplina' : 'Pagamento único',
    preco: brl((porDisciplina ? c.valor_minimo : c.valor_ead) ?? 0),
    botao: 'Ver curso',
    rotuloBotao: `Ver curso: ${c.nome}`,
    para: `/curso-livre/${c.id}`,
  };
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
          <div className="relative mx-auto flex w-full max-w-6xl flex-col gap-8 px-4 pb-16 pt-12 sm:pt-16 lg:pt-20">
            {c ? (
              <Surgir className="flex flex-col gap-8">
                <h1 className="max-w-4xl font-display text-4xl font-medium leading-[1.12] tracking-tight sm:text-6xl lg:text-7xl">
                  {c.destaque.titulo} <span className="text-[rgb(var(--destaque))]">{c.destaque.titulo_destaque}</span>
                </h1>
                <div className="max-w-xl">
                  {c.destaque.subtitulo && (
                    <p className="text-justify text-lg leading-relaxed text-on-accent/90">{c.destaque.subtitulo.split('{preco}').join(preco)}</p>
                  )}
                  {/* Os botões dividem a largura do parágrafo; `empty:hidden` tira o espaço quando não há nenhum. */}
                  <div className="mt-6 flex flex-wrap gap-3 empty:hidden">
                    {mostrarTurmas && c.destaque.botao && (
                      <a href="#turmas" className="flex min-h-12 flex-1 items-center justify-center gap-2 whitespace-nowrap rounded-full bg-nexus-yellow px-6 text-sm font-bold text-ink hover:bg-nexus-yellow-hover">
                        {c.destaque.botao} <ArrowRight size={16} />
                      </a>
                    )}
                    {c.destaque.mostrar_entrar !== false && (
                      <a href="#entrar" className="flex min-h-12 flex-1 items-center justify-center whitespace-nowrap rounded-full bg-on-accent px-6 text-sm font-bold text-ink hover:bg-on-accent/85">
                        Acessar minha conta
                      </a>
                    )}
                  </div>
                </div>
              </Surgir>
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
              <Surgir key={i} atraso={i * 0.1}>
                <div className="flex items-end justify-between border-b border-dashed border-slate-600 pb-4">
                  <span className="font-display text-5xl font-medium tracking-tight text-white">{i + 1}</span>
                  <Icone size={22} className="text-nexus-yellow" aria-hidden="true" />
                </div>
                <p className="mt-4 font-semibold text-white">{p.titulo}</p>
                <p className="mt-1 text-sm leading-relaxed text-slate-400">{p.texto}</p>
              </Surgir>
            );
          })}
        </section>
      )}

      {mostrarTurmas && (
        <section id="turmas" className="mx-auto max-w-6xl scroll-mt-20 px-4 py-8 lg:py-10">
          <Surgir><TituloSecao titulo={c?.turmas.titulo ?? 'Turmas EAD abertas'} subtitulo={c?.turmas.subtitulo} /></Surgir>
          <div>
            {erro ? (
              <p role="alert" className="mt-8 flex items-center gap-2 rounded-xl border border-red-500/30 bg-red-500/10 p-4 text-sm text-red-200">
                <AlertCircle size={18} /> {erro}
              </p>
            ) : !turmas ? (
              <div className="flex justify-center py-16 text-blue-400"><Loader2 className="animate-spin" /></div>
            ) : turmas.length === 0 ? (
              <div className="mt-8 rounded-3xl border border-dashed border-slate-700 p-12 text-center">
                <GraduationCap className="mx-auto mb-3 text-slate-600" size={40} />
                <p className="text-slate-300">Nenhuma turma com inscrições abertas no momento. Volte em breve!</p>
              </div>
            ) : (
              <GradeCursos cursos={turmas.map(cartaoTurma)} fundo="bg-slate-900" />
            )}
          </div>
        </section>
      )}

      {destaques.length > 0 && <Destaques titulo={c!.destaques!.titulo} itens={destaques} />}

      {temCursos && (
        <section id="cursos-livres" className="mx-auto max-w-6xl scroll-mt-20 px-4 py-8 lg:py-10">
          <Surgir className="rounded-[2rem] border border-slate-800 bg-slate-900 p-4 sm:p-8">
            <TituloSecao titulo="Cursos livres" subtitulo="Comece quando quiser, sem turma e no seu ritmo." />
            <GradeCursos cursos={cursosLivres.map(cartaoCursoLivre)} fundo="bg-nexus-page [html:not([data-theme='light'])_&]:bg-slate-800/60" />
          </Surgir>
        </section>
      )}

      {mostrarNovidades && <Novidades titulo={c!.novidades.titulo} subtitulo={c!.novidades.subtitulo} />}

      {mostrarSobre && (
        <section id="sobre" className="mx-auto max-w-6xl scroll-mt-20 px-4 py-8 lg:py-10">
          <Surgir>
            <TituloSecao titulo={c!.sobre.titulo} />
            <p className="mt-6 max-w-3xl whitespace-pre-line text-justify text-lg leading-relaxed text-slate-300">{c!.sobre.texto}</p>
          </Surgir>
        </section>
      )}

      <RodapePublico contato={contato} temContato={temContato} temTurmas={mostrarTurmas} temCursos={temCursos} temFeed={feedAtivo} />

      <AvisoCookies />
      {hash === '#entrar' && <LoginPopup onFechar={fecharLogin} temTurmas={mostrarTurmas} />}
    </div>
  );
};
