import React, { useEffect, useRef, useState } from 'react';
import { Globe2, Loader2, Pin } from 'lucide-react';
import { Avatar } from '@/features/chat/components/Avatar';
import { rotuloPerfil } from '@/features/chat/utils';
import { PostPublico, feedApi, tempoRelativo } from '@/features/comunicacao/api';
import { CartaoLink } from '@/features/comunicacao/components/CartaoLink';
import { ConteudoHtml } from '@/features/comunicacao/components/ConteudoHtml';
import { GaleriaMidias } from '@/features/comunicacao/components/GaleriaMidias';
import { urlArquivo } from '@/lib/uploadDireto';

const POR_PAGINA = 6;

/** Mesmo visual do cartão do feed (FeedPostCard), só leitura: sem curtir, comentar ou compartilhar. */
const CartaoNovidade: React.FC<{ p: PostPublico }> = ({ p }) => {
  const [expandido, setExpandido] = useState(false);
  const [longo, setLongo] = useState(false);
  const corpo = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (corpo.current && !expandido) setLongo(corpo.current.scrollHeight > corpo.current.clientHeight + 4);
  }, [p.conteudo_html, expandido]);

  return (
    <article className={`overflow-hidden rounded-2xl border bg-slate-900/70 pb-4 ${p.fixado ? 'border-nexus-yellow/40' : 'border-slate-800'}`}>
      {p.fixado && (
        <p className="flex items-center gap-1.5 border-b border-slate-800 bg-nexus-yellow/5 px-4 py-1.5 text-[11px] font-semibold text-nexus-yellow">
          <Pin size={12} /> Publicação fixada
        </p>
      )}
      <header className="flex items-start gap-3 px-4 pt-4">
        {/* URL absoluta: o Avatar mostra como <img> direto (rota pública), com as iniciais se falhar. */}
        <Avatar nome={p.autor_nome} fotoUrl={p.autor_foto
          ? new URL(urlArquivo(`/comunicacao/feed/publico/${p.id}/foto-autor?v=${encodeURIComponent(p.autor_foto)}`), window.location.href).href
          : null} />
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-semibold text-white">{p.autor_nome}</p>
          {p.autor_perfil && <p className="text-xs text-slate-400">{rotuloPerfil(p.autor_perfil)}</p>}
          <p className="mt-0.5 flex flex-wrap items-center gap-1 text-[11px] text-slate-500">
            <time dateTime={p.criado_em}>{tempoRelativo(p.criado_em)}</time>
            <span>·</span>
            <span className="inline-flex items-center gap-1"><Globe2 size={11} /> Todos</span>
          </p>
        </div>
      </header>

      {p.conteudo_html && (
        <div className="px-4 pt-3">
          <div ref={corpo} className={expandido ? '' : 'max-h-[9.5rem] overflow-hidden'}>
            <ConteudoHtml html={p.conteudo_html} />
          </div>
          {!expandido && longo && (
            <button type="button" onClick={() => setExpandido(true)} className="mt-1 text-xs font-semibold text-slate-400 hover:text-slate-200">
              …ver mais
            </button>
          )}
        </div>
      )}

      {(p.midias.length > 0 || p.links.length > 0) && (
        <div className="space-y-2 px-4 pt-3">
          <GaleriaMidias midias={p.midias} />
          {p.links.map((l) => <CartaoLink key={l.url} link={l} />)}
        </div>
      )}
    </article>
  );
};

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
    <section id="novidades" className="mx-auto max-w-2xl scroll-mt-20 px-4 py-16">
      <h2 className="text-3xl font-extrabold text-white">{titulo}</h2>
      {subtitulo && <p className="mt-1 text-slate-400">{subtitulo}</p>}
      <div className="mt-8 space-y-4">
        {posts.map((p) => <CartaoNovidade key={p.id} p={p} />)}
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
