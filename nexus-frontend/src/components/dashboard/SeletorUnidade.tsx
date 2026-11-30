import React, { useEffect, useState } from 'react';
import { polosEscolasApi } from '@/features/polos_escolas/api';
import { Banner, Carregando, Vazio } from './DashboardUI';

/** Para o admin (sem polo/escola vinculado): escolhe qual unidade visualizar. */
export const SeletorUnidade: React.FC<{ tipo: 'polo' | 'escola'; onEscolher: (id: string, nome: string) => void }> = ({ tipo, onEscolher }) => {
  const [itens, setItens] = useState<{ id: string; nome: string }[] | null>(null);
  useEffect(() => {
    const req = tipo === 'polo' ? polosEscolasApi.listarPolos({ limit: 200 }) : polosEscolasApi.listarEscolas({ limit: 200 });
    req.then((d: any) => setItens((d?.items || d || []).map((x: any) => ({ id: x.id, nome: x.nome })))).catch(() => setItens([]));
  }, [tipo]);
  const rotulo = tipo === 'polo' ? 'polo' : 'escola';
  return (
    <div className="max-w-7xl space-y-6">
      <Banner titulo={`Painel ${tipo === 'polo' ? 'do Polo' : 'da Escola'}`} subtitulo={`Seu usuário não está vinculado a um(a) ${rotulo}. Escolha qual deseja visualizar.`} />
      {itens === null ? <Carregando /> : itens.length === 0 ? <Vazio>Nenhum(a) {rotulo} encontrado(a).</Vazio> : (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {itens.map((i) => (
            <button key={i.id} type="button" onClick={() => onEscolher(i.id, i.nome)} className="glass rounded-2xl border border-slate-800 bg-slate-900/80 p-4 text-left font-semibold text-white hover:border-nexus-yellow/40">
              {i.nome}
            </button>
          ))}
        </div>
      )}
    </div>
  );
};
