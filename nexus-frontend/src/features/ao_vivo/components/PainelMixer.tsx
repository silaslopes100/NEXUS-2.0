import React, { useEffect, useRef, useState } from 'react';
import { Volume2, VolumeX } from 'lucide-react';
import type { CanalId, MixerAudio } from '../studio/mixerAudio';
import { Painel } from './ui';

const CANAIS: Array<{ id: CanalId; nome: string }> = [
  { id: 'microfone', nome: 'Microfone' },
  { id: 'tela', nome: 'Áudio da tela' },
];

const Medidor: React.FC<{ mixer: MixerAudio; canal: CanalId }> = ({ mixer, canal }) => {
  const barra = useRef<HTMLDivElement>(null);
  useEffect(() => {
    let id = 0;
    const loop = () => {
      const n = mixer.nivel(canal);
      if (barra.current) {
        barra.current.style.width = `${Math.round(n * 100)}%`;
        barra.current.style.backgroundColor = n > 0.9 ? '#ef4444' : n > 0.6 ? '#eab308' : '#22c55e';
      }
      id = requestAnimationFrame(loop);
    };
    id = requestAnimationFrame(loop);
    return () => cancelAnimationFrame(id);
  }, [mixer, canal]);
  return (
    <div className="h-2 w-full overflow-hidden rounded-full bg-slate-800">
      <div ref={barra} className="h-full w-0 rounded-full transition-[width] duration-75" />
    </div>
  );
};

export const PainelMixer: React.FC<{ mixer: MixerAudio; versao: number }> = ({ mixer, versao }) => {
  const [, forcar] = useState(0);
  return (
    <Painel titulo="Mixer de áudio">
      <div className="space-y-4" data-versao={versao}>
        {CANAIS.map(({ id, nome }) => {
          const { volume, mudo } = mixer.estado(id);
          const ativo = mixer.tem(id);
          return (
            <div key={id} className={ativo ? '' : 'opacity-50'}>
              <div className="mb-1 flex items-center justify-between text-sm text-slate-200">
                <span>{nome}</span>
                <button
                  type="button"
                  className={`rounded-lg p-1.5 ${mudo ? 'bg-red-600/20 text-red-400' : 'text-slate-300 hover:bg-slate-800'}`}
                  onClick={() => {
                    mixer.definirMudo(id, !mudo);
                    forcar((n) => n + 1);
                  }}
                  aria-label={mudo ? `Ativar ${nome}` : `Silenciar ${nome}`}
                  title={mudo ? 'Ativar' : 'Silenciar'}
                >
                  {mudo ? <VolumeX className="h-4 w-4" /> : <Volume2 className="h-4 w-4" />}
                </button>
              </div>
              <input
                type="range"
                min={0}
                max={2}
                step={0.05}
                value={volume}
                onChange={(e) => {
                  mixer.definirVolume(id, Number(e.target.value));
                  forcar((n) => n + 1);
                }}
                className="w-full accent-sky-500"
                aria-label={`Volume: ${nome}`}
              />
              <Medidor mixer={mixer} canal={id} />
              {!ativo && <p className="mt-1 text-xs text-slate-500">Sem sinal.</p>}
            </div>
          );
        })}
      </div>
    </Painel>
  );
};
