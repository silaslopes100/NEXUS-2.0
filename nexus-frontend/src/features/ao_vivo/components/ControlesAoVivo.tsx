import React from 'react';
import { CircleDot, ExternalLink, Loader2, Radio, Square, Youtube } from 'lucide-react';
import { Link } from 'react-router-dom';
import type { AulaAoVivo } from '../api';
import type { EstadoTransmissao, Metricas } from '../studio/transmissor';
import { Painel, botao, botaoPrimario, formatarDuracao } from './ui';

interface Props {
  aula: AulaAoVivo;
  estado: EstadoTransmissao;
  mensagem: string | null;
  metricas: Metricas | null;
  gravando: boolean;
  onIniciar: () => void;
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

/**
 * Controles da transmissão. A aula só vai ao ar na live agendada no canal do YouTube da escola: o destino
 * vem cifrado no token do backend, então aqui não há campo de chave nem de servidor.
 */
export const ControlesAoVivo: React.FC<Props> = ({
  aula,
  estado,
  mensagem,
  metricas,
  gravando,
  onIniciar,
  onEncerrar,
  onGravar,
}) => {
  const transmitindo = estado === 'conectando' || estado === 'no_ar' || estado === 'reconectando';
  const encerrada = aula.status === 'encerrada';
  const noCanal = !!aula.youtube_broadcast_id;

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
            {transmitindo && estado !== 'no_ar' ? <Loader2 className="h-4 w-4 animate-spin" /> : <Radio className="h-4 w-4" />}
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

        {!encerrada && !noCanal && (
          <p className="rounded-xl border border-amber-900 bg-amber-950/40 px-3 py-2 text-xs text-amber-200">
            Esta aula não está agendada no canal do YouTube da escola, então não pode ir ao ar. Agende-a em{' '}
            <Link to="/professor/ao-vivo" className="underline">
              Aulas ao vivo
            </Link>
            .
          </p>
        )}

        {!encerrada && noCanal && (
          <>
            <p className="flex items-start gap-2 rounded-xl bg-slate-800/70 px-3 py-2 text-xs text-slate-300">
              <Youtube className="mt-0.5 h-4 w-4 shrink-0 text-red-500" />
              <span>
                Transmite na live agendada no canal da escola, que entra no ar assim que o vídeo chega ao YouTube.{' '}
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
            {transmitindo ? (
              <button type="button" className={`${botao} w-full border-red-700 text-red-300`} onClick={onEncerrar}>
                <Square className="h-4 w-4" /> Encerrar aula
              </button>
            ) : (
              <button type="button" className={`${botaoPrimario} w-full`} onClick={onIniciar}>
                <Radio className="h-4 w-4" /> {estado === 'erro' ? 'Tentar de novo' : 'Iniciar transmissão'}
              </button>
            )}
          </>
        )}

        <button type="button" className={`${botao} w-full`} onClick={onGravar}>
          <CircleDot className={`h-4 w-4 ${gravando ? 'animate-pulse text-red-400' : ''}`} />
          {gravando ? 'Parar e baixar gravação' : 'Gravar no computador'}
        </button>
      </div>
    </Painel>
  );
};
