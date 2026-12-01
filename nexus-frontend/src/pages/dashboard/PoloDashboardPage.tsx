import React, { useState } from 'react';
import { useAuthStore } from '@/stores/authStore';
import { DashboardUnidade } from '@/components/dashboard/DashboardUnidade';
import { SeletorUnidade } from '@/components/dashboard/SeletorUnidade';

export const PoloDashboardPage: React.FC = () => {
  const { user } = useAuthStore();
  const [escolhido, setEscolhido] = useState<{ id: string; nome: string } | null>(null);
  const poloId = user?.polo_id || escolhido?.id;

  if (!poloId) return <SeletorUnidade tipo="polo" onEscolher={(id, nome) => setEscolhido({ id, nome })} />;
  return (
    <DashboardUnidade
      key={poloId}
      unidade={{ tipo: 'polo', id: poloId }}
      titulo={escolhido ? `Painel do polo · ${escolhido.nome}` : `Painel do polo${user?.nome ? `, ${user.nome}` : ''}`}
      subtitulo="Escolas, alunos, frequência, turmas e prazos de formação, professores, calendário de aulas e licenças."
    />
  );
};
