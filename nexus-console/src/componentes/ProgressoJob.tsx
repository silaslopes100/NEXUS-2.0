import React, { useEffect, useRef, useState } from 'react';
import { AlertTriangle, CheckCircle2, Circle, Copy, Hand, Loader2, RotateCcw, Trash2, XCircle } from 'lucide-react';
import { api, dataHora, Job } from '@/lib/api';

const ATIVO = new Set(['em_andamento', 'pendente']);

/** Acompanha uma tarefa: avança enquanto está em andamento (a tela "puxa" os passos) e mostra o log. */
export function useJob(jobId: string | null, aoMudar?: (job: Job) => void) {
  const [job, setJob] = useState<Job | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const vivo = useRef(true);

  useEffect(() => {
    vivo.current = true;
    if (!jobId) return;
    let temporizador: ReturnType<typeof setTimeout>;
    let ultimo: Job | null = null;
    // Ativa: avança a cada 2,5 s. Parada (esperando ação, falhou, concluída): só relê a cada 10 s,
    // para voltar a avançar sozinha depois de "Já fiz" ou "Tentar de novo".
    const ciclo = async () => {
      try {
        const avancar = !!ultimo && ATIVO.has(ultimo.status);
        const atual = avancar ? await api.post<Job>(`/jobs/${jobId}/avancar`) : await api.get<Job>(`/jobs/${jobId}`);
        if (!vivo.current) return;
        ultimo = atual;
        setJob(atual);
        setErro(null);
        aoMudar?.(atual);
      } catch (e) {
        if (vivo.current) setErro((e as Error).message);
      }
      if (vivo.current) temporizador = setTimeout(() => void ciclo(), ultimo && ATIVO.has(ultimo.status) ? 2500 : 10000);
    };
    void ciclo();
    return () => {
      vivo.current = false;
      clearTimeout(temporizador);
    };
  }, [jobId]); // eslint-disable-line react-hooks/exhaustive-deps

  return { job, setJob, erro };
}

const IconePasso: React.FC<{ estado: 'feito' | 'atual' | 'falhou' | 'manual' | 'futuro' }> = ({ estado }) => {
  if (estado === 'feito') return <CheckCircle2 className="h-4 w-4 text-emerald-400" />;
  if (estado === 'atual') return <Loader2 className="h-4 w-4 animate-spin text-indigo-300" />;
  if (estado === 'falhou') return <XCircle className="h-4 w-4 text-red-400" />;
  if (estado === 'manual') return <Hand className="h-4 w-4 text-amber-300" />;
  return <Circle className="h-4 w-4 text-slate-600" />;
};

interface Props {
  job: Job;
  slugCliente?: string;
  aoAtualizar: (job: Job) => void;
}

