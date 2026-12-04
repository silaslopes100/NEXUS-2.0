import React, { useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useAuthStore } from '@/stores/authStore';
import { DashboardUnidade } from '@/components/dashboard/DashboardUnidade';
import { SeletorUnidade } from '@/components/dashboard/SeletorUnidade';

export const EscolaDashboardPage: React.FC = () => {
  const { user } = useAuthStore();
  const [searchParams, setSearchParams] = useSearchParams();
  const [escolhida, setEscolhida] = useState<{ id: string; nome: string } | null>(null);

  // Usuário Polo que também atua como Escola: escolhe entre as escolas extras (?escola=<id>).
  const extras = user?.tambem_escola ? user.escolas_extras ?? [] : [];
  const extraAtiva = extras.find((e) => e.id === searchParams.get('escola')) ?? (user?.escola_id ? undefined : extras[0]);

  const escolaId = user?.escola_id || extraAtiva?.id || escolhida?.id;

  if (!escolaId) return <SeletorUnidade tipo="escola" onEscolher={(id, nome) => setEscolhida({ id, nome })} />;

  const nomeEscola = extraAtiva?.nome || escolhida?.nome;
  return (
    <div className="space-y-4">
      {extras.length > 1 && (
        <label className="flex max-w-md items-center gap-2 text-xs text-slate-400">
          Escola
          <select
            value={escolaId}
            onChange={(e) => setSearchParams({ escola: e.target.value }, { replace: true })}
            className="flex-1 rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-200 focus:border-nexus-yellow focus:outline-none"
          >
            {extras.map((e) => (
              <option key={e.id} value={e.id}>
                {e.nome || 'Escola'}
              </option>
            ))}
          </select>
        </label>
      )}
      <DashboardUnidade
        key={escolaId}
        unidade={{ tipo: 'escola', id: escolaId }}
        titulo={nomeEscola ? `Painel da escola · ${nomeEscola}` : `Painel da escola${user?.nome ? `, ${user.nome}` : ''}`}
        subtitulo="Alunos, frequência, turmas e prazos de formação, professores, calendário de aulas e licenças."
      />
    </div>
  );
};
