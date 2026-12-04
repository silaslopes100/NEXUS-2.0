import React, { useState } from 'react';
import { CircleDot, ExternalLink, Eye, EyeOff, Loader2, Radio, Square, Youtube } from 'lucide-react';
import { erroApi } from '@/features/chat/api';
import { AulaAoVivo, aoVivoApi } from '../api';
import type { EstadoTransmissao, Metricas } from '../studio/transmissor';
import { Painel, botao, botaoPrimario, campo, formatarDuracao } from './ui';

export const RTMP_YOUTUBE = 'rtmp://a.rtmp.youtube.com/live2';

interface Props {
  aula: AulaAoVivo;
  onAula: (a: AulaAoVivo) => void;
  estado: EstadoTransmissao;
  mensagem: string | null;
  metricas: Metricas | null;
  gravando: boolean;
  onIniciar: (rtmpUrl: string, chave: string) => void;
  onEncerrar: () => void;
  onGravar: () => void;
}

const ROTULO: Record<EstadoTransmissao, string> = {
  parado: 'Fora do ar',
  conectando: 'Conectando…',
  no_ar: 'AO VIVO',
  reconectando: 'Reconectando…',
  erro: 'Falha na transmissão',
};

export const ControlesAoVivo: React.FC<Props> = ({
  aula,
  onAula,
  estado,
  mensagem,
  metricas,
  gravando,
  onIniciar,
  onEncerrar,
  onGravar,
}) => {
  const [chave, setChave] = useState('');
  const [mostrarChave, setMostrarChave] = useState(false);
  const [rtmp, setRtmp] = useState(RTMP_YOUTUBE);
  const [link, setLink] = useState(aula.youtube_url ?? '');
  const [salvando, setSalvando] = useState(false);
  const [erroLink, setErroLink] = useState<string | null>(null);
  const [buscandoChave, setBuscandoChave] = useState(false);
  const [erroChave, setErroChave] = useState<string | null>(null);
  // Aula agendada pelo NEXUS no canal da escola: servidor e chave vêm da API na hora de iniciar.
  const agendadaNoYoutube = !!aula.youtube_broadcast_id;

  const transmitindo = estado === 'conectando' || estado === 'no_ar' || estado === 'reconectando';
  const encerrada = aula.status === 'encerrada';

  const salvarLink = async () => {
    setSalvando(true);
    setErroLink(null);
    try {
      const nova = await aoVivoApi.atualizar(aula.id, { youtube_url: link.trim() });
      onAula(nova);
      setLink(nova.youtube_url ?? '');
    } catch (e) {
      setErroLink(erroApi(e, 'Link inválido.'));
    } finally {
      setSalvando(false);
    }
  };

  const iniciarAgendada = async () => {
    setBuscandoChave(true);
    setErroChave(null);
    try {
      const { rtmp_url, stream_key } = await aoVivoApi.chaveYoutube(aula.id);
      onIniciar(rtmp_url, stream_key);
    } catch (e) {
      setErroChave(erroApi(e, 'Não foi possível obter a chave da transmissão no YouTube.'));
    } finally {
      setBuscandoChave(false);
    }
  };

  return (
    <Painel titulo="Transmissão (YouTube)">
      <div className="space-y-3">
        <div
          className={`flex items-center justify-between rounded-xl px-3 py-2 text-sm font-bold ${
            estado === 'no_ar'
              ? 'bg-red-600 text-white'
              : estado === 'erro'
                ? 'bg-red-950 text-red-300'
                : transmitindo
                  ? 'bg-amber-500/20 text-amber-300'
                  : 'bg-slate-800 text-slate-300'
          }`}
        >
          <span className="flex items-center gap-2">
            {transmitindo && estado !== 'no_ar' ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Radio className="h-4 w-4" />
            )}
            {ROTULO[estado]}
          </span>
          {metricas && transmitindo && <span className="font-mono">{formatarDuracao(metricas.segundosNoAr)}</span>}
        </div>
        {metricas && transmitindo && (
          <p className="font-mono text-xs text-slate-400">
            envio {metricas.kbpsEnvio} kbps
            {metricas.kbpsSaida !== undefined && ` · YouTube ${Math.round(metricas.kbpsSaida)} kbps`}
            {metricas.fps !== undefined && ` · ${Math.round(metricas.fps)} fps`}
            {metricas.velocidade !== undefined && ` · ${metricas.velocidade.toFixed(2)}x`}
          </p>
        )}
        {mensagem && <p className="text-xs text-amber-300">{mensagem}</p>}

        {!encerrada && agendadaNoYoutube && (
          <>
            <p className="flex items-start gap-2 rounded-xl bg-slate-800/70 px-3 py-2 text-xs text-slate-300">
              <Youtube className="mt-0.5 h-4 w-4 shrink-0 text-red-500" />
              <span>
                Agendada no canal da escola. A chave é carregada sozinha e a live entra no ar assim que o vídeo chega ao
                YouTube.{' '}
                {aula.youtube_url && (
                  <a
                    href={aula.youtube_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-0.5 text-sky-400 hover:underline"
                  >
                    Abrir no YouTube <ExternalLink className="h-3 w-3" />
                  </a>
                )}
              </span>
            </p>
            {erroChave && <p className="text-xs text-red-400">{erroChave}</p>}
            {transmitindo ? (
              <button type="button" className={`${botao} w-full border-red-700 text-red-300`} onClick={onEncerrar}>
                <Square className="h-4 w-4" /> Encerrar aula
              </button>
            ) : (
              <button
                type="button"
                className={`${botaoPrimario} w-full`}
                disabled={buscandoChave}
                onClick={() => void iniciarAgendada()}
              >
                {buscandoChave ? <Loader2 className="h-4 w-4 animate-spin" /> : <Radio className="h-4 w-4" />}{' '}
                {estado === 'erro' ? 'Tentar de novo' : 'Iniciar transmissão'}
              </button>
            )}
          </>
        )}

        {!encerrada && !agendadaNoYoutube && (
          <>
            <label className="block text-xs text-slate-400">
              Chave de transmissão
              <div className="mt-1 flex gap-2">
                <input
                  type={mostrarChave ? 'text' : 'password'}
                  autoComplete="off"
                  spellCheck={false}
                  className={campo}
                  value={chave}
                  onChange={(e) => setChave(e.target.value)}
                  disabled={transmitindo}
                  placeholder="xxxx-xxxx-xxxx-xxxx-xxxx"
                />
                <button
                  type="button"
                  className={botao}
                  onClick={() => setMostrarChave((v) => !v)}
                  aria-label={mostrarChave ? 'Ocultar chave' : 'Mostrar chave'}
                >
                  {mostrarChave ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
              <span className="mt-1 block text-[11px] text-slate-500">
                YouTube Studio → Transmitir ao vivo → Chave da transmissão. Não é salva.
              </span>
            </label>
            <details className="text-xs text-slate-400">
              <summary className="cursor-pointer">Servidor RTMP</summary>
              <input
                className={`${campo} mt-1`}
                value={rtmp}
                onChange={(e) => setRtmp(e.target.value)}
                disabled={transmitindo}
              />
            </details>

            {transmitindo ? (
              <button type="button" className={`${botao} w-full border-red-700 text-red-300`} onClick={onEncerrar}>
                <Square className="h-4 w-4" /> Encerrar aula
              </button>
            ) : (
              <button
                type="button"
                className={`${botaoPrimario} w-full`}
                disabled={!chave.trim() || !rtmp.trim()}
                onClick={() => onIniciar(rtmp.trim(), chave.trim())}
              >
                <Radio className="h-4 w-4" /> {estado === 'erro' ? 'Tentar de novo' : 'Iniciar transmissão'}
              </button>
            )}
          </>
        )}

        <button type="button" className={`${botao} w-full`} onClick={onGravar}>
          <CircleDot className={`h-4 w-4 ${gravando ? 'animate-pulse text-red-400' : ''}`} />
          {gravando ? 'Parar e baixar gravação' : 'Gravar no computador'}
        </button>

        {!agendadaNoYoutube && (
          <div className="border-t border-slate-800 pt-3">
            <label className="block text-xs text-slate-400">
              Link público da live (para os alunos)
              <input
                className={`${campo} mt-1`}
                value={link}
                onChange={(e) => setLink(e.target.value)}
                placeholder="https://youtube.com/live/..."
                disabled={encerrada}
              />
            </label>
            {erroLink && <p className="mt-1 text-xs text-red-400">{erroLink}</p>}
            {!encerrada && (
              <button
                type="button"
                className={`${botao} mt-2 w-full`}
                disabled={salvando || link.trim() === (aula.youtube_url ?? '')}
                onClick={() => void salvarLink()}
              >
                {salvando && <Loader2 className="h-4 w-4 animate-spin" />} Publicar link para a turma
              </button>
            )}
          </div>
        )}
      </div>
    </Painel>
  );
};
