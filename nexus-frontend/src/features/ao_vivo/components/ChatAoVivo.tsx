import React, { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { Loader2 } from 'lucide-react';
import { AnexoEnviado, Mensagem, chatApi, erroApi } from '@/features/chat/api';
import { CompositorMensagem } from '@/features/chat/components/CompositorMensagem';
import { MensagemItem } from '@/features/chat/components/MensagemItem';
import { useIntervalo } from '@/features/chat/hooks/useIntervalo';
import { iniciais, mesclarMensagens } from '@/features/chat/utils';
import { useModuloAtivo } from '@/stores/instalacaoStore';
import { AulaAoVivo, MensagemYoutube, aoVivoApi } from '../api';

const INTERVALO_TURMA_MS = 4_000;
// O servidor só consulta o Google a cada 10 s por aula; perguntar mais seguido não traz nada novo.
const INTERVALO_YOUTUBE_MS = 10_000;
const PAGINA = 50;

type Destino = 'turma' | 'youtube' | 'ambos';
type Item =
  | { origem: 'turma'; chave: string; quando: number; m: Mensagem }
  | { origem: 'youtube'; chave: string; quando: number; y: MensagemYoutube };

/** O compositor mostra o erro de quem lança no formato do axios; este é um erro nosso, no mesmo formato. */
const falha = (detail: string) => ({ response: { data: { detail } } });

const hora = (v: string) => new Date(v).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });

const SeloOrigem: React.FC<{ origem: Item['origem'] }> = ({ origem }) => (
  <p className={`pt-2 text-[10px] font-bold uppercase tracking-wide ${origem === 'youtube' ? 'text-red-400' : 'text-blue-300'}`}>
    {origem === 'youtube' ? 'Chat do YouTube' : 'Chat da turma'}
  </p>
);

const MensagemDoYoutube: React.FC<{ y: MensagemYoutube }> = ({ y }) => (
  <div className="flex items-start gap-2">
    {y.autor_imagem ? (
      <img src={y.autor_imagem} alt="" referrerPolicy="no-referrer" className="mt-0.5 h-7 w-7 shrink-0 rounded-full bg-slate-700" />
    ) : (
      <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-slate-700 text-[10px] font-bold text-slate-200">
        {iniciais(y.autor_nome)}
      </span>
    )}
    <div className="min-w-0 flex-1 rounded-2xl rounded-tl-md bg-slate-800 px-3 py-2">
      <p className={`text-xs font-semibold ${y.autor_e_dono ? 'text-amber-300' : 'text-red-300'}`}>{y.autor_nome}</p>
      <p className="whitespace-pre-wrap break-words text-sm text-slate-100">{y.texto}</p>
      <p className="mt-0.5 text-right text-[10px] text-slate-400">{hora(y.publicado_em)}</p>
    </div>
  </div>
);

interface Props {
  aula: AulaAoVivo;
  meuId: string;
  /** Professor da aula (ou Admin): pode escrever também no chat do YouTube. */
  professor?: boolean;
}

