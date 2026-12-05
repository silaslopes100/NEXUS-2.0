/**
 * Conexão do canal do YouTube numa janela popup.
 *
 * A sessão do NEXUS vive só em memória (authStore): mandar a aba inteira para o Google e voltar
 * descartaria os tokens e obrigaria a entrar de novo. Por isso o consentimento abre num popup e a
 * aba principal continua logada.
 *
 * O Google corta o ``window.opener`` do popup (Cross-Origin-Opener-Policy), então o aviso de volta
 * vai por ``BroadcastChannel``: o popup chega em ``ROTA_ADMIN_CANAL?youtube=...``, anuncia o
 * resultado e espera a confirmação de uma aba do NEXUS. Confirmado, ele se fecha sem carregar o app;
 * sem confirmação (popup bloqueado, navegador sem BroadcastChannel), segue o fluxo antigo na própria aba.
 */

export const ROTA_ADMIN_CANAL = '/admin/ao-vivo/youtube';

const CANAL = 'nexus:youtube-oauth';
const NOME_JANELA = 'nexus-youtube-oauth';
const ESPERA_CONFIRMACAO_MS = 1500;

export interface ResultadoConexao {
  ok: boolean;
  mensagem?: string;
}

type Mensagem = { tipo: 'resultado'; youtube: string; mensagem?: string } | { tipo: 'recebido' };

const temBroadcast = () => typeof BroadcastChannel !== 'undefined';

/**
 * Abre o popup já no clique (fora do clique o navegador o bloqueia) e o leva para a URL do Google
 * quando ela chegar. Sem popup, devolve ``null`` e quem chamou navega na própria aba.
 */
export const abrirPopupConexao = (): { ir: (url: string) => void; fechar: () => void } | null => {
  if (!temBroadcast()) return null;
  const largura = 520;
  const altura = 680;
  const esquerda = Math.max(0, window.screenX + (window.outerWidth - largura) / 2);
  const topo = Math.max(0, window.screenY + (window.outerHeight - altura) / 2);
  const popup = window.open(
    '',
    NOME_JANELA,
    `popup=yes,width=${largura},height=${altura},left=${Math.round(esquerda)},top=${Math.round(topo)}`,
  );
  if (!popup) return null;
  return {
    ir: (url) => {
      popup.location.href = url;
      popup.focus();
    },
    fechar: () => popup.close(),
  };
};

/** Aba principal: recebe o resultado vindo do popup. Devolve a função que para de ouvir. */
export const ouvirConexao = (aoReceber: (r: ResultadoConexao) => void): (() => void) => {
  if (!temBroadcast()) return () => undefined;
  const canal = new BroadcastChannel(CANAL);
  canal.onmessage = (ev: MessageEvent<Mensagem>) => {
    const msg = ev.data;
    if (!msg || msg.tipo !== 'resultado') return;
    canal.postMessage({ tipo: 'recebido' } satisfies Mensagem);
    aoReceber({ ok: msg.youtube === 'conectado', mensagem: msg.mensagem });
  };
  return () => canal.close();
};

/**
 * Popup: se esta página é a volta do Google e alguma aba do NEXUS confirmou o resultado, fecha a
 * janela e devolve ``true`` (o app não precisa ser montado). Caso contrário devolve ``false``.
 */
export const entregarResultadoDoPopup = async (): Promise<boolean> => {
  if (!temBroadcast() || window.location.pathname.replace(/\/$/, '') !== ROTA_ADMIN_CANAL) return false;
  const params = new URLSearchParams(window.location.search);
  const youtube = params.get('youtube');
  if (!youtube) return false;

  const canal = new BroadcastChannel(CANAL);
  const confirmado = await new Promise<boolean>((resolve) => {
    const limite = window.setTimeout(() => resolve(false), ESPERA_CONFIRMACAO_MS);
    canal.onmessage = (ev: MessageEvent<Mensagem>) => {
      if (ev.data?.tipo !== 'recebido') return;
      window.clearTimeout(limite);
      resolve(true);
    };
    canal.postMessage({ tipo: 'resultado', youtube, mensagem: params.get('mensagem') ?? undefined } satisfies Mensagem);
  });
  canal.close();
  if (!confirmado) return false;

  document.title = 'YouTube conectado';
  const raiz = document.getElementById('root');
  if (raiz) {
    raiz.textContent =
      youtube === 'conectado'
        ? 'Canal conectado. Pode fechar esta janela e voltar ao NEXUS.'
        : 'A conexão não foi concluída. Pode fechar esta janela e ver os detalhes no NEXUS.';
    raiz.setAttribute('style', 'font-family:system-ui,sans-serif;padding:2rem;color:#cbd5e1;background:#0f172a;min-height:100vh');
  }
  window.close();
  return true;
};
