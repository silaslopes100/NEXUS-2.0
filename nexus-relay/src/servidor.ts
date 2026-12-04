/**
 * Servidor do relay: GET /health e WebSocket em /ingest.
 *
 * 1º frame (texto, até 5 s): {token}. O destino (RTMP + chave do canal da escola) vem cifrado no
 * token, emitido pelo backend; o navegador não o escolhe. Depois de validar, inicia o ffmpeg e
 * responde {tipo: 'pronto'}; os frames binários seguintes (webm) vão para o stdin do ffmpeg.
 * Métricas do ffmpeg seguem ao cliente a cada ~2 s. Uma sessão por `sid` (aula): uma conexão
 * nova da mesma aula derruba a anterior.
 */
import http from 'node:http';
import { WebSocketServer, type RawData, type WebSocket } from 'ws';
import type { Config } from './config.js';
import { argumentos, destinoRtmp, iniciarProcesso, lerProgresso, type Iniciador, type ProcessoFfmpeg, type Progresso } from './ffmpeg.js';
import {
  FECHAMENTO,
  Recusa,
  lerInicio,
  mascarar,
  origemPermitida,
  validarDestino,
  validarToken,
} from './validacao.js';

const PRAZO_INICIO_MS = 5_000;
const INTERVALO_METRICAS_MS = 2_000;
const PRAZO_ENCERRAR_MS = 5_000;
const MAX_FRAME = 8 * 1024 * 1024;
const LIMITE_FILA_STDIN = 16 * 1024 * 1024;

export interface Dependencias {
  iniciar?: Iniciador;
  log?: (mensagem: string) => void;
}

interface Sessao {
  sid: string;
  socket: WebSocket;
  ffmpeg: ProcessoFfmpeg;
  encerrar: (codigo: number, motivo: string) => void;
}

export interface Relay {
  servidor: http.Server;
  sessoes: Map<string, Sessao>;
  fechar: () => Promise<void>;
}

