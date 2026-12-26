import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, CheckCircle2, Layers, Loader2 } from 'lucide-react';
import { erroApi } from '@/features/chat/api';
import { useAuthStore } from '@/stores/authStore';
import { AulaAoVivo, SlideArquivo, aoVivoApi, baseAoVivo, urlDoRelay } from '../api';
import { ChatAoVivo } from '../components/ChatAoVivo';
import { ControlesAoVivo } from '../components/ControlesAoVivo';
import { PainelCenas } from '../components/PainelCenas';
import { PainelFontes } from '../components/PainelFontes';
import { PainelMixer } from '../components/PainelMixer';
import { PainelSlides } from '../components/PainelSlides';
import { Compositor } from '../studio/Compositor';
import { CENAS, type CenaId, type ConfigPip, PIP_PADRAO, type Transicao, cenaDoAtalho } from '../studio/cenas';
import {
  type Dispositivos,
  capturarCamera,
  capturarMicrofone,
  capturarTela,
  erroDeCaptura,
  listarDispositivos,
  pararStream,
  videoDoStream,
} from '../studio/fontes';
import type { ModoFundo } from '../studio/fundoVirtual';
import { GravacaoLocal, baixarArquivo, nomeDaGravacao } from '../studio/gravacaoLocal';
import { MixerAudio } from '../studio/mixerAudio';
import { DocumentoSlides } from '../studio/slides';
import { type EstadoTransmissao, type Metricas, Transmissor } from '../studio/transmissor';

const digitando = (alvo: EventTarget | null) =>
  alvo instanceof HTMLElement && (alvo.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(alvo.tagName));

