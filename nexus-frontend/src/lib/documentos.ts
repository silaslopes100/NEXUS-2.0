/** CPF e documento internacional (alternativa ao CPF para estrangeiros). */

export function mascaraCpf(valor: string): string {
  const d = valor.replace(/\D/g, '').slice(0, 11);
  return d
    .replace(/^(\d{3})(\d)/, '$1.$2')
    .replace(/^(\d{3})\.(\d{3})(\d)/, '$1.$2.$3')
    .replace(/\.(\d{3})(\d{1,2})$/, '.$1-$2');
}

export const cpfValido = (valor: string): boolean => {
  const d = valor.replace(/\D/g, '');
  if (d.length !== 11 || /^(\d)\1{10}$/.test(d)) return false;
  for (const i of [9, 10]) {
    let soma = 0;
    for (let n = 0; n < i; n++) soma += Number(d[n]) * (i + 1 - n);
    if (((soma * 10) % 11) % 10 !== Number(d[i])) return false;
  }
  return true;
};

export const TIPOS_DOC_INTERNACIONAL = {
  passaporte: 'Passaporte',
  rne_crnm: 'RNE/CRNM',
  id_estrangeiro: 'Documento de identidade estrangeiro',
  outro: 'Outro documento',
} as const;

export type TipoDocInternacional = keyof typeof TIPOS_DOC_INTERNACIONAL;

export interface DocInternacional {
  doc_internacional_tipo?: TipoDocInternacional | null;
  doc_internacional_numero?: string | null;
  doc_internacional_pais?: string | null;
}

export const DOC_VAZIO: DocInternacional = {
  doc_internacional_tipo: null,
  doc_internacional_numero: null,
  doc_internacional_pais: null,
};

/** Os três campos para a API: todos preenchidos ou todos nulos. */
export function docParaApi(doc: DocInternacional): DocInternacional {
  const numero = doc.doc_internacional_numero?.trim();
  if (!numero) return DOC_VAZIO;
  return {
    doc_internacional_tipo: doc.doc_internacional_tipo || null,
    doc_internacional_numero: numero.toUpperCase(),
    doc_internacional_pais: doc.doc_internacional_pais || null,
  };
}

/** "Passaporte AB123456 (PT)", ou null sem documento internacional. */
export function textoDocInternacional(doc?: DocInternacional | null): string | null {
  if (!doc?.doc_internacional_numero) return null;
  const tipo = doc.doc_internacional_tipo ? TIPOS_DOC_INTERNACIONAL[doc.doc_internacional_tipo] : 'Documento';
  return `${tipo} ${doc.doc_internacional_numero} (${doc.doc_internacional_pais || '—'})`;
}
