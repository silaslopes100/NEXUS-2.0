import { z } from 'zod';
import { cpfValido } from '@/lib/documentos';

export { cpfValido };

export const alunoFormSchema = z
  .object({
    nome: z.string().trim().min(1, 'Informe o nome'),
    sobrenome: z.string().trim().optional(),
    // CPF ou, para estrangeiros, documento internacional (tipo + número + país).
    cpf: z.string().optional(),
    doc_internacional_tipo: z.enum(['passaporte', 'rne_crnm', 'id_estrangeiro', 'outro']).nullable().optional(),
    doc_internacional_numero: z.string().nullable().optional(),
    doc_internacional_pais: z.string().nullable().optional(),
    email: z.string().trim().email('E-mail inválido'),
    data_nascimento: z
      .string()
      .min(1, 'Informe a data de nascimento')
      .refine((v) => v < new Date().toISOString().slice(0, 10), 'Data deve ser anterior a hoje'),
    modalidade: z.enum(['polo', 'escola', 'ead']),
    escola_id: z.string().optional(),
  })
  .superRefine((v, ctx) => {
    if (v.modalidade === 'escola' && !v.escola_id) {
      ctx.addIssue({ code: 'custom', path: ['escola_id'], message: 'Selecione a escola' });
    }
    if (v.doc_internacional_numero?.trim()) {
      if (!v.doc_internacional_tipo || !v.doc_internacional_pais) {
        ctx.addIssue({ code: 'custom', path: ['cpf'], message: 'Informe tipo, número e país emissor do documento' });
      }
    } else if (!cpfValido(v.cpf || '')) {
      ctx.addIssue({ code: 'custom', path: ['cpf'], message: v.cpf ? 'CPF inválido' : 'Informe o CPF ou um documento internacional' });
    }
  });

export type AlunoFormValues = z.infer<typeof alunoFormSchema>;
