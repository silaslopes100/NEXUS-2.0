import React, { useEffect, useRef, useState } from 'react';
import { ImagePlus, Loader2, X } from 'lucide-react';
import { erroApi } from '@/features/chat/api';
import { ArquivoEnviado, urlArquivo } from '@/lib/uploadDireto';
import { VISIBILIDADES, Visibilidade, aoVivoApi } from '../api';
import { campo } from './ui';

export const CAPA_MAX_BYTES = 2 * 1024 * 1024;
const TIPOS_CAPA = ['image/jpeg', 'image/png'];

/** Valores do formulário de aula (descrição, horário, visibilidade e capa). */
export interface ValoresAula {
  descricao: string;
  /** Valor do input datetime-local ("" = sem horário marcado). */
  quando: string;
  visibilidade: Visibilidade;
  /** Capa nova já enviada ao armazenamento. */
  capa: ArquivoEnviado | null;
  /** URL da capa atual (edição) ou da prévia local. */
  capaPrevia: string | null;
}

export const valoresIniciais = (v: Partial<ValoresAula> = {}): ValoresAula => ({
  descricao: '',
  quando: '',
  visibilidade: 'unlisted',
  capa: null,
  capaPrevia: null,
  ...v,
});

const rotulo = 'block text-sm text-slate-300';

interface Props {
  valores: ValoresAula;
  onChange: (v: ValoresAula) => void;
  onEnviando?: (enviando: boolean) => void;
  /** Mostra a visibilidade (só faz sentido quando a aula vai para o YouTube). */
  comVisibilidade: boolean;
}

export const CamposAula: React.FC<Props> = ({ valores, onChange, onEnviando, comVisibilidade }) => {
  const [enviando, setEnviando] = useState<number | null>(null);
  const [erroCapa, setErroCapa] = useState<string | null>(null);
  const entrada = useRef<HTMLInputElement>(null);
  const previaLocal = useRef<string | null>(null);

  useEffect(() => () => {
    if (previaLocal.current) URL.revokeObjectURL(previaLocal.current);
  }, []);

  const escolherCapa = async (arquivo?: File) => {
    if (!arquivo) return;
    setErroCapa(null);
    if (!TIPOS_CAPA.includes(arquivo.type)) {
      setErroCapa('Use uma imagem JPG ou PNG.');
      return;
    }
    if (arquivo.size > CAPA_MAX_BYTES) {
      setErroCapa('A capa pode ter no máximo 2 MB (limite do YouTube).');
      return;
    }
    setEnviando(0);
    onEnviando?.(true);
    try {
      const enviado = await aoVivoApi.enviarCapa(arquivo, setEnviando);
      if (previaLocal.current) URL.revokeObjectURL(previaLocal.current);
      previaLocal.current = URL.createObjectURL(arquivo);
      onChange({ ...valores, capa: enviado, capaPrevia: previaLocal.current });
    } catch (e) {
      setErroCapa(erroApi(e, 'Não foi possível enviar a capa.'));
    } finally {
      setEnviando(null);
      onEnviando?.(false);
      if (entrada.current) entrada.current.value = '';
    }
  };

  return (
    <div className="grid gap-4 md:grid-cols-[minmax(0,1fr)_260px]">
      <div className="space-y-4">
        <label className={rotulo}>
          Descrição do vídeo
          <textarea
            className={`${campo} mt-1 min-h-[110px] resize-y`}
            value={valores.descricao}
            maxLength={5000}
            onChange={(e) => onChange({ ...valores, descricao: e.target.value })}
            placeholder="Assunto, leituras, links de material… Aparece no YouTube abaixo do vídeo."
          />
        </label>
        <div className="grid gap-4 sm:grid-cols-2">
          <label className={rotulo}>
            Data e hora
            <input
              type="datetime-local"
              className={`${campo} mt-1 [color-scheme:dark]`}
              value={valores.quando}
              onChange={(e) => onChange({ ...valores, quando: e.target.value })}
            />
            <span className="mt-1 block text-[11px] text-slate-500">Vazio = começar agora.</span>
          </label>
          {comVisibilidade && (
            <label className={rotulo}>
              Visibilidade no YouTube
              <select
                className={`${campo} mt-1`}
                value={valores.visibilidade}
                onChange={(e) => onChange({ ...valores, visibilidade: e.target.value as Visibilidade })}
              >
                {(Object.keys(VISIBILIDADES) as Visibilidade[]).map((v) => (
                  <option key={v} value={v}>
                    {VISIBILIDADES[v]}
                  </option>
                ))}
              </select>
            </label>
          )}
        </div>
      </div>

      <div className={rotulo}>
        Capa (miniatura)
        <div className="relative mt-1 flex aspect-video items-center justify-center overflow-hidden rounded-xl border border-dashed border-slate-700 bg-slate-950">
          {valores.capaPrevia ? (
            <img src={urlArquivo(valores.capaPrevia)} alt="Capa da aula" className="h-full w-full object-cover" />
          ) : (
            <button
              type="button"
              onClick={() => entrada.current?.click()}
              className="flex h-full w-full flex-col items-center justify-center gap-1 text-xs text-slate-400 hover:text-white"
            >
              <ImagePlus className="h-6 w-6" /> Escolher imagem
            </button>
          )}
          {enviando !== null && (
            <div className="absolute inset-0 flex items-center justify-center gap-2 bg-slate-950/80 text-xs text-white">
              <Loader2 className="h-4 w-4 animate-spin" /> {enviando}%
            </div>
          )}
          {valores.capaPrevia && enviando === null && (
            <button
              type="button"
              aria-label="Remover capa"
              onClick={() => onChange({ ...valores, capa: null, capaPrevia: null })}
              className="absolute right-1.5 top-1.5 rounded-full bg-slate-950/80 p-1 text-slate-200 hover:text-white"
            >
              <X className="h-4 w-4" />
            </button>
          )}
        </div>
        <input
          ref={entrada}
          type="file"
          accept={TIPOS_CAPA.join(',')}
          className="hidden"
          onChange={(e) => void escolherCapa(e.target.files?.[0])}
        />
        {valores.capaPrevia && (
          <button type="button" className="mt-1 text-xs text-sky-400 hover:underline" onClick={() => entrada.current?.click()}>
            Trocar imagem
          </button>
        )}
        <span className="mt-1 block text-[11px] text-slate-500">JPG ou PNG, 1280×720, até 2 MB.</span>
        {erroCapa && <span className="mt-1 block text-xs text-red-400">{erroCapa}</span>}
      </div>
    </div>
  );
};
