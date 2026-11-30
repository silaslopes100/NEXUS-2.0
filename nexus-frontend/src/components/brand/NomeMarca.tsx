import React from 'react';
import { useMarca } from '@/stores/instalacaoStore';

/** Nome completo da plataforma (ex.: "NEXUS 2.0"), para usar no meio de textos. */
export const NomePlataforma: React.FC = () => <>{useMarca().nome}</>;

/** Nome curto (ex.: "NEXUS"). */
export const NomeCurto: React.FC = () => <>{useMarca().nome_curto}</>;