/** Chat da aula: mensagens da turma e do chat do YouTube numa lista só, em ordem de horário. */
export const ChatAoVivo: React.FC<Props> = ({ aula, meuId, professor = false }) => {
  const chatLigado = useModuloAtivo('chat');
  const temTurma = chatLigado && !!aula.turma_id;
  const temYoutube = !!aula.youtube_broadcast_id;
  const noAr = aula.status === 'ao_vivo';

  const [conversaId, setConversaId] = useState<string | null>(null);
  const [turma, setTurma] = useState<Mensagem[] | null>(null);
  const [youtube, setYoutube] = useState<MensagemYoutube[]>([]);
  const [ultimoYt, setUltimoYt] = useState(0);
  const [aviso, setAviso] = useState<string | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [destino, setDestino] = useState<Destino>('ambos');

  const listaRef = useRef<HTMLDivElement>(null);
  const grudadoRef = useRef(true);
  const turmaRef = useRef<Mensagem[]>([]);
  turmaRef.current = turma ?? [];
  const ultimoYtRef = useRef(0);
  ultimoYtRef.current = ultimoYt;

  // Abre (ou cria) o grupo da turma e carrega a primeira página.
  useEffect(() => {
    let vivo = true;
    setConversaId(null);
    setTurma(temTurma ? null : []);
    setYoutube([]);
    setUltimoYt(0);
    setAviso(null);
    setErro(null);
    grudadoRef.current = true;
    if (!temTurma || !aula.turma_id) return undefined;
    chatApi
      .abrirGrupoTurma(aula.turma_id)
      .then(async (c) => {
        const ms = await chatApi.mensagens(c.id, { limite: PAGINA });
        if (!vivo) return;
        setConversaId(c.id);
        setTurma(ms);
      })
      .catch((e) => {
        if (!vivo) return;
        setTurma([]);
        setErro(erroApi(e, 'Chat da turma indisponível.'));
      });
    return () => { vivo = false; };
  }, [aula.id, aula.turma_id, temTurma]);

  useIntervalo(() => {
    if (!conversaId) return;
    const ultima = turmaRef.current[turmaRef.current.length - 1];
    chatApi
      .mensagens(conversaId, ultima ? { depois: ultima.criado_em, limite: 200 } : { limite: PAGINA })
      .then((novas) => novas.length && setTurma((m) => mesclarMensagens(m ?? [], novas)))
      .catch(() => undefined);
  }, INTERVALO_TURMA_MS, conversaId !== null);

  useIntervalo(() => {
    aoVivoApi
      .chatYoutube(aula.id, ultimoYtRef.current)
      .then((r) => {
        setAviso(r.aviso ?? null);
        if (!r.items.length) return;
        setUltimoYt(r.ultimo);
        setYoutube((atuais) => {
          const vistos = new Set(atuais.map((y) => y.yt_id));
          return [...atuais, ...r.items.filter((y) => !vistos.has(y.yt_id))];
        });
      })
      .catch(() => undefined);
  }, INTERVALO_YOUTUBE_MS, temYoutube && noAr);

  const itens = useMemo<Item[]>(() => {
    const lista: Item[] = [
      ...(turma ?? []).map((m) => ({ origem: 'turma' as const, chave: `t-${m.id}`, quando: new Date(m.criado_em).getTime(), m })),
      ...youtube.map((y) => ({ origem: 'youtube' as const, chave: `y-${y.yt_id}`, quando: new Date(y.publicado_em).getTime(), y })),
    ];
    return lista.sort((a, b) => a.quando - b.quando || a.chave.localeCompare(b.chave));
  }, [turma, youtube]);

  useLayoutEffect(() => {
    const el = listaRef.current;
    if (el && grudadoRef.current) el.scrollTop = el.scrollHeight;
  }, [itens]);

  const aoRolar = () => {
    const el = listaRef.current;
    if (el) grudadoRef.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80;
  };

  const podeTurma = conversaId !== null;
  const podeYoutube = professor && temYoutube && noAr;
  const destinoReal: Destino = podeTurma && podeYoutube ? destino : podeYoutube ? 'youtube' : 'turma';

  const enviar = async (texto: string | null, anexo: AnexoEnviado | null) => {
    const paraYoutube = destinoReal !== 'turma';
    const paraTurma = destinoReal !== 'youtube';
    if (paraYoutube && anexo) throw falha('Anexos e áudios só podem ser enviados para a turma.');
    grudadoRef.current = true;
    const [rt, ry] = await Promise.allSettled([
      paraTurma && conversaId ? chatApi.enviar(conversaId, texto, anexo) : Promise.resolve(null),
      paraYoutube && texto ? aoVivoApi.enviarChatYoutube(aula.id, texto) : Promise.resolve(),
    ]);
    if (rt.status === 'fulfilled' && rt.value) {
      const msg = rt.value;
      setTurma((m) => mesclarMensagens(m ?? [], [msg]));
    }
    if (rt.status === 'rejected') throw rt.reason;
    if (ry.status === 'rejected') {
      const motivo = erroApi(ry.reason, 'o YouTube recusou a mensagem.');
      throw falha(paraTurma ? `Enviada à turma, mas não ao YouTube: ${motivo}` : motivo);
    }
  };

  const carregando = turma === null;
  const motivoSomenteLeitura = !temTurma && !podeYoutube
    ? 'Neste chat você só acompanha as mensagens do YouTube.'
    : !podeTurma && !podeYoutube ? 'Carregando o chat…' : undefined;

  return (
    <div className="flex h-full min-h-0 flex-col">
      <div className="flex items-center justify-between border-b border-slate-800 px-3 py-2.5">
        <p className="font-semibold text-white">Chat da aula</p>
        <p className="text-xs text-slate-400">
          {[temTurma && 'Turma', temYoutube && 'YouTube'].filter(Boolean).join(' + ') || 'sem chat'}
        </p>
      </div>
      {(aviso || erro) && (
        <div className="border-b border-amber-900 bg-amber-950/60 px-3 py-1.5 text-xs text-amber-200">{erro ?? aviso}</div>
      )}
      <div ref={listaRef} onScroll={aoRolar} className="min-h-0 flex-1 space-y-2 overflow-y-auto px-3 pb-3">
        {carregando ? (
          <Loader2 className="m-4 h-5 w-5 animate-spin text-slate-400" />
        ) : itens.length === 0 ? (
          <p className="py-8 text-center text-sm text-slate-500">Nenhuma mensagem ainda.</p>
        ) : (
          itens.map((it, i) => (
            <React.Fragment key={it.chave}>
              {(i === 0 || itens[i - 1].origem !== it.origem) && <SeloOrigem origem={it.origem} />}
              {it.origem === 'turma' ? (
                <MensagemItem mensagem={it.m} minha={it.m.remetente_id === meuId} mostrarRemetente />
              ) : (
                <MensagemDoYoutube y={it.y} />
              )}
            </React.Fragment>
          ))
        )}
      </div>
      {podeTurma && podeYoutube && (
        <div className="flex items-center gap-2 border-t border-slate-800 px-3 pt-2 text-xs text-slate-400">
          Enviar para
          {(['turma', 'youtube', 'ambos'] as Destino[]).map((d) => (
            <button
              key={d}
              type="button"
              onClick={() => setDestino(d)}
              className={`rounded-lg px-2 py-1 font-semibold capitalize ${
                destino === d ? 'bg-red-600 text-white' : 'bg-slate-800 text-slate-300 hover:bg-slate-700'
              }`}
            >
              {d === 'youtube' ? 'YouTube' : d}
            </button>
          ))}
        </div>
      )}
      <CompositorMensagem
        desabilitado={!podeTurma && !podeYoutube}
        motivoDesabilitado={motivoSomenteLeitura}
        onEnviar={enviar}
      />
    </div>
  );
};
