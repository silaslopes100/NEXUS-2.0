import React, { useEffect, useMemo, useState } from 'react';
import {
  AsYouType, CountryCode, getCountryCallingCode, getExampleNumber, isSupportedCountry, parsePhoneNumberFromString,
} from 'libphonenumber-js';
import exemplos from 'libphonenumber-js/examples.mobile.json';
import { PAISES } from '@/lib/paises';

const PAISES_FONE = PAISES.filter((p) => isSupportedCountry(p.codigo));
const digitos = (v: string) => v.replace(/\D/g, '');

/** País do valor salvo: "+…" em E.164 traz o país; só dígitos (formato antigo) é Brasil. */
const paisDoValor = (valor: string): CountryCode | null =>
  valor.startsWith('+') ? parsePhoneNumberFromString(valor)?.country ?? null : valor ? 'BR' : null;

interface Props {
  /** Brasil: só dígitos (DDD + número). Outros países: E.164 (+351912345678). */
  value: string;
  onChange: (valor: string) => void;
  className?: string;
  placeholder?: string;
  id?: string;
  autoComplete?: string;
  required?: boolean;
  /** Grava o texto já formatado ("(11) 98765-4321", "+351 912 345 678"): campos impressos como estão. */
  formatado?: boolean;
}

/** Telefone com seletor de país e máscara do país escolhido. */
export const TelefoneInput: React.FC<Props> = ({ value, onChange, className = '', placeholder, formatado, ...rest }) => {
  const valor = value || '';
  const [pais, setPais] = useState<CountryCode>(() => paisDoValor(valor) ?? 'BR');
  // Valor carregado depois da montagem (edição) define o país.
  useEffect(() => {
    const p = paisDoValor(valor);
    if (p && p !== pais) setPais(p);
  }, [valor]);

  const ddi = getCountryCallingCode(pais);
  const nacional = valor.startsWith('+')
    ? parsePhoneNumberFromString(valor)?.nationalNumber ?? digitos(valor).slice(ddi.length)
    : digitos(valor);
  const exibido = nacional ? new AsYouType(pais).input(nacional) : '';
  const exemplo = useMemo(
    () => (pais === 'BR' ? '(00) 00000-0000' : getExampleNumber(pais, exemplos)?.formatNational() ?? ''),
    [pais],
  );

  const emitir = (nac: string, p: CountryCode) => {
    const ddiP = getCountryCallingCode(p);
    const salvo = p === 'BR' ? nac.slice(0, 11) : nac ? `+${ddiP}${nac.slice(0, 15 - ddiP.length)}` : '';
    if (!formatado || !salvo) return onChange(salvo);
    onChange(p === 'BR' ? new AsYouType('BR').input(salvo) : new AsYouType().input(salvo));
  };

  const aoDigitar = (e: React.ChangeEvent<HTMLInputElement>) => {
    let nac = digitos(e.target.value);
    // Apagar só um caractere da máscara ( ")", "-", espaço ) apaga o dígito anterior.
    if (nac === nacional && e.target.value.length < exibido.length) nac = nac.slice(0, -1);
    emitir(nac, pais);
  };

  return (
    <div className="flex gap-2">
      <select
        aria-label="País do telefone"
        value={pais}
        onChange={(e) => {
          const p = e.target.value as CountryCode;
          setPais(p);
          emitir(nacional, p);
        }}
        className={`${className} !w-24 shrink-0 px-2`}
      >
        {PAISES_FONE.map((p) => (
          <option key={p.codigo} value={p.codigo} title={p.nome}>
            {p.codigo} +{getCountryCallingCode(p.codigo as CountryCode)}
          </option>
        ))}
      </select>
      <input
        type="tel"
        inputMode="tel"
        value={exibido}
        onChange={aoDigitar}
        className={`${className} min-w-0 flex-1`}
        placeholder={placeholder && pais === 'BR' ? placeholder : exemplo}
        {...rest}
      />
    </div>
  );
};