export function criarRelay(cfg: Config, deps: Dependencias = {}): Relay {
  const iniciar = deps.iniciar ?? iniciarProcesso;
  const log = deps.log ?? ((m: string) => console.log(`[relay] ${new Date().toISOString()} ${m}`));
  const sessoes = new Map<string, Sessao>();

  const servidor = http.createServer((req, res) => {
    if (req.method === 'GET' && req.url?.split('?')[0] === '/health') {
      res.writeHead(200, { 'content-type': 'application/json' });
      res.end(JSON.stringify({ ok: true, sessoes: sessoes.size, modo: cfg.saidaTeste ? 'teste' : 'youtube' }));
      return;
    }
    res.writeHead(404, { 'content-type': 'application/json' });
    res.end(JSON.stringify({ erro: 'não encontrado' }));
  });

  const wss = new WebSocketServer({ noServer: true, maxPayload: MAX_FRAME, perMessageDeflate: false });

  servidor.on('upgrade', (req, socket, cabeca) => {
    if (req.url?.split('?')[0] !== '/ingest') {
      socket.end('HTTP/1.1 404 Not Found\r\n\r\n');
      return;
    }
    wss.handleUpgrade(req, socket, cabeca, (ws) => conectar(ws, req.headers.origin));
  });

  const fecharCom = (ws: WebSocket, codigo: number, motivo: string) => {
    if (ws.readyState === ws.OPEN || ws.readyState === ws.CONNECTING) ws.close(codigo, motivo.slice(0, 120));
  };

  function conectar(ws: WebSocket, origem: string | undefined) {
    if (!origemPermitida(origem, cfg.origensPermitidas)) {
      log(`origem recusada: ${origem ?? '(nenhuma)'}`);
      fecharCom(ws, FECHAMENTO.origem, 'Origem não permitida.');
      return;
    }
    const prazo = setTimeout(() => fecharCom(ws, FECHAMENTO.pedidoInvalido, 'Tempo esgotado para iniciar.'), PRAZO_INICIO_MS);
    ws.once('message', (dados: RawData, binario: boolean) => {
      clearTimeout(prazo);
      try {
        if (binario) throw new Recusa(FECHAMENTO.pedidoInvalido, 'A primeira mensagem deve ser o pedido de início.');
        const inicio = lerInicio(dados.toString());
        const cred = validarToken(inicio.token, cfg.segredo);
        validarDestino(cred.destino.rtmpUrl, cred.destino.streamKey);
        if (!sessoes.has(cred.sid) && sessoes.size >= cfg.maxSessoes) {
          throw new Recusa(FECHAMENTO.ocupado, 'Servidor de transmissão lotado. Tente em instantes.');
        }
        abrirSessao(ws, cred.sid, cred.usuario, cred.destino.rtmpUrl, cred.destino.streamKey);
      } catch (e) {
        const r = e instanceof Recusa ? e : new Recusa(FECHAMENTO.pedidoInvalido, 'Pedido inválido.');
        log(`conexão recusada (${r.codigo}): ${r.message}`);
        fecharCom(ws, r.codigo, r.message);
      }
    });
    ws.on('close', () => clearTimeout(prazo));
  }

  function abrirSessao(ws: WebSocket, sid: string, usuario: string, rtmpUrl: string, chave: string) {
    const anterior = sessoes.get(sid);
    if (anterior) anterior.encerrar(FECHAMENTO.substituida, 'Substituída por uma nova conexão.');

    const destino = cfg.saidaTeste || destinoRtmp(rtmpUrl, chave);
    const ffmpeg = iniciar(cfg.ffmpeg, argumentos(destino));
    const rotulo = `aula ${sid} (usuário ${usuario}, chave ${mascarar(chave, chave)})`;
    log(`início: ${rotulo} -> ${cfg.saidaTeste ? cfg.saidaTeste : mascarar(destino, chave)}`);

    let ultimo: Progresso = {};
    let encerrada = false;
    let ultimasLinhas: string[] = [];

    const metricas = setInterval(() => {
      if (ws.readyState === ws.OPEN && (ultimo.fps !== undefined || ultimo.kbps !== undefined)) {
        ws.send(JSON.stringify({ tipo: 'metricas', ...ultimo }));
      }
    }, INTERVALO_METRICAS_MS);

    let resto = '';
    ffmpeg.stderr?.on('data', (parte: Buffer) => {
      resto += parte.toString();
      const linhas = resto.split(/[\r\n]+/);
      resto = linhas.pop() ?? '';
      for (const linha of linhas) {
        if (!linha.trim()) continue;
        const p = lerProgresso(linha);
        if (p) ultimo = p;
        else ultimasLinhas = [...ultimasLinhas, mascarar(linha, chave)].slice(-5);
      }
    });

    const encerrar = (codigo: number, motivo: string) => {
      if (encerrada) return;
      encerrada = true;
      clearInterval(metricas);
      if (sessoes.get(sid)?.socket === ws) sessoes.delete(sid);
      ffmpeg.stdin?.end();
      const matar = setTimeout(() => {
        if (ffmpeg.exitCode === null) ffmpeg.kill('SIGKILL');
      }, PRAZO_ENCERRAR_MS);
      matar.unref?.();
      fecharCom(ws, codigo, motivo);
      log(`fim: ${rotulo} (${codigo} ${motivo})`);
    };

    sessoes.set(sid, { sid, socket: ws, ffmpeg, encerrar });

    ffmpeg.on('error', (erro) => {
      log(`ffmpeg não iniciou para ${rotulo}: ${erro.message}`);
      if (ws.readyState === ws.OPEN) ws.send(JSON.stringify({ tipo: 'erro', mensagem: 'O servidor de transmissão está sem o ffmpeg.' }));
      encerrar(FECHAMENTO.falhaEnvio, 'Falha ao iniciar o envio.');
    });
    ffmpeg.on('exit', (codigo, sinal) => {
      if (encerrada) return;
      const detalhe = ultimasLinhas.join(' | ');
      log(`ffmpeg saiu (${codigo ?? sinal}) em ${rotulo}: ${detalhe}`);
      if (ws.readyState === ws.OPEN) {
        ws.send(JSON.stringify({ tipo: 'erro', mensagem: 'O envio para o YouTube parou. Reconectando…' }));
      }
      encerrar(FECHAMENTO.falhaEnvio, 'O envio para o YouTube parou.');
    });

    ffmpeg.stdin?.on('error', () => undefined); // EPIPE quando o ffmpeg cai: tratado no 'exit'

    ws.on('message', (dados: RawData, binario: boolean) => {
      if (!binario || encerrada || !ffmpeg.stdin) return;
      const pedaco = Array.isArray(dados) ? Buffer.concat(dados) : Buffer.from(dados as ArrayBuffer);
      ffmpeg.stdin.write(pedaco);
      if (ffmpeg.stdin.writableLength > LIMITE_FILA_STDIN) {
        encerrar(FECHAMENTO.falhaEnvio, 'O servidor não está dando conta do vídeo.');
      }
    });
    ws.on('close', () => encerrar(1000, 'cliente saiu'));
    ws.on('error', () => encerrar(1011, 'erro na conexão'));

    ws.send(JSON.stringify({ tipo: 'pronto' }));
  }

  const fechar = () =>
    new Promise<void>((resolve) => {
      for (const s of [...sessoes.values()]) s.encerrar(1001, 'Servidor reiniciando.');
      wss.close();
      servidor.close(() => resolve());
      servidor.closeAllConnections?.();
    });

  return { servidor, sessoes, fechar };
}
