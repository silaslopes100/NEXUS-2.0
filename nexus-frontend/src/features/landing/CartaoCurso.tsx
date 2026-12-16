import React from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, GraduationCap } from 'lucide-react';
import { urlArquivo } from '@/lib/uploadDireto';
import { Surgir } from './Surgir';

export interface DadosCartaoCurso {
  id: string;
  capa?: string | null;
  /** Etiquetas sobre a foto, à esquerda. */
  etiquetas: string[];
  /** Etiqueta à direita; `urgente` usa a cor de destaque. */
  aviso?: { texto: string; urgente?: boolean };
  titulo: string;
  subtitulo?: string;
  descricao?: string | null;
  detalhes: string[];
  rotuloPreco: string;
  preco: string;
  botao: string;
  /** Nome completo do botão para leitores de tela (contém o texto visível). */
  rotuloBotao?: string;
  /** Sem destino (ex.: turma lotada), o botão vira só um aviso. */
  para?: string;
}

const etiqueta = 'rounded-full border px-3 py-1 text-xs font-medium';
const etiquetaVidro = `${etiqueta} border-on-accent/30 bg-black/60 text-on-accent backdrop-blur-sm`;

const CartaoCurso: React.FC<{ c: DadosCartaoCurso; largo: boolean; fundo: string }> = ({ c, largo, fundo }) => (
  <article className={`inclina flex h-full flex-col gap-1 rounded-[1.75rem] border border-slate-800 p-3 shadow-[0_8px_24px_rgba(15,23,42,0.1)] ${fundo} ${largo ? 'md:grid md:grid-cols-2 md:gap-4' : ''}`}>
    <div className={`relative aspect-[4/3] overflow-hidden rounded-2xl ${c.capa ? '' : 'bg-gradient-to-br from-nexus-blue-deep to-ink'}`}>
      {c.capa ? (
        <img src={urlArquivo(c.capa)} alt="" loading="lazy" className="h-full w-full object-cover" />
      ) : (
        <GraduationCap size={72} strokeWidth={1.25} aria-hidden="true" className="absolute inset-0 m-auto text-on-accent/30" />
      )}
      <div className="absolute inset-x-3 top-3 flex items-start justify-between gap-2">
        <div className="flex flex-wrap gap-1.5">
          {c.etiquetas.map((t) => <span key={t} className={etiquetaVidro}>{t}</span>)}
        </div>
        {c.aviso && (
          <span className={`shrink-0 ${c.aviso.urgente ? `${etiqueta} border-transparent bg-nexus-yellow font-semibold text-ink` : etiquetaVidro}`}>{c.aviso.texto}</span>
        )}
      </div>
    </div>
    <div className={`flex min-w-0 flex-1 flex-col p-3 ${largo ? 'md:p-6' : ''}`}>
      <h3 className={`break-words font-display text-2xl font-semibold leading-tight tracking-tight text-white ${largo ? 'md:text-4xl' : ''}`}>{c.titulo}</h3>
      {c.subtitulo && <p className="mt-1 text-sm font-medium text-slate-300">{c.subtitulo}</p>}
      {c.descricao && <p className={`mt-3 line-clamp-2 text-sm leading-relaxed text-slate-400 ${largo ? 'md:line-clamp-5 md:text-base' : ''}`}>{c.descricao}</p>}
      {c.detalhes.length > 0 && <p className="mt-3 text-xs text-slate-400">{c.detalhes.join(' · ')}</p>}
      <div className="mt-auto flex flex-wrap items-end justify-between gap-x-2 gap-y-3 pt-5">
        <div>
          <p className="text-xs text-slate-400">{c.rotuloPreco}</p>
          <p className="whitespace-nowrap text-2xl font-extrabold text-white">{c.preco}</p>
        </div>
        {c.para ? (
          <Link to={c.para} aria-label={c.rotuloBotao}
            className="group inline-flex min-h-11 items-center gap-2.5 whitespace-nowrap rounded-full bg-nexus-yellow py-1 pl-4 pr-1 text-sm font-bold text-ink hover:bg-nexus-yellow-hover">
            {c.botao}
            <span aria-hidden="true" className="flex h-9 w-9 items-center justify-center rounded-full bg-on-accent transition-transform group-hover:translate-x-0.5">
              <ArrowRight size={16} />
            </span>
          </Link>
        ) : (
          <span className="inline-flex min-h-11 items-center rounded-full border border-slate-700 px-5 text-sm font-bold text-slate-400">{c.botao}</span>
        )}
      </div>
    </div>
  </article>
);

/** Inclina o cartão alguns graus na direção do mouse (CSS em index.css, `.inclina`). */
const inclinar = (max: number) => (e: React.PointerEvent<HTMLElement>) => {
  if (e.pointerType !== 'mouse') return;
  const r = e.currentTarget.getBoundingClientRect();
  e.currentTarget.style.setProperty('--ix', `${((e.clientY - r.top) / r.height - 0.5) * -2 * max}deg`);
  e.currentTarget.style.setProperty('--iy', `${((e.clientX - r.left) / r.width - 0.5) * 2 * max}deg`);
};
const endireitar = (e: React.PointerEvent<HTMLElement>) => {
  e.currentTarget.style.removeProperty('--ix');
  e.currentTarget.style.removeProperty('--iy');
};

/**
 * Cartões de turmas e cursos. Um só: cartão largo. No computador, cada linha de 3 é preenchida na
 * ordem centro, esquerda, direita; a última linha incompleta fica centralizada.
 */
export const GradeCursos: React.FC<{ cursos: DadosCartaoCurso[]; fundo: string }> = ({ cursos, fundo }) => {
  const largo = cursos.length === 1;
  return (
    <ul className="mt-8 flex flex-wrap justify-center gap-6">
      {cursos.map((c, i) => (
        <li key={c.id} onPointerMove={inclinar(largo ? 2 : 4)} onPointerLeave={endireitar}
          style={{ '--ordem': i - (i % 3) + [1, 0, 2][i % 3] } as React.CSSProperties}
          className={`w-full ${largo ? '' : 'md:w-[calc((100%-1.5rem)/2)] lg:order-[var(--ordem)] lg:w-[calc((100%-3rem)/3)]'}`}>
          <Surgir atraso={(i % 3) * 0.1} className="h-full"><CartaoCurso c={c} largo={largo} fundo={fundo} /></Surgir>
        </li>
      ))}
    </ul>
  );
};
