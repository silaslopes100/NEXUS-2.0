import React from 'react';
import { CENAS, type Canto, type CenaId, type ConfigPip, type Transicao, limitarTamanho } from '../studio/cenas';
import { Painel } from './ui';

interface Props {
  cena: CenaId;
  onCena: (id: CenaId) => void;
  transicao: Transicao;
  onTransicao: (t: Transicao) => void;
  pip: ConfigPip;
  onPip: (p: ConfigPip) => void;
}

const CANTOS: Array<{ id: Canto; rotulo: string }> = [
  { id: 'sup_esq', rotulo: '↖' },
  { id: 'sup_dir', rotulo: '↗' },
  { id: 'inf_esq', rotulo: '↙' },
  { id: 'inf_dir', rotulo: '↘' },
];

const chip = (ativo: boolean) =>
  `rounded-lg px-2.5 py-1.5 text-xs font-semibold transition ${
    ativo ? 'bg-sky-600 text-white' : 'bg-slate-800 text-slate-300 hover:bg-slate-700'
  }`;

export const PainelCenas: React.FC<Props> = ({ cena, onCena, transicao, onTransicao, pip, onPip }) => (
  <Painel titulo="Cenas">
    <div className="grid grid-cols-2 gap-2 lg:grid-cols-4">
      {CENAS.map((c) => (
        <button
          key={c.id}
          type="button"
          onClick={() => onCena(c.id)}
          className={`rounded-xl border px-3 py-3 text-left text-sm font-semibold transition ${
            cena === c.id
              ? 'border-red-500 bg-red-600/15 text-white'
              : 'border-slate-700 bg-slate-800/60 text-slate-200 hover:bg-slate-800'
          }`}
        >
          <span className="mr-2 rounded bg-slate-950 px-1.5 py-0.5 font-mono text-xs text-slate-400">{c.atalho}</span>
          {c.nome}
        </button>
      ))}
    </div>

    <div className="mt-4 flex flex-wrap items-center gap-x-6 gap-y-3 text-sm text-slate-300">
      <div className="flex items-center gap-2">
        <span className="text-xs text-slate-400">Transição</span>
        <button type="button" className={chip(transicao === 'corte')} onClick={() => onTransicao('corte')}>
          Corte
        </button>
        <button type="button" className={chip(transicao === 'fade')} onClick={() => onTransicao('fade')}>
          Fade
        </button>
      </div>
      <div className="flex items-center gap-2">
        <span className="text-xs text-slate-400">Câmera</span>
        {CANTOS.map((c) => (
          <button
            key={c.id}
            type="button"
            className={chip(pip.canto === c.id)}
            onClick={() => onPip({ ...pip, canto: c.id })}
            aria-label={`Câmera no canto ${c.id}`}
          >
            {c.rotulo}
          </button>
        ))}
        <button
          type="button"
          className={chip(pip.formato === 'circulo')}
          onClick={() => onPip({ ...pip, formato: 'circulo' })}
        >
          ●
        </button>
        <button
          type="button"
          className={chip(pip.formato === 'retangulo')}
          onClick={() => onPip({ ...pip, formato: 'retangulo' })}
        >
          ▬
        </button>
      </div>
      <label className="flex items-center gap-2">
        <span className="text-xs text-slate-400">Tamanho</span>
        <input
          type="range"
          min={0.12}
          max={0.45}
          step={0.01}
          value={pip.tamanho}
          onChange={(e) => onPip({ ...pip, tamanho: limitarTamanho(Number(e.target.value)) })}
          className="w-28 accent-sky-500"
        />
      </label>
    </div>
  </Painel>
);
