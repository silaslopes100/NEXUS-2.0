import { z } from 'zod';
import { noBrasil } from '@/lib/paises';

export const onlyDigits = (value: string): string => value.replace(/\D/g, '');

/** Mesmo formato do TelefoneInput: Brasil com DDD (10/11 dígitos) ou internacional E.164 (+ e 8–15 dígitos). */
export const telefoneValido = (value: string): boolean => {
  const digits = onlyDigits(value);
  if (!digits) return true;
  return value.startsWith('+') ? digits.length >= 8 && digits.length <= 15 : digits.length === 10 || digits.length === 11;
};

export const formatCep = (value: string): string => {
  const digits = onlyDigits(value).slice(0, 8);
  if (digits.length <= 5) return digits;
  return `${digits.slice(0, 5)}-${digits.slice(5)}`;
};

export const perfilAlunoSchema = z.object({
  email: z.string().trim().min(1, 'Informe o e-mail').email('Informe um e-mail válido'),
  telefone: z.string().refine(telefoneValido, 'Telefone inválido'),
  celular: z.string().refine(telefoneValido, 'Celular inválido'),
  cep: z.string().max(16, 'O código postal deve ter no máximo 16 caracteres'),
  logradouro: z.string().max(255, 'O logradouro deve ter no máximo 255 caracteres'),
  numero: z.string().max(32, 'O número deve ter no máximo 32 caracteres'),
  complemento: z.string().max(255, 'O complemento deve ter no máximo 255 caracteres'),
  bairro: z.string().max(255, 'O bairro deve ter no máximo 255 caracteres'),
  cidade: z.string().max(255, 'A cidade deve ter no máximo 255 caracteres'),
  uf: z.string().max(60, 'O estado/província deve ter no máximo 60 caracteres'),
  pais: z.string().length(2, 'Informe o país'),
}).superRefine((dados, ctx) => {
  if (!noBrasil(dados.pais)) return;
  const cep = onlyDigits(dados.cep).length;
  if (cep !== 0 && cep !== 8) ctx.addIssue({ code: 'custom', path: ['cep'], message: 'O CEP deve conter 8 dígitos' });
  if (dados.uf.length > 2) ctx.addIssue({ code: 'custom', path: ['uf'], message: 'Informe a UF com até 2 caracteres' });
});

export type PerfilAlunoForm = z.infer<typeof perfilAlunoSchema>;