export const ProgressoJob: React.FC<Props> = ({ job, slugCliente, aoAtualizar }) => {
  const [ocupado, setOcupado] = useState(false);
  const [mensagem, setMensagem] = useState<string | null>(null);
  const [convite, setConvite] = useState<string | null>(null);
  const indice = job.passos.findIndex((p) => p.chave === job.passo);

  const acao = async (fn: () => Promise<unknown>) => {
    setOcupado(true);
    setMensagem(null);
    try {
      await fn();
    } catch (e) {
      setMensagem((e as Error).message);
    } finally {
      setOcupado(false);
    }
  };

  const estadoDo = (i: number) => {
    if (job.status === 'concluido' || i < indice) return 'feito' as const;
    if (i > indice) return 'futuro' as const;
    if (job.status === 'falhou') return 'falhou' as const;
    if (job.status === 'aguardando_acao') return 'manual' as const;
    if (job.status === 'cancelado' || job.status === 'pendente') return 'futuro' as const;
    return 'atual' as const;
  };

  return (
    <div className="grid gap-5 lg:grid-cols-[320px_1fr]">
      <ol className="cartao space-y-2">
        {job.passos.map((p, i) => (
          <li key={p.chave} className={`flex items-center gap-2 text-sm ${i === indice ? 'text-white' : 'text-slate-400'}`}>
            <IconePasso estado={estadoDo(i)} /> {p.titulo}
          </li>
        ))}
      </ol>

      <div className="space-y-4">
        {job.status === 'concluido' && (
          <div className="rounded-lg border border-emerald-500/40 bg-emerald-500/10 p-4 text-sm text-emerald-100">
            <p className="font-semibold">Concluído em {dataHora(job.concluido_em)}.</p>
            {job.front_url && <p className="mt-1">Plataforma: <a className="underline" href={job.front_url} target="_blank" rel="noreferrer">{job.front_url}</a></p>}
            {job.tem_convite && (
              <div className="mt-3 space-y-2">
                <p>Envie ao administrador ({job.admin_email}) o link para ele definir a senha (vale 72 horas):</p>
                {convite ? (
                  <div className="flex items-start gap-2">
                    <code className="min-w-0 flex-1 break-all rounded bg-slate-950 p-2 text-xs text-slate-200">{convite}</code>
                    <button type="button" className="botao-secundario !p-2" title="Copiar" onClick={() => void navigator.clipboard?.writeText(convite)}>
                      <Copy className="h-4 w-4" />
                    </button>
                  </div>
                ) : (
                  <button type="button" className="botao-secundario" disabled={ocupado}
                    onClick={() => void acao(async () => setConvite((await api.get<{ convite_url: string }>(`/jobs/${job.id}/convite`)).convite_url))}>
                    Mostrar link do convite
                  </button>
                )}
              </div>
            )}
          </div>
        )}

        {job.status === 'aguardando_acao' && job.acao_manual && (
          <div className="rounded-lg border border-amber-500/40 bg-amber-500/10 p-4 text-sm text-amber-100">
            <p className="mb-2 flex items-center gap-2 font-semibold"><Hand className="h-4 w-4" /> Ação manual necessária</p>
            <p className="whitespace-pre-line">{job.acao_manual}</p>
            <button type="button" className="botao mt-3" disabled={ocupado}
              onClick={() => void acao(async () => aoAtualizar(await api.post<Job>(`/jobs/${job.id}/confirmar`)))}>
              {ocupado && <Loader2 className="h-4 w-4 animate-spin" />} Já fiz
            </button>
          </div>
        )}

        {job.status === 'falhou' && (
          <div className="rounded-lg border border-red-500/40 bg-red-500/10 p-4 text-sm text-red-100">
            <p className="flex items-center gap-2 font-semibold"><AlertTriangle className="h-4 w-4" /> Parou no passo “{job.passos[indice]?.titulo}”</p>
            <p className="mt-1 break-words">{job.erro}</p>
            <p className="mt-1 text-xs text-red-200/70">Corrija a causa e tente de novo: o que já foi criado é reaproveitado.</p>
            <button type="button" className="botao mt-3" disabled={ocupado}
              onClick={() => void acao(async () => aoAtualizar(await api.post<Job>(`/jobs/${job.id}/tentar-de-novo`)))}>
              <RotateCcw className="h-4 w-4" /> Tentar de novo
            </button>
          </div>
        )}

        {job.status === 'cancelado' && <p className="text-sm text-slate-400">Tarefa cancelada.</p>}
        {mensagem && <p role="alert" className="text-sm text-red-300">{mensagem}</p>}

        {job.tipo === 'provisionamento' && slugCliente && ['falhou', 'aguardando_acao'].includes(job.status) && (
          <details className="text-sm text-slate-400">
            <summary className="cursor-pointer">Desfazer este provisionamento</summary>
            <p className="mt-2">Exclui os projetos da Vercel e o banco da Neon criados até aqui. Digite <code className="text-slate-200">{slugCliente}</code> para confirmar:</p>
            <form className="mt-2 flex gap-2" onSubmit={(e) => {
              e.preventDefault();
              const confirmacao = new FormData(e.currentTarget).get('confirmacao') as string;
              void acao(async () => {
                await api.post(`/jobs/${job.id}/desfazer`, { confirmacao });
                aoAtualizar(await api.get<Job>(`/jobs/${job.id}`));
              });
            }}>
              <input name="confirmacao" className="campo max-w-xs font-mono" autoComplete="off" />
              <button type="submit" className="botao-secundario !text-red-300" disabled={ocupado}><Trash2 className="h-4 w-4" /> Desfazer</button>
            </form>
          </details>
        )}

        <div className="cartao max-h-80 overflow-y-auto">
          <h3 className="mb-2 text-xs font-bold uppercase tracking-wide text-slate-400">Registro</h3>
          {!job.eventos?.length && <p className="text-sm text-slate-500">Nada ainda.</p>}
          <ul className="space-y-1 font-mono text-xs">
            {job.eventos?.map((e) => (
              <li key={e.id} className={e.nivel === 'erro' ? 'text-red-300' : e.nivel === 'aviso' ? 'text-amber-300' : 'text-slate-300'}>
                <span className="text-slate-500">{new Date(e.criado_em).toLocaleTimeString('pt-BR')}</span> {e.mensagem}
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
};
