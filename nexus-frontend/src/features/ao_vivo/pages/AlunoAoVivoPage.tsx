import React, { useCallback, useEffect, useState } from 'react';
import { CalendarClock, ExternalLink, Loader2, Radio } from 'lucide-react';
import type { ItemAula } from '@/features/ava/api';
import { VideoEmbed } from '@/features/ava/components/player/VideoEmbed';
import { chatApi, erroApi } from '@/features/chat/api';
import { ConversaJanela } from '@/features/chat/components/ConversaJanela';
import { useIntervalo } from '@/features/chat/hooks/useIntervalo';
import { useAuthStore } from '@/stores/authStore';
import { urlArquivo } from '@/lib/uploadDireto';
import { useModuloAtivo } from '@/stores/instalacaoStore';
import { AulaAoVivo, aoVivoApi } from '../api';

const INTERVALO_MS = 30_000;

/** Adapta a aula ao formato que o player do AVA já sabe tocar. */
const itemDoPlayer = (a: AulaAoVivo): ItemAula => ({
  id: a.id,
  aula_id: a.id,
  tipo: 'video_embed',
  titulo: a.titulo,
  url: a.embed?.url ?? a.youtube_url ?? null,
  provedor: 'youtube',
  embed_id: a.embed?.embed_id ?? null,
  permite_download: false,
  ordem: 0,
});

