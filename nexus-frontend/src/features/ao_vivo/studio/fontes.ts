/** Captura das fontes do estúdio: tela, câmera e microfone. */

export interface Dispositivos {
  cameras: MediaDeviceInfo[];
  microfones: MediaDeviceInfo[];
}

export async function listarDispositivos(): Promise<Dispositivos> {
  const todos = await navigator.mediaDevices.enumerateDevices();
  return {
    cameras: todos.filter((d) => d.kind === 'videoinput'),
    microfones: todos.filter((d) => d.kind === 'audioinput'),
  };
}

/** Tela/janela/aba, com o áudio dela quando o navegador permitir (Chrome: aba ou tela inteira). */
export function capturarTela(): Promise<MediaStream> {
  return navigator.mediaDevices.getDisplayMedia({
    video: { frameRate: { ideal: 30, max: 30 }, width: { ideal: 1920 }, height: { ideal: 1080 } },
    audio: true,
  });
}

export function capturarCamera(deviceId?: string): Promise<MediaStream> {
  return navigator.mediaDevices.getUserMedia({
    video: {
      deviceId: deviceId ? { exact: deviceId } : undefined,
      width: { ideal: 1280 },
      height: { ideal: 720 },
      frameRate: { ideal: 30 },
    },
    audio: false,
  });
}

export function capturarMicrofone(deviceId?: string): Promise<MediaStream> {
  return navigator.mediaDevices.getUserMedia({
    audio: {
      deviceId: deviceId ? { exact: deviceId } : undefined,
      echoCancellation: true,
      noiseSuppression: true,
      autoGainControl: true,
    },
    video: false,
  });
}

/** <video> mudo, fora da página, que serve de fonte para o canvas. */
export async function videoDoStream(stream: MediaStream): Promise<HTMLVideoElement> {
  const video = document.createElement('video');
  video.muted = true;
  video.playsInline = true;
  video.srcObject = stream;
  await video.play();
  return video;
}

export function pararStream(stream: MediaStream | null | undefined) {
  stream?.getTracks().forEach((t) => t.stop());
}

/** Mensagem amigável para erros de permissão/dispositivo. */
export function erroDeCaptura(e: unknown, oque: string): string {
  const nome = (e as { name?: string })?.name;
  if (nome === 'NotAllowedError') return `Permissão negada para ${oque}. Libere no cadeado da barra de endereço.`;
  if (nome === 'NotFoundError' || nome === 'OverconstrainedError') return `Nenhum dispositivo de ${oque} encontrado.`;
  if (nome === 'NotReadableError') return `O dispositivo de ${oque} está em uso por outro programa.`;
  if (nome === 'AbortError') return '';
  return `Não foi possível acessar ${oque}.`;
}
