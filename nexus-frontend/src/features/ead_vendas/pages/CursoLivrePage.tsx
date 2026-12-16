import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { AlertCircle, ArrowLeft, BookOpen, Check, Loader2, ShoppingCart } from 'lucide-react';
import { mensagemErro } from '@/features/comunicacao/api';
import { urlArquivo } from '@/lib/uploadDireto';
import { useAuthStore } from '@/stores/authStore';
import { CabecalhoPublico } from '../components/CabecalhoPublico';
import { FormularioInscricao } from '../components/FormularioInscricao';
import { CursoLivreDetalhe, brl, vitrineApi } from '../api';

/** Página pública de um curso livre sem turma: preço único ou por disciplina (abre ao concluir a anterior). */
export const CursoLivrePage: React.FC = () => {
  const { cursoId = '' } = useParams();
  const { isAuthenticated, user } = useAuthStore();
  const [curso, setCurso] = useState<CursoLivreDetalhe | null>(null);
  const [erroCarga, setErroCarga] = useState<string | null>(null);

  useEffect(() => {
    vitrineApi.curso(cursoId).then((c) => { setCurso(c); document.title = `${c.nome} · Curso livre`; })
      .catch((e) => setErroCarga(mensagemErro(e, 'Curso não encontrado.')));
  }, [cursoId]);

  if (erroCarga) {
    return (
      <div className="min-h-screen bg-nexus-page text-slate-100">
        <CabecalhoPublico />
        <div className="mx-auto max-w-xl space-y-4 px-4 py-16 text-center">
          <AlertCircle className="mx-auto text-red-400" size={36} />
          <p className="text-slate-300">{erroCarga}</p>
          <Link to="/inicio#cursos-livres" className="inline-flex items-center gap-1 font-semibold text-nexus-yellow"><ArrowLeft size={15} /> Ver cursos livres</Link>
        </div>
      </div>
    );
  }
  if (!curso) return <div className="flex min-h-screen items-center justify-center bg-nexus-page text-blue-400"><Loader2 className="animate-spin" /></div>;

  const alunoEad = isAuthenticated && !!user?.aluno_ead;
  const logadoOutro = isAuthenticated && !user?.aluno_ead;
  const porDisciplina = curso.modo_venda === 'disciplina';

  return (
    <div className="min-h-screen bg-nexus-page text-slate-100">
      <CabecalhoPublico />

      <section className="relative overflow-hidden border-b border-slate-800 bg-gradient-to-br from-blue-950 via-slate-900 to-slate-950">
        <div className="relative mx-auto max-w-6xl px-4 py-10 md:flex md:items-center md:justify-between md:gap-8">
          <div className="min-w-0">
          <Link to="/inicio#cursos-livres" className="inline-flex items-center gap-1 text-sm text-slate-400 hover:text-white"><ArrowLeft size={14} /> Cursos livres</Link>
          <p className="mt-5 text-xs font-bold uppercase tracking-widest text-nexus-yellow">Curso livre</p>
          <h1 className="mt-1 text-3xl font-extrabold text-white sm:text-4xl">{curso.nome}</h1>
          <div className="mt-5 flex flex-wrap gap-2 text-xs">
            <span className="rounded-full bg-white/10 px-3 py-1.5 text-slate-200"><BookOpen size={12} className="mr-1 inline" />{curso.total_disciplinas} disciplinas</span>
            {curso.carga_horaria_total ? <span className="rounded-full bg-white/10 px-3 py-1.5 text-slate-200">{curso.carga_horaria_total}h</span> : null}
          </div>
          </div>
          {curso.capa_url && <img src={urlArquivo(curso.capa_url)} alt="" className="mt-6 aspect-video w-full shrink-0 rounded-2xl object-cover md:mt-0 md:w-80 lg:w-96" />}
        </div>
      </section>

      <div className="mx-auto grid max-w-6xl gap-8 px-4 py-10 lg:grid-cols-[1fr_400px]">
        <div className="space-y-10">
          {curso.descricao && (
            <section>
              <h2 className="text-xl font-bold text-white">Sobre o curso</h2>
              <p className="mt-2 whitespace-pre-line text-slate-300">{curso.descricao}</p>
            </section>
          )}
          <section className="space-y-3">
            <h2 className="text-xl font-bold text-white">O que você vai estudar</h2>
            <ul className="space-y-2">
              {curso.disciplinas.map((d, i) => (
                <li key={d.id} className="flex items-center gap-4 rounded-2xl border border-slate-800 bg-slate-900/60 p-4">
                  <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-blue-500/15 text-sm font-bold text-blue-200">{i + 1}</span>
                  <div className="min-w-0 flex-1">
                    <p className="truncate font-semibold text-white">{d.nome}</p>
                    <p className="text-[11px] text-slate-400">
                      {d.total_aulas} aulas{d.carga_horaria ? ` · ${d.carga_horaria}h` : ''}
                    </p>
                  </div>
                  {d.valor_ead != null && <span className="shrink-0 text-sm font-bold text-white">{brl(d.valor_ead)}</span>}
                </li>
              ))}
            </ul>
          </section>
        </div>

        <aside className="order-first lg:sticky lg:top-20 lg:order-none lg:self-start">
          <div className="space-y-5 rounded-3xl border border-slate-700 bg-slate-900/90 p-6 shadow-2xl">
            <div>
              {porDisciplina ? (
                <>
                  <p className="text-[11px] font-bold uppercase tracking-wider text-emerald-300">Inscrição gratuita</p>
                  <p className="text-sm text-slate-300">
                    Disciplinas a partir de <span className="text-2xl font-extrabold text-white">{brl(curso.valor_minimo ?? 0)}</span>
                  </p>
                </>
              ) : (
                <>
                  <p className="text-[11px] font-bold uppercase tracking-wider text-emerald-300">Pagamento único</p>
                  <p className="text-3xl font-extrabold text-white">{brl(curso.valor_ead ?? 0)}</p>
                </>
              )}
              <ul className="mt-3 space-y-1.5 text-xs text-slate-300">
                {(porDisciplina
                  ? ['Pague uma disciplina por vez (Pix ou boleto)', 'A próxima abre quando você conclui a anterior', 'Sem turma e sem prazo']
                  : ['Acesso a todas as disciplinas do curso', 'Estude no seu ritmo, sem prazo', 'Pix ou boleto']).map((x) => (
                  <li key={x} className="flex items-start gap-2"><Check size={14} className="mt-0.5 shrink-0 text-emerald-400" /> {x}</li>
                ))}
              </ul>
            </div>

            {alunoEad ? (
              <Link to={`/aluno/compras?curso=${curso.id}`}
                className="flex w-full items-center justify-center gap-2 rounded-2xl bg-nexus-yellow py-4 text-sm font-extrabold text-ink hover:bg-nexus-yellow-hover">
                <ShoppingCart size={16} /> {porDisciplina ? 'Começar o curso' : 'Comprar curso'}
              </Link>
            ) : logadoOutro ? (
              <p className="rounded-xl border border-slate-700 p-4 text-sm text-slate-300">
                Você está conectado com um perfil que não é de aluno EAD. Saia da conta para se inscrever com outro cadastro.
              </p>
            ) : (
              <>
                <p className="text-xs text-slate-400">
                  {porDisciplina ? 'Crie seu cadastro grátis e compre a primeira disciplina na próxima tela.' : 'Crie seu cadastro e finalize o pagamento na próxima tela.'}
                </p>
                <FormularioInscricao alvo={{ curso_id: curso.id }} textoBotao="Inscrever-se" />
              </>
            )}
          </div>
        </aside>
      </div>
    </div>
  );
};