const dataHora = (iso?: string | null) =>
  iso ? new Date(iso).toLocaleString('pt-BR', { weekday: 'short', day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' }) : '';

const ProximasAulas: React.FC<{ aulas: AulaAoVivo[] }> = ({ aulas }) => (
  <section className="space-y-3">
    <h2 className="flex items-center gap-2 text-lg font-semibold text-white">
      <CalendarClock className="h-5 w-5 text-sky-400" /> Próximas aulas ao vivo
    </h2>
    <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
      {aulas.map((a) => (
        <li key={a.id} className="overflow-hidden rounded-2xl border border-slate-800 bg-slate-900/80">
          <div className="aspect-video bg-slate-800">
            {a.capa_url ? (
              <img src={urlArquivo(a.capa_url)} alt="" className="h-full w-full object-cover" />
            ) : (
              <div className="flex h-full items-center justify-center">
                <Radio className="h-8 w-8 text-slate-600" />
              </div>
            )}
          </div>
          <div className="space-y-1 p-4">
            <p className="text-sm font-semibold capitalize text-sky-300">{dataHora(a.agendada_para)}</p>
            <p className="font-semibold text-white">{a.titulo}</p>
            <p className="text-xs text-slate-400">
              {a.disciplina_nome} · {a.turma_nome}
              {a.professor_nome ? ` · Prof. ${a.professor_nome}` : ''}
            </p>
            {a.descricao && <p className="line-clamp-3 whitespace-pre-line text-sm text-slate-300">{a.descricao}</p>}
            {a.youtube_url && (
              <a
                href={a.youtube_url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 pt-1 text-xs text-red-300 hover:underline"
              >
                Ativar lembrete no YouTube <ExternalLink className="h-3 w-3" />
              </a>
            )}
          </div>
        </li>
      ))}
    </ul>
  </section>
);

const ChatDaTurma: React.FC<{ turmaId: string }> = ({ turmaId }) => {
  const meuId = useAuthStore((s) => s.user?.id ?? '');
  const [conversaId, setConversaId] = useState<string | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  useEffect(() => {
    setConversaId(null);
    setErro(null);
    chatApi
      .abrirGrupoTurma(turmaId)
      .then((c) => setConversaId(c.id))
      .catch((e) => setErro(erroApi(e, 'Chat da turma indisponível.')));
  }, [turmaId]);

  if (erro) return <p className="p-4 text-sm text-slate-400">{erro}</p>;
  if (!conversaId) return <Loader2 className="m-4 h-5 w-5 animate-spin text-slate-400" />;
  return (
    <ConversaJanela
      conversaId={conversaId}
      meuId={meuId}
      isAdmin={false}
      onVoltar={() => undefined}
      onMudou={() => undefined}
      onOcultada={() => undefined}
    />
  );
};

/** Quem assiste: aluno (aulas da turma + abertas) e, em /ao-vivo, qualquer usuário logado (aulas abertas). */
export const AlunoAoVivoPage: React.FC = () => {
  const chatLigado = useModuloAtivo('chat');
  const [aulas, setAulas] = useState<AulaAoVivo[] | null>(null);
  const [agendadas, setAgendadas] = useState<AulaAoVivo[]>([]);
  const [selecionadaId, setSelecionadaId] = useState<string | null>(null);
  const [erro, setErro] = useState<string | null>(null);

  const carregar = useCallback(() => {
    aoVivoApi
      .aulasNoAr()
      .then((lista) => {
        setAulas(lista);
        setErro(null);
        setSelecionadaId((atual) => (atual && lista.some((a) => a.id === atual) ? atual : lista[0]?.id ?? null));
      })
      .catch((e) => setErro(erroApi(e, 'Não foi possível carregar as aulas ao vivo.')));
    aoVivoApi
      .aulasAgendadas()
      .then(setAgendadas)
      .catch(() => undefined);
  }, []);

  useIntervalo(carregar, INTERVALO_MS);

  const aula = aulas?.find((a) => a.id === selecionadaId) ?? null;

  return (
    <div className="space-y-4 p-4 md:p-6">
      <h1 className="flex items-center gap-2 text-2xl font-bold text-white">
        <Radio className="h-6 w-6 text-red-500" /> Aulas ao vivo
      </h1>
      {erro && <div className="rounded-xl border border-red-900 bg-red-950/50 px-4 py-3 text-sm text-red-300">{erro}</div>}

      {aulas === null ? (
        <Loader2 className="h-6 w-6 animate-spin text-slate-400" />
      ) : aulas.length === 0 ? (
        <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-8 text-center text-slate-400">
          Nenhuma aula ao vivo agora.{agendadas.length ? ' Veja abaixo as próximas.' : ''} Esta página se atualiza sozinha.
        </div>
      ) : (
        <>
          {aulas.length > 1 && (
            <div className="flex flex-wrap gap-2">
              {aulas.map((a) => (
                <button
                  key={a.id}
                  type="button"
                  onClick={() => setSelecionadaId(a.id)}
                  className={`rounded-xl px-3 py-2 text-sm font-semibold ${
                    a.id === selecionadaId ? 'bg-red-600 text-white' : 'bg-slate-800 text-slate-200 hover:bg-slate-700'
                  }`}
                >
                  {a.disciplina_nome}: {a.titulo}
                </button>
              ))}
            </div>
          )}
          {aula && (
            <div className={`grid gap-4 ${chatLigado && aula.turma_id ? 'xl:grid-cols-[minmax(0,1fr)_380px]' : ''}`}>
              <div className="space-y-3">
                {aula.embed?.embed_id ? (
                  <VideoEmbed key={aula.id} item={itemDoPlayer(aula)} />
                ) : (
                  <div className="flex aspect-video items-center justify-center rounded-2xl border border-slate-800 bg-slate-900 p-6 text-center text-slate-400">
                    A aula está no ar, mas o professor ainda não publicou o link. Aguarde: esta página se atualiza sozinha.
                  </div>
                )}
                <div>
                  <p className="flex items-center gap-2 text-lg font-semibold text-white">
                    <span className="rounded-full bg-red-600 px-2 py-0.5 text-xs font-bold">AO VIVO</span>
                    {aula.titulo}
                  </p>
                  <p className="text-sm text-slate-400">
                    {aula.disciplina_nome} · {aula.publico === 'todos' ? 'Aula aberta para todos' : aula.turma_nome}
                    {aula.professor_nome ? ` · Prof. ${aula.professor_nome}` : ''}
                  </p>
                </div>
              </div>
              {/* Chat da turma só nas aulas de turma (a aula aberta não tem turma). */}
              {chatLigado && aula.turma_id && (
                <div className="h-[70vh] min-h-[420px] overflow-hidden rounded-2xl border border-slate-800 bg-slate-900/60">
                  <ChatDaTurma turmaId={aula.turma_id} />
                </div>
              )}
            </div>
          )}
        </>
      )}

      {agendadas.length > 0 && <ProximasAulas aulas={agendadas} />}
    </div>
  );
};
