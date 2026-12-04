import React, { useEffect, useState } from 'react';
import { Plus, School, X } from 'lucide-react';
import { polosEscolasApi } from '@/features/polos_escolas/api';
import { EscolaExtra } from '@/types/admin';
import { EscolaItem, PoloItem } from '@/types/polos';

const selectCls =
  'w-full px-3 py-2 bg-slate-950 border border-slate-800 rounded-xl text-xs text-white focus:outline-none focus:border-nexus-yellow transition-colors disabled:opacity-50';

interface Props {
  value: EscolaExtra[];
  onChange: (escolas: EscolaExtra[]) => void;
  disabled?: boolean;
}

/**
 * Usuário Polo que também atua como Escola: escolhe o polo, depois a escola, e adiciona à lista.
 * Cada escola da lista aparece na "Área da Escola" do usuário, no mesmo login.
 */
export const EscolasExtrasPicker: React.FC<Props> = ({ value, onChange, disabled }) => {
  const [polos, setPolos] = useState<PoloItem[]>([]);
  const [poloId, setPoloId] = useState('');
  const [escolas, setEscolas] = useState<EscolaItem[]>([]);
  const [escolaId, setEscolaId] = useState('');
  const [carregando, setCarregando] = useState(false);

  useEffect(() => {
    polosEscolasApi
      .listarPolos({ limit: 200 })
      .then((res) => setPolos(res?.items ?? []))
      .catch(() => setPolos([]));
  }, []);

  useEffect(() => {
    setEscolaId('');
    if (!poloId) {
      setEscolas([]);
      return;
    }
    let ativo = true;
    setCarregando(true);
    polosEscolasApi
      .listarEscolasDoPolo(poloId)
      .then((res) => ativo && setEscolas(res?.items ?? []))
      .catch(() => ativo && setEscolas([]))
      .finally(() => ativo && setCarregando(false));
    return () => {
      ativo = false;
    };
  }, [poloId]);

  const adicionar = () => {
    const escola = escolas.find((e) => e.id === escolaId);
    if (!escola || value.some((e) => e.id === escola.id)) return;
    const polo = polos.find((p) => p.id === poloId);
    onChange([...value, { id: escola.id, nome: escola.nome, polo_id: poloId, polo_nome: polo?.nome }]);
    setEscolaId('');
  };

  return (
    <div className="space-y-2">
      {value.length > 0 ? (
        <ul className="flex flex-wrap gap-2">
          {value.map((e) => (
            <li
              key={e.id}
              className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-1 text-[11px] text-emerald-200"
            >
              <School className="h-3 w-3" />
              {e.nome || 'Escola'}
              {e.polo_nome && <span className="text-emerald-400/70">· {e.polo_nome}</span>}
              {!disabled && (
                <button
                  type="button"
                  onClick={() => onChange(value.filter((x) => x.id !== e.id))}
                  aria-label={`Remover ${e.nome || 'escola'}`}
                  className="ml-0.5 text-emerald-300 hover:text-white"
                >
                  <X className="h-3 w-3" />
                </button>
              )}
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-[11px] text-slate-500">Nenhuma escola adicional.</p>
      )}
      {!disabled && (
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-[1fr_1fr_auto]">
          <select value={poloId} onChange={(e) => setPoloId(e.target.value)} className={selectCls}>
            <option value="">Polo da escola</option>
            {polos.map((p) => (
              <option key={p.id} value={p.id}>
                {p.nome}
              </option>
            ))}
          </select>
          <select
            value={escolaId}
            onChange={(e) => setEscolaId(e.target.value)}
            disabled={!poloId || carregando}
            className={selectCls}
          >
            <option value="">{carregando ? 'Carregando...' : poloId ? 'Selecione a escola' : 'Escolha o polo'}</option>
            {escolas
              .filter((e) => !value.some((v) => v.id === e.id))
              .map((e) => (
                <option key={e.id} value={e.id}>
                  {e.nome}
                </option>
              ))}
          </select>
          <button
            type="button"
            onClick={adicionar}
            disabled={!escolaId}
            className="inline-flex items-center justify-center gap-1 rounded-xl border border-slate-700 px-3 py-2 text-xs text-slate-200 hover:bg-slate-800 disabled:opacity-40"
          >
            <Plus className="h-3.5 w-3.5" />
            Adicionar
          </button>
        </div>
      )}
    </div>
  );
};
