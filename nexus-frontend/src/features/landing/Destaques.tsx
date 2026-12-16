import React, { useRef, useState } from 'react';
import { ChevronLeft, ChevronRight } from 'lucide-react';
import { VideoEmbed } from '@/features/comunicacao/components/CartaoLink';
import { urlArquivo } from '@/lib/uploadDireto';
import { useConsentimentoStore } from '@/stores/consentimentoStore';
import type { ItemDestaque } from './api';
import { TituloSecao } from './TituloSecao';

const temMidia = (i: ItemDestaque) => !!i.arquivo || !!(i.embed_tipo && i.embed_id);

const Midia: React.FC<{ item: ItemDestaque }> = ({ item }) => {
  const externo = useConsentimentoStore((s) => s.escolha !== 'todos');
  const descricao = item.titulo || item.nome;
  if (item.arquivo?.mime.startsWith('video/')) {
    return (
      <video src={urlArquivo(item.arquivo.url)} controls playsInline preload="metadata" aria-label={descricao || 'Vídeo'}
        className="max-h-[30rem] w-full self-center rounded-2xl bg-black" />
    );
  }
  if (item.arquivo) {
    return (
      <img src={urlArquivo(item.arquivo.url)} alt={item.nome || item.titulo} loading="lazy"
        className="aspect-[4/3] w-full rounded-2xl object-cover md:aspect-auto md:h-full md:max-h-[30rem]" />
    );
  }
  return (
    <div className="w-full self-center">
      <VideoEmbed tipo={item.embed_tipo!} id={item.embed_id!} titulo={descricao} externo={externo} />
    </div>
  );
};

const Cartao: React.FC<{ item: ItemDestaque }> = ({ item }) => (
  <article className={`grid h-full gap-6 rounded-[2rem] bg-slate-900 p-4 shadow-[0_16px_40px_rgba(15,23,42,0.12)] md:p-5 ${temMidia(item) ? 'md:grid-cols-2' : ''}`}>
    <div className="flex min-w-0 flex-col justify-between gap-8 p-2 md:min-h-[22rem] md:p-4 lg:min-h-[26rem]">
      {item.titulo && (
        <h3 className="break-words font-display text-3xl font-semibold leading-tight tracking-tight text-white lg:text-5xl">{item.titulo}</h3>
      )}
      <div className="mt-auto">
        {item.citacao && (
          <blockquote className="font-serif text-lg leading-relaxed text-slate-200 lg:text-xl">
            <span aria-hidden="true" className="block h-8 text-6xl leading-none text-white">“</span>
            <p className="whitespace-pre-line break-words">{item.citacao}</p>
          </blockquote>
        )}
        {(item.nome || item.cargo) && (
          <p className="mt-5 flex flex-wrap gap-2 text-xs font-medium text-slate-200">
            {[item.nome, item.cargo].filter(Boolean).map((t, i) => (
              <span key={i} className="rounded-full border border-slate-700 px-3 py-1.5">{t}</span>
            ))}
          </p>
        )}
      </div>
    </div>
    {temMidia(item) && <div className="order-first flex min-w-0 md:order-none"><Midia item={item} /></div>}
  </article>
);

const botao = 'flex h-11 w-11 items-center justify-center rounded-full border border-slate-700 bg-slate-900 text-white hover:border-slate-500 disabled:opacity-40';

/** Destaques editados pelo Admin (depoimentos, resultados), em carrossel de rolagem nativa quando há mais de um. */
export const Destaques: React.FC<{ titulo: string; itens: ItemDestaque[] }> = ({ titulo, itens }) => {
  const lista = useRef<HTMLUListElement>(null);
  const [atual, setAtual] = useState(0);

  /** Distância entre o início de um cartão e o do próximo. */
  const passo = () => {
    const [a, b] = Array.from(lista.current?.children ?? []) as HTMLElement[];
    return a && b ? b.offsetLeft - a.offsetLeft : 1;
  };
  const ir = (i: number) =>
    lista.current?.scrollTo({
      left: i * passo(),
      behavior: window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth',
    });

  return (
    <section id="destaques" aria-label={titulo || 'Destaques'} className="fundo-suave my-8 scroll-mt-20 py-12 lg:my-10 lg:py-16">
      {titulo && <div className="mx-auto mb-8 max-w-6xl px-4"><TituloSecao titulo={titulo} /></div>}
      {itens.length > 1 ? (
        <>
          {/* --cartao: largura do cartão; o recuo lateral centraliza o primeiro e o último. */}
          <ul ref={lista} tabIndex={0} aria-label="Cartões de destaque"
            onScroll={(e) => setAtual(Math.round(e.currentTarget.scrollLeft / passo()))}
            className="rolagem-sem-barra relative flex snap-x snap-mandatory gap-4 overflow-x-auto px-[calc((100%-var(--cartao))/2)] pb-10 [--cartao:min(86vw,70rem)] lg:gap-6">
            {itens.map((item, i) => (
              <li key={i} className="w-[var(--cartao)] shrink-0 snap-center"><Cartao item={item} /></li>
            ))}
          </ul>
          <div className="flex items-center justify-center gap-4">
            <button type="button" aria-label="Destaque anterior" disabled={atual === 0} onClick={() => ir(atual - 1)} className={botao}><ChevronLeft size={20} /></button>
            <span aria-live="polite" className="text-sm tabular-nums text-slate-300">{atual + 1} de {itens.length}</span>
            <button type="button" aria-label="Próximo destaque" disabled={atual >= itens.length - 1} onClick={() => ir(atual + 1)} className={botao}><ChevronRight size={20} /></button>
          </div>
        </>
      ) : (
        <div className="mx-auto max-w-6xl px-4"><Cartao item={itens[0]} /></div>
      )}
    </section>
  );
};
