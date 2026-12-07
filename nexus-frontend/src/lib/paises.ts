/** Países (ISO 3166-1 alfa-2) com o nome em português do próprio navegador (Intl.DisplayNames). */

const CODIGOS = (
  'AD AE AF AG AI AL AM AO AQ AR AS AT AU AW AX AZ BA BB BD BE BF BG BH BI BJ BL BM BN BO BQ BR BS BT BV BW BY BZ '
  + 'CA CC CD CF CG CH CI CK CL CM CN CO CR CU CV CW CX CY CZ DE DJ DK DM DO DZ EC EE EG EH ER ES ET FI FJ FK FM FO '
  + 'FR GA GB GD GE GF GG GH GI GL GM GN GP GQ GR GS GT GU GW GY HK HM HN HR HT HU ID IE IL IM IN IO IQ IR IS IT JE '
  + 'JM JO JP KE KG KH KI KM KN KP KR KW KY KZ LA LB LC LI LK LR LS LT LU LV LY MA MC MD ME MF MG MH MK ML MM MN MO '
  + 'MP MQ MR MS MT MU MV MW MX MY MZ NA NC NE NF NG NI NL NO NP NR NU NZ OM PA PE PF PG PH PK PL PM PN PR PS PT PW '
  + 'PY QA RE RO RS RU RW SA SB SC SD SE SG SH SI SJ SK SL SM SN SO SR SS ST SV SX SY SZ TC TD TF TG TH TJ TK TL TM '
  + 'TN TO TR TT TV TW TZ UA UG UM US UY UZ VA VC VE VG VI VN VU WF WS YE YT ZA ZM ZW'
).split(' ');

const nomes = typeof Intl.DisplayNames === 'function'
  ? new Intl.DisplayNames(['pt-BR'], { type: 'region' })
  : null;

export const nomePais = (codigo?: string | null): string => {
  if (!codigo) return '';
  try {
    return nomes?.of(codigo.toUpperCase()) ?? codigo;
  } catch {
    return codigo;
  }
};

/** Brasil primeiro; os demais em ordem alfabética. */
export const PAISES = [
  { codigo: 'BR', nome: nomePais('BR') },
  ...CODIGOS.filter((c) => c !== 'BR')
    .map((codigo) => ({ codigo, nome: nomePais(codigo) }))
    .sort((a, b) => a.nome.localeCompare(b.nome, 'pt-BR')),
];

export const noBrasil = (pais?: string | null): boolean => !pais || pais.toUpperCase() === 'BR';

/** Rótulo dos campos de endereço conforme o país (CEP/UF no Brasil; código postal/província fora). */
export const rotuloCampoEndereco = (campo: string, pais?: string | null): string => {
  if (campo === 'cep') return noBrasil(pais) ? 'CEP' : 'Código postal';
  if (campo === 'estado' || campo === 'uf') return noBrasil(pais) ? 'Estado' : 'Estado/Província';
  return campo[0].toUpperCase() + campo.slice(1);
};