export const EstudioPage: React.FC = () => {
  const { id = '' } = useParams();
  const meuId = useAuthStore((s) => s.user?.id ?? '');
  const ehAdmin = useAuthStore((s) => s.hasRole(['admin']));
  // Incluir a aula finalizada no AVA: Admin e professor EAD (editores do AVA).
  const podeIncluirAva = useAuthStore((s) => s.hasRole(['admin']) || s.user?.professor_tipo === 'ead');
  const base = baseAoVivo(ehAdmin);
  const [aula, setAula] = useState<AulaAoVivo | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);

  // Motor do estúdio (vive enquanto a página estiver aberta).
  const compositorRef = useRef<Compositor | null>(null);
  const [mixer, setMixer] = useState<MixerAudio | null>(null);
  const mixerRef = useRef<MixerAudio | null>(null);
  mixerRef.current = mixer;
  const saidaVideoRef = useRef<MediaStream | null>(null);
  if (!compositorRef.current) compositorRef.current = new Compositor();
  const compositor = compositorRef.current;
  const previewRef = useRef<HTMLDivElement>(null);

  // Fontes
  const [dispositivos, setDispositivos] = useState<Dispositivos>({ cameras: [], microfones: [] });
  const [cameraId, setCameraId] = useState('');
  const [microfoneId, setMicrofoneId] = useState('');
  const streams = useRef<{ tela: MediaStream | null; camera: MediaStream | null; microfone: MediaStream | null }>({
    tela: null,
    camera: null,
    microfone: null,
  });
  const [ligadas, setLigadas] = useState({ tela: false, camera: false, microfone: false, telaAudio: false });
  const [versaoMixer, setVersaoMixer] = useState(0);
  const [fundo, setFundo] = useState<ModoFundo>('nenhum');
  const [carregandoFundo, setCarregandoFundo] = useState(false);

  // Cenas
  const [cena, setCena] = useState<CenaId>(CENAS[0].id);
  const [transicao, setTransicao] = useState<Transicao>('fade');
  const [pip, setPip] = useState<ConfigPip>({ ...PIP_PADRAO });

  // Slides
  const [documento, setDocumento] = useState<DocumentoSlides | null>(null);
  const [slideAberto, setSlideAberto] = useState<string | null>(null);
  const [pagina, setPagina] = useState(1);
  const [abrindoPdf, setAbrindoPdf] = useState(false);

  // Transmissão e gravação
  const transmissorRef = useRef<Transmissor | null>(null);
  const [estado, setEstado] = useState<EstadoTransmissao>('parado');
  const [mensagem, setMensagem] = useState<string | null>(null);
  const [metricas, setMetricas] = useState<Metricas | null>(null);
  const gravacaoRef = useRef(new GravacaoLocal());
  const [gravando, setGravando] = useState(false);
  const aulaRef = useRef<AulaAoVivo | null>(null);
  aulaRef.current = aula;

  useEffect(() => {
    aoVivoApi.obter(id).then(setAula).catch((e) => setErro(erroApi(e, 'Aula ao vivo não encontrada.')));
  }, [id]);

  // Liga o motor e devolve tudo ao sair da página (o mixer nasce aqui: o StrictMode monta duas vezes).
  useEffect(() => {
    const novoMixer = new MixerAudio();
    setMixer(novoMixer);
    compositor.iniciar();
    const host = previewRef.current;
    if (host) {
      compositor.canvas.className = 'h-full w-full rounded-xl bg-slate-950 object-contain';
      host.appendChild(compositor.canvas);
    }
    const atualizarDispositivos = () => listarDispositivos().then(setDispositivos).catch(() => undefined);
    void atualizarDispositivos();
    navigator.mediaDevices?.addEventListener?.('devicechange', atualizarDispositivos);
    const s = streams.current;
    const gravacao = gravacaoRef.current;
    return () => {
      navigator.mediaDevices?.removeEventListener?.('devicechange', atualizarDispositivos);
      transmissorRef.current?.parar();
      void gravacao.parar();
      compositor.parar();
      pararStream(s.tela);
      pararStream(s.camera);
      pararStream(s.microfone);
      s.tela = s.camera = s.microfone = null;
      compositor.fontes = { tela: null, camera: null, slide: null };
      saidaVideoRef.current = null;
      void novoMixer.fechar();
    };
  }, [compositor]);

  useEffect(() => () => void documento?.fechar(), [documento]);

  // Aviso ao fechar a aba durante a transmissão.
  useEffect(() => {
    if (estado === 'parado' || estado === 'erro') return;
    const segurar = (e: BeforeUnloadEvent) => {
      e.preventDefault();
      e.returnValue = '';
    };
    window.addEventListener('beforeunload', segurar);
    return () => window.removeEventListener('beforeunload', segurar);
  }, [estado]);

  // ------------------------------------------------------------------ fontes

  const onTela = async (ligar: boolean) => {
    await mixerRef.current?.retomar();
    setAviso(null);
    pararStream(streams.current.tela);
    streams.current.tela = null;
    compositor.fontes.tela = null;
    mixerRef.current?.remover('tela');
    if (ligar) {
      try {
        const stream = await capturarTela();
        streams.current.tela = stream;
        compositor.fontes.tela = await videoDoStream(stream);
        mixerRef.current?.conectar('tela', stream);
        stream.getVideoTracks()[0]?.addEventListener('ended', () => void onTela(false));
        setLigadas((l) => ({ ...l, tela: true, telaAudio: stream.getAudioTracks().length > 0 }));
        setVersaoMixer((v) => v + 1);
        return;
      } catch (e) {
        const msg = erroDeCaptura(e, 'compartilhar a tela');
        if (msg) setAviso(msg);
      }
    }
    setLigadas((l) => ({ ...l, tela: false, telaAudio: false }));
    setVersaoMixer((v) => v + 1);
  };

  const onCamera = async (ligar: boolean, deviceId?: string) => {
    await mixerRef.current?.retomar();
    setAviso(null);
    pararStream(streams.current.camera);
    streams.current.camera = null;
    compositor.fontes.camera = null;
    if (deviceId !== undefined) setCameraId(deviceId);
    if (ligar) {
      try {
        const stream = await capturarCamera(deviceId || undefined);
        streams.current.camera = stream;
        compositor.fontes.camera = await videoDoStream(stream);
        setLigadas((l) => ({ ...l, camera: true }));
        void listarDispositivos().then(setDispositivos); // rótulos aparecem após a permissão
        return;
      } catch (e) {
        setAviso(erroDeCaptura(e, 'a câmera'));
      }
    }
    setLigadas((l) => ({ ...l, camera: false }));
  };

  const onFundo = async (modo: ModoFundo, arquivo?: File) => {
    setAviso(null);
    setCarregandoFundo(true);
    try {
      let imagem: ImageBitmap | undefined;
      if (arquivo) {
        try {
          imagem = await createImageBitmap(arquivo);
        } catch {
          setAviso('Não foi possível abrir essa imagem. Use JPG, PNG ou WebP.');
          return;
        }
      }
      await compositor.fundoCamera.ativar(modo, imagem);
      setFundo(modo);
    } catch {
      setAviso('Não foi possível carregar o fundo virtual neste navegador.');
    } finally {
      setCarregandoFundo(false);
    }
  };

  const onMicrofone = async (ligar: boolean, deviceId?: string) => {
    await mixerRef.current?.retomar();
    setAviso(null);
    pararStream(streams.current.microfone);
    streams.current.microfone = null;
    mixerRef.current?.remover('microfone');
    if (deviceId !== undefined) setMicrofoneId(deviceId);
    if (ligar) {
      try {
        const stream = await capturarMicrofone(deviceId || undefined);
        streams.current.microfone = stream;
        mixerRef.current?.conectar('microfone', stream);
        setLigadas((l) => ({ ...l, microfone: true }));
        setVersaoMixer((v) => v + 1);
        void listarDispositivos().then(setDispositivos);
        return;
      } catch (e) {
        setAviso(erroDeCaptura(e, 'o microfone'));
      }
    }
    setLigadas((l) => ({ ...l, microfone: false }));
    setVersaoMixer((v) => v + 1);
  };

  // ------------------------------------------------------------------ cenas e slides

  const trocarCena = useCallback(
    (nova: CenaId) => {
      compositor.trocarCena(nova);
      setCena(nova);
    },
    [compositor],
  );

  useEffect(() => {
    compositor.transicao = transicao;
  }, [compositor, transicao]);

  useEffect(() => {
    compositor.pip = pip;
  }, [compositor, pip]);

  const abrirSlides = async (slide: SlideArquivo | null) => {
    setSlideAberto(slide?.id ?? null);
    setDocumento(null);
    compositor.fontes.slide = null;
    if (!slide) return;
    setAbrindoPdf(true);
    try {
      const doc = await DocumentoSlides.abrir(slide.arquivo_url);
      setDocumento(doc);
      setPagina(1);
      if (cena !== 'slides_camera') trocarCena('slides_camera');
    } catch {
      setAviso('Não foi possível abrir o PDF.');
      setSlideAberto(null);
    } finally {
      setAbrindoPdf(false);
    }
  };

  useEffect(() => {
    if (!documento) return;
    let vivo = true;
    documento
      .pagina(pagina)
      .then((bmp) => {
        if (vivo) compositor.fontes.slide = bmp;
      })
      .catch(() => undefined);
    // Pré-carrega a próxima página para a troca ser instantânea.
    if (pagina < documento.total) void documento.pagina(pagina + 1).catch(() => undefined);
    return () => {
      vivo = false;
    };
  }, [compositor, documento, pagina]);

  const irParaPagina = useCallback(
    (n: number) => {
      if (documento) setPagina(Math.min(documento.total, Math.max(1, n)));
    },
    [documento],
  );

  useEffect(() => {
    const tecla = (e: KeyboardEvent) => {
      if (digitando(e.target) || e.ctrlKey || e.metaKey || e.altKey) return;
      const c = cenaDoAtalho(e.key);
      if (c) {
        trocarCena(c.id);
        e.preventDefault();
      } else if (e.key === 'ArrowRight' || e.key === 'PageDown') {
        irParaPagina(pagina + 1);
        e.preventDefault();
      } else if (e.key === 'ArrowLeft' || e.key === 'PageUp') {
        irParaPagina(pagina - 1);
        e.preventDefault();
      }
    };
    window.addEventListener('keydown', tecla);
    return () => window.removeEventListener('keydown', tecla);
  }, [trocarCena, irParaPagina, pagina]);

  // ------------------------------------------------------------------ saída

  const saida = (): MediaStream => {
    if (!saidaVideoRef.current) saidaVideoRef.current = compositor.capturar();
    const audio = mixerRef.current ? [mixerRef.current.trilha] : [];
    return new MediaStream([...saidaVideoRef.current.getVideoTracks(), ...audio]);
  };

  const iniciar = async () => {
    await mixerRef.current?.retomar();
    setMensagem(null);
    setMetricas(null);
    transmissorRef.current?.parar();
    const t = new Transmissor({
      stream: saida(),
      obterAcesso: async () => {
        const r = await aoVivoApi.tokenRelay(id);
        return { token: r.token, url: urlDoRelay(r.relay_url) };
      },
      onEstado: (e, msg) => {
        setEstado(e);
        setMensagem(msg ?? null);
        if (e === 'no_ar' && aulaRef.current?.status === 'preparando') {
          aoVivoApi.iniciar(id).then(setAula).catch((err) => setMensagem(erroApi(err)));
        }
      },
      onMetricas: setMetricas,
    });
    transmissorRef.current = t;
    t.iniciar();
  };

  const alternarGravacao = async () => {
    const g = gravacaoRef.current;
    if (g.gravando) {
      const blob = await g.parar();
      setGravando(false);
      if (blob) baixarArquivo(blob, nomeDaGravacao(aula?.titulo ?? 'aula'));
    } else {
      await mixerRef.current?.retomar();
      g.iniciar(saida());
      setGravando(true);
    }
  };

  const encerrar = async () => {
    if (!window.confirm('Encerrar a aula ao vivo? A transmissão para o YouTube será finalizada.')) return;
    transmissorRef.current?.parar();
    transmissorRef.current = null;
    setMetricas(null);
    if (gravacaoRef.current.gravando) await alternarGravacao();
    try {
      setAula(await aoVivoApi.encerrar(id));
    } catch (e) {
      setMensagem(erroApi(e, 'Não foi possível registrar o encerramento.'));
    }
  };

  // ------------------------------------------------------------------ tela

  if (erro) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center gap-4 bg-slate-950 p-6 text-slate-200">
        <p>{erro}</p>
        <Link to={base} className="text-sky-400 hover:underline">
          Voltar para Aulas ao vivo
        </Link>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-950 text-white">
      <header className="flex flex-wrap items-center gap-3 border-b border-slate-800 px-4 py-3">
        <Link
          to={base}
          className="rounded-lg p-2 text-slate-300 hover:bg-slate-800"
          aria-label="Voltar"
          onClick={(e) => {
            if (estado !== 'parado' && estado !== 'erro' && !window.confirm('Sair do estúdio encerra a transmissão. Continuar?'))
              e.preventDefault();
          }}
        >
          <ArrowLeft className="h-5 w-5" />
        </Link>
        <div className="min-w-0 flex-1">
          <h1 className="truncate text-lg font-bold">{aula?.titulo ?? 'Estúdio ao vivo'}</h1>
          {aula && (
            <p className="truncate text-xs text-slate-400">
              {aula.publico === 'todos' ? 'Para todos os alunos' : aula.turma_nome} · {aula.disciplina_nome}
              {aula.status === 'encerrada' && ' · aula encerrada'}
            </p>
          )}
        </div>
        {!aula && <Loader2 className="h-5 w-5 animate-spin text-slate-400" />}
      </header>

      {aviso && <div className="border-b border-amber-900 bg-amber-950/60 px-4 py-2 text-sm text-amber-200">{aviso}</div>}

      <main className="grid gap-4 p-4 xl:grid-cols-[260px_minmax(0,1fr)_340px]">
        <div className="space-y-4">
          <PainelFontes
            dispositivos={dispositivos}
            cameraId={cameraId}
            microfoneId={microfoneId}
            cameraLigada={ligadas.camera}
            microfoneLigado={ligadas.microfone}
            telaCompartilhada={ligadas.tela}
            telaTemAudio={ligadas.telaAudio}
            onCamera={(l, d) => void onCamera(l, d)}
            onMicrofone={(l, d) => void onMicrofone(l, d)}
            onTela={(l) => void onTela(l)}
            fundo={fundo}
            carregandoFundo={carregandoFundo}
            onFundo={(m, a) => void onFundo(m, a)}
          />
          {mixer && <PainelMixer mixer={mixer} versao={versaoMixer} />}
        </div>

        <div className="space-y-4">
          <div ref={previewRef} className="aspect-video w-full overflow-hidden rounded-2xl border border-slate-800 bg-black" />
          <PainelCenas
            cena={cena}
            onCena={trocarCena}
            transicao={transicao}
            onTransicao={setTransicao}
            pip={pip}
            onPip={setPip}
          />
        </div>

        <div className="space-y-4">
          {aula?.status === 'encerrada' && podeIncluirAva && (
            <section className="rounded-2xl border border-emerald-800/60 bg-emerald-950/30 p-4">
              <h2 className="flex items-center gap-2 font-semibold text-emerald-200">
                <CheckCircle2 className="h-5 w-5" /> Aula finalizada
              </h2>
              {aula.ava_aula_id ? (
                <p className="mt-1 text-sm text-slate-300">Esta aula já foi incluída no AVA da disciplina.</p>
              ) : (
                <>
                  <p className="mt-1 text-sm text-slate-300">
                    Inclua a gravação (vídeo da live no YouTube) como aula no AVA de {aula.disciplina_nome}.
                  </p>
                  <Link
                    to={`${base}/${aula.id}/incluir-ava`}
                    className="mt-3 inline-flex items-center gap-2 rounded-xl bg-emerald-500 px-4 py-2 text-sm font-bold text-slate-950 hover:bg-emerald-400"
                  >
                    <Layers className="h-4 w-4" /> Incluir no AVA
                  </Link>
                </>
              )}
            </section>
          )}
          {aula && (
            <ControlesAoVivo
              aula={aula}
              estado={estado}
              mensagem={mensagem}
              metricas={metricas}
              gravando={gravando}
              onIniciar={() => void iniciar()}
              onEncerrar={() => void encerrar()}
              onGravar={() => void alternarGravacao()}
            />
          )}
          {aula && (
            <div className="h-[460px] overflow-hidden rounded-2xl border border-slate-800 bg-slate-900/60">
              <ChatAoVivo aula={aula} meuId={meuId} professor />
            </div>
          )}
          {aula && (
            <PainelSlides
              turmaId={aula.turma_id}
              documento={documento}
              slideAbertoId={slideAberto}
              pagina={pagina}
              carregando={abrindoPdf}
              onAbrir={(s) => void abrirSlides(s)}
              onPagina={irParaPagina}
            />
          )}
        </div>
      </main>
    </div>
  );
};
