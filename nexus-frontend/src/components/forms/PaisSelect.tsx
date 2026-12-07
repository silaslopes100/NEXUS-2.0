import React from 'react';
import { PAISES } from '@/lib/paises';

interface Props {
  value?: string | null;
  onChange: (codigo: string) => void;
  className?: string;
  id?: string;
  /** Opção vazia no topo (ex.: país emissor ainda não escolhido). */
  vazio?: string;
  required?: boolean;
  'aria-label'?: string;
}

export const PaisSelect: React.FC<Props> = ({ value, onChange, className, id, vazio, required, 'aria-label': ariaLabel }) => (
  <select id={id} className={className} value={value || (vazio ? '' : 'BR')} required={required} aria-label={ariaLabel}
    onChange={(e) => onChange(e.target.value)}>
    {vazio !== undefined && <option value="">{vazio}</option>}
    {PAISES.map((p) => <option key={p.codigo} value={p.codigo}>{p.nome}</option>)}
  </select>
);
