import React, { useCallback, useEffect, useRef, useState } from 'react';
import { ChevronLeft, ChevronRight, FileUp, Loader2, Trash2 } from 'lucide-react';
import { erroApi } from '@/features/chat/api';
import { SlideArquivo, aoVivoApi } from '../api';
import { DocumentoSlides, contarPaginas } from '../studio/slides';
import { Painel, botao } from './ui';

interface Props {
  /** Vazio: aula aberta (slides do próprio Admin). */
  turmaId?: string | null;
  documento: DocumentoSlides | null;
  slideAbertoId: string | null;
  pagina: number;
  carregando: boolean;
  onAbrir: (slide: SlideArquivo | null) => void;
  onPagina: (n: number) => void;
}

const Miniatura: React.FC<{ doc: DocumentoSlides; numero: number; ativa: boolean; onClick: () => void }> = ({
  doc,
  numero,
  ativa,
  onClick,
}) => {
  const [src, setSrc] = useState<string | null>(null);
  useEffect(() => {
    let vivo = true;
    doc.miniatura(numero).then((s) => vivo && setSrc(s)).catch(() => undefined);
    return () => {
      vivo = false;
    };
  }, [doc, numero]);
  return (
    <button
      type="button"
      onClick={onClick}
      className={`relative shrink-0 overflow-hidden rounded-lg border-2 ${ativa ? 'border-red-500' : 'border-transparent hover:border-slate-600'}`}
      title={`Página ${numero}`}
    >
      {src ? <img src={src} alt={`Página ${numero}`} className="h-16 w-auto" /> : <div className="h-16 w-24 bg-slate-800" />}
      <span className="absolute bottom-0.5 right-1 rounded bg-black/70 px-1 text-[10px] text-white">{numero}</span>
    </button>
  );
};

export const PainelSlides: React.FC<Props> = ({ turmaId, documento, slideAbertoId, pagina, carregando, onAbrir, onPagina }) => {
  const [lista, setLista] = useState<SlideArquivo[]>([]);
  const [enviando, setEnviando] = useState<number | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const entrada = useRef<HTMLInputElement>(null);
  const tira = useRef<HTMLDivElement>(null);

  const recarregar = useCallback(() => {
    aoVivoApi.slides(turmaId).then(setLista).catch((e) => setErro(erroApi(e, 'Não foi possível listar os slides.')));
  }, [turmaId]);

  useEffect(recarregar, [recarregar]);

  useEffect(() => {
    tira.current?.querySelector(`[title="Página ${pagina}"]`)?.scrollIntoView({ block: 'nearest', inline: 'center' });
  }, [pagina]);

  const enviar = async (arquivo: File) => {
    setErro(null);
    if (arquivo.type !== 'application/pdf') {
      setErro('Envie um arquivo PDF (exporte a apresentação como PDF).');
      return;
    }
    setEnviando(0);
    try {
      const paginas = await contarPaginas(arquivo);
      const novo = await aoVivoApi.enviarSlides(turmaId, arquivo, paginas, setEnviando);
      setLista((l) => [novo, ...l]);
      onAbrir(novo);
    } catch (e) {
      setErro(erroApi(e, 'Não foi possível enviar o PDF.'));
    } finally {
      setEnviando(null);
    }
  };

  const excluir = async (s: SlideArquivo) => {
    if (!window.confirm(`Excluir "${s.nome}"?`)) return;
    try {
      await aoVivoApi.excluirSlides(s.id);
      if (s.id === slideAbertoId) onAbrir(null);
      setLista((l) => l.filter((x) => x.id !== s.id));
    } catch (e) {
      setErro(erroApi(e, 'Não foi possível excluir.'));
    }
  };

  return (
    <Painel
      titulo="Slides (PDF)"
      acao={
        <button type="button" className={botao} disabled={enviando !== null} onClick={() => entrada.current?.click()}>
          {enviando !== null ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileUp className="h-4 w-4" />}
          {enviando !== null ? `${Math.round(enviando)}%` : 'Enviar PDF'}
        </button>
      }
    >
      <input
        ref={entrada}
        type="file"
        accept="application/pdf"
        className="hidden"
        onChange={(e) => {
          const f = e.target.files?.[0];
          e.target.value = '';
          if (f) void enviar(f);
        }}
      />
      {erro && <p className="mb-2 text-xs text-red-400">{erro}</p>}

      {lista.length === 0 ? (
        <p className="text-sm text-slate-500">Nenhum PDF desta turma ainda.</p>
      ) : (
        <ul className="max-h-36 space-y-1 overflow-y-auto">
          {lista.map((s) => (
            <li key={s.id} className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => onAbrir(s)}
                className={`min-w-0 flex-1 truncate rounded-lg px-2 py-1.5 text-left text-sm ${
                  s.id === slideAbertoId ? 'bg-sky-600/20 text-sky-200' : 'text-slate-200 hover:bg-slate-800'
                }`}
                title={s.nome}
              >
                {s.nome}
                {s.paginas ? <span className="ml-1 text-xs text-slate-500">· {s.paginas} p.</span> : null}
              </button>
              <button
                type="button"
                className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-800 hover:text-red-400"
                onClick={() => void excluir(s)}
                aria-label={`Excluir ${s.nome}`}
              >
                <Trash2 className="h-4 w-4" />
              </button>
            </li>
          ))}
        </ul>
      )}

      {carregando && (
        <p className="mt-3 flex items-center gap-2 text-sm text-slate-400">
          <Loader2 className="h-4 w-4 animate-spin" /> Abrindo PDF…
        </p>
      )}
      {documento && !carregando && (
        <div className="mt-3 border-t border-slate-800 pt-3">
          <div className="mb-2 flex items-center justify-between text-sm text-slate-300">
            <button type="button" className={botao} disabled={pagina <= 1} onClick={() => onPagina(pagina - 1)} aria-label="Página anterior">
              <ChevronLeft className="h-4 w-4" />
            </button>
            <span>
              Página {pagina} de {documento.total} <span className="text-xs text-slate-500">(← →)</span>
            </span>
            <button
              type="button"
              className={botao}
              disabled={pagina >= documento.total}
              onClick={() => onPagina(pagina + 1)}
              aria-label="Próxima página"
            >
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>
          <div ref={tira} className="flex gap-2 overflow-x-auto pb-1">
            {Array.from({ length: documento.total }, (_, i) => (
              <Miniatura key={i} doc={documento} numero={i + 1} ativa={i + 1 === pagina} onClick={() => onPagina(i + 1)} />
            ))}
          </div>
        </div>
      )}
    </Painel>
  );
};
