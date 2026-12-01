import React, { useEffect, useState } from 'react';
import { Check, Minus, PackageCheck } from 'lucide-react';
import { apiClient } from '@/api/client';
import { useInstalacaoStore } from '@/stores/instalacaoStore';
import { dataBr } from '@/components/licenca/Licenca';

interface ModuloCatalogo {
  chave: string;
  nome: string;
  descricao: string;
}

const NOMES_PERFIS: Record<string, string> = {
  polo: 'Polo',
  escola: 'Escola',
  professor: 'Professor',
  financeiro: 'Financeiro',
  logistica: 'Logística',
};

/** Edição, módulos e perfis contratados (somente leitura: quem altera é o Console). */
export const PlanoContratadoCard: React.FC = () => {
  const { config, doServidor } = useInstalacaoStore();
  const [modulos, setModulos] = useState<ModuloCatalogo[]>([]);

  useEffect(() => {
    apiClient
      .get<{ modulos: ModuloCatalogo[] }>('/instalacao/catalogo')
      .then(({ data }) => setModulos(data.modulos))
      .catch(() => setModulos([]));
  }, []);

  const ativo = (chave: string) => !doServidor || config.modulos_ativos.includes(chave);
  const perfilAtivo = (chave: string) => !doServidor || config.perfis_ativos.includes(chave);

  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="flex items-center gap-2 text-sm font-bold text-white">
          <PackageCheck className="h-4 w-4 text-nexus-yellow" /> Plano contratado
        </h2>
        <span className="rounded-full border border-nexus-yellow/40 bg-nexus-yellow/10 px-3 py-1 text-xs font-bold text-nexus-yellow">
          Edição {config.edicao_nome}
        </span>
      </div>
      <p className="mt-1 text-xs text-slate-500">
        Para incluir módulos ou perfis, fale com o suporte da plataforma.
      </p>
      {config.licenca?.valida_ate && (
        <p className="mt-2 text-xs">
          <span className="text-slate-400">Licença de uso válida até </span>
          <span className={config.licenca.situacao === 'ativa' ? 'font-semibold text-emerald-300' : 'font-semibold text-amber-300'}>
            {dataBr(config.licenca.valida_ate)}
          </span>
          {config.licenca.situacao === 'carencia' && <span className="text-red-300"> (vencida)</span>}
        </p>
      )}

      {modulos.length > 0 && (
        <ul className="mt-4 grid gap-2 sm:grid-cols-2">
          {modulos.map((m) => (
            <li key={m.chave} className="flex items-start gap-2 text-xs" title={m.descricao}>
              {ativo(m.chave) ? (
                <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400" aria-label="Incluído" />
              ) : (
                <Minus className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-600" aria-label="Não incluído" />
              )}
              <span className={ativo(m.chave) ? 'text-slate-200' : 'text-slate-500'}>{m.nome}</span>
            </li>
          ))}
        </ul>
      )}

      <p className="mt-4 text-xs text-slate-400">
        Perfis:{' '}
        {['Administrador', 'Aluno', ...Object.entries(NOMES_PERFIS).filter(([k]) => perfilAtivo(k)).map(([, v]) => v)].join(', ')}
      </p>
    </section>
  );
};
