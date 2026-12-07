import React, { useEffect, useState } from 'react';
import { PaisSelect } from '@/components/forms/PaisSelect';
import {
  DOC_VAZIO, DocInternacional, TIPOS_DOC_INTERNACIONAL, TipoDocInternacional, mascaraCpf,
} from '@/lib/documentos';

interface Props {
  /** CPF com máscara (o formulário envia só os dígitos). */
  cpf: string;
  onCpfChange: (cpf: string) => void;
  doc: DocInternacional;
  onDocChange: (doc: DocInternacional) => void;
  obrigatorio?: boolean;
  inputCls: string;
  labelCls?: string;
  className?: string;
}

/** CPF ou, para estrangeiros, documento internacional (tipo + número + país emissor). */
export const DocumentoFields: React.FC<Props> = ({
  cpf, onCpfChange, doc, onDocChange, obrigatorio, inputCls,
  labelCls = 'block text-xs font-semibold text-slate-300 mb-1', className = '',
}) => {
  const [estrangeiro, setEstrangeiro] = useState(() => !!doc.doc_internacional_numero && !cpf);
  // Dados que chegam depois da montagem (edição carregada em efeito) também abrem o modo estrangeiro.
  useEffect(() => {
    if (doc.doc_internacional_numero && !cpf) setEstrangeiro(true);
  }, [doc.doc_internacional_numero, cpf]);
  const marca = obrigatorio ? ' *' : '';

  const trocar = (paraEstrangeiro: boolean) => {
    if (paraEstrangeiro === estrangeiro) return;
    setEstrangeiro(paraEstrangeiro);
    if (paraEstrangeiro) onCpfChange('');
    else onDocChange(DOC_VAZIO);
  };

  const botao = (ativo: boolean) =>
    `px-2.5 py-1 rounded-lg text-[11px] font-semibold border transition-colors ${
      ativo ? 'border-nexus-yellow/60 bg-nexus-yellow/10 text-nexus-yellow' : 'border-slate-800 text-slate-400 hover:text-slate-200'
    }`;

  return (
    <div className={`space-y-2 ${className}`}>
      <div role="radiogroup" aria-label="Tipo de documento" className="flex flex-wrap gap-1.5">
        <button type="button" role="radio" aria-checked={!estrangeiro} className={botao(!estrangeiro)} onClick={() => trocar(false)}>
          CPF
        </button>
        <button type="button" role="radio" aria-checked={estrangeiro} className={botao(estrangeiro)} onClick={() => trocar(true)}>
          Estrangeiro (documento internacional)
        </button>
      </div>
      {!estrangeiro ? (
        <label className="block">
          <span className={labelCls}>CPF{marca}</span>
          <input className={inputCls} inputMode="numeric" placeholder="000.000.000-00" required={obrigatorio}
            value={cpf} onChange={(e) => onCpfChange(mascaraCpf(e.target.value))} />
        </label>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
          <label className="block">
            <span className={labelCls}>Tipo{marca}</span>
            <select className={inputCls} required={obrigatorio} value={doc.doc_internacional_tipo || ''}
              onChange={(e) => onDocChange({ ...doc, doc_internacional_tipo: (e.target.value || null) as TipoDocInternacional | null })}>
              <option value="">—</option>
              {Object.entries(TIPOS_DOC_INTERNACIONAL).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          </label>
          <label className="block">
            <span className={labelCls}>Número{marca}</span>
            <input className={inputCls} maxLength={40} required={obrigatorio} value={doc.doc_internacional_numero || ''}
              onChange={(e) => onDocChange({ ...doc, doc_internacional_numero: e.target.value.toUpperCase() })} />
          </label>
          <label className="block">
            <span className={labelCls}>País emissor{marca}</span>
            <PaisSelect className={inputCls} vazio="—" required={obrigatorio} value={doc.doc_internacional_pais}
              onChange={(codigo) => onDocChange({ ...doc, doc_internacional_pais: codigo || null })} />
          </label>
        </div>
      )}
    </div>
  );
};
