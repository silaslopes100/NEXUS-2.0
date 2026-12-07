import React, { useEffect, useState } from 'react';
import { Loader2, Pin } from 'lucide-react';
import { PostPublico, feedApi } from '@/features/comunicacao/api';
import { CartaoLink } from '@/features/comunicacao/components/CartaoLink';
import { ConteudoHtml } from '@/features/comunicacao/components/ConteudoHtml';
import { GaleriaMidias } from '@/features/comunicacao/components/GaleriaMidias';

const POR_PAGINA = 6;
const dataLonga = (iso: string) => new Date(iso).toLocaleDateString('pt-BR', { day: '2-digit', month: 'long', year: 'numeric' });

/** Posts do feed que o Admin marcou para a página inicial (só leitura). Sem posts, a seção não aparece. */
export const Novidades: React.FC<{ titulo: string; subtitulo: string }> = ({ titulo, subtitulo }) => {
  const [posts, setPosts] = useState<PostPublico[]>([]);
  const [cursor, setCursor] = useState<string | null>(null);
  const [carregando, setCarregando] = useState(false);

  const carregar = async (depois?: string | null) => {
    setCarregando(true);
    try {
      const pagina = await feedApi.publico(depois, POR_PAGINA);
      setPosts((atuais) => (depois ? [...atuais, ...pagina.itens] : pagina.itens));
      setCursor(pagina.proximo_cursor ?? null);
    } catch {
      /* seção acessória: sem posts, ela simplesmente não aparece */
    } finally {
      setCarregando(false);
    }
  };

  useEffect(() => {
    void carregar();
  }, []);

  if (!posts.length) return null;

  return (
    <section id="novidades" className="mx-auto max-w-6xl scroll-mt-20 px-4 py-16">
      <h2 className="text-3xl font-extrabold text-white">{titulo}</h2>
      {subtitulo && <p className="mt-1 text-slate-400">{subtitulo}</p>}
      <div className="mt-8 grid items-start gap-6 md:grid-cols-2">
        {posts.map((p) => (
          <article key={p.id} className={`space-y-3 overflow-hidden rounded-2xl border bg-slate-900/70 p-5 ${p.fixado ? 'border-nexus-yellow/40' : 'border-slate-800'}`}>
            <p className="flex items-center gap-2 text-xs text-slate-500">
              {p.fixado && <Pin size={12} className="text-nexus-yellow" aria-label="Destaque" />}
              <time dateTime={p.criado_em}>{dataLonga(p.criado_em)}</time>
            </p>
            <ConteudoHtml html={p.conteudo_html} className="text-base" />
            <GaleriaMidias midias={p.midias} />
            {p.links.map((l) => <CartaoLink key={l.url} link={l} />)}
          </article>
        ))}
      </div>
      {cursor && (
        <div className="mt-8 text-center">
          <button type="button" onClick={() => void carregar(cursor)} disabled={carregando}
            className="inline-flex items-center gap-2 rounded-2xl border border-slate-700 px-6 py-3 text-sm font-semibold text-slate-200 hover:border-nexus-yellow/60 hover:text-white disabled:opacity-50">
            {carregando && <Loader2 size={16} className="animate-spin" />} Ver mais
          </button>
        </div>
      )}
    </section>
  );
};
