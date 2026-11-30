import React, { useState } from 'react';
import { useAuthStore } from '@/stores/authStore';
import { DashboardUnidade } from '@/components/dashboard/DashboardUnidade';
import { SeletorUnidade } from '@/components/dashboard/SeletorUnidade';

export const EscolaDashboardPage: React.FC = () => {
  const { user } = useAuthStore();
  const [escolhida, setEscolhida] = useState<{ id: string; nome: string } | null>(null);
  const escolaId = user?.escola_id || escolhida?.id;

  if (!escolaId) return <SeletorUnidade tipo="escola" onEscolher={(id, nome) => setEscolhida({ id, nome })} />;
  return (
    <DashboardUnidade
      key={escolaId}
      unidade={{ tipo: 'escola', id: escolaId }}
      titulo={escolhida ? `Painel da escola · ${escolhida.nome}` : `Painel da escola${user?.nome ? `, ${user.nome}` : ''}`}
      subtitulo="Alunos, frequência, turmas e prazos de formação, professores, calendário de aulas e licenças."
    />
  );
};
