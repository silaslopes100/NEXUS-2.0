import React from 'react';
import { CalendarioAulas } from '@/components/calendario/CalendarioMensal';
import { Banner } from '@/components/dashboard/DashboardUI';

/** Calendário de aulas do professor logado (previstas, realizadas, sem ata e formaturas). */
export const ProfessorCalendarioPage: React.FC = () => (
  <div className="max-w-7xl space-y-6">
    <Banner titulo="Meu calendário" subtitulo="Aulas previstas e realizadas das suas turmas, aulas sem ata e datas de formatura." />
    <CalendarioAulas escopo="professor" titulo="Calendário de aulas" largo />
  </div>
);
