import React from 'react';
import { StatCard, Variante } from '@/components/dashboard/DashboardUI';

interface Props {
  rotulo: string;
  valor: string;
  icone: React.ElementType;
  /** Variação em % (ou p.p. quando `unidadeVariacao="p.p."`); null = sem base de comparação. */
  variacao?: number | null;
  unidadeVariacao?: '%' | 'p.p.';
  /** Quando subir é ruim (ex.: inadimplência), a cor da seta inverte. */
  subirEhRuim?: boolean;
  detalhe?: string;
  to?: string;
  carregando?: boolean;
  variante?: Variante;
}

/** Cartão de indicador com tendência em relação ao período anterior. */
export const KpiVariacao: React.FC<Props> = (props) => <StatCard {...props} />;
