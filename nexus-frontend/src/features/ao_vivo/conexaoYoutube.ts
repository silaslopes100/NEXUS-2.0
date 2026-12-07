/**
 * Conexão do canal do YouTube numa janela popup.
 *
 * A sessão do NEXUS vive só em memória (authStore): mandar a aba inteira para o Google e voltar
 * descartaria os tokens e obrigaria a entrar de novo. Por isso o consentimento abre num popup e a
 * aba principal continua logada.
 *
 * A página de volta (``ROTA_ADMIN_CANAL?youtube=...``) é sempre um carregamento novo, portanto sem
 * sessão: montar o app ali só levaria ao login. Ela nunca monta o app: avisa a aba do NEXUS, mostra o
 * resultado e tenta fechar (no popup fecha; na própria aba oferece o link de volta). O Google
 * corta o ``window.opener`` (Cross-Origin-Opener-Policy), então o aviso vai por ``BroadcastChannel``
 * e, de reserva, pelo evento ``storage`` do localStorage. Mesmo que nenhum aviso chegue, a conexão já
 * está salva no servidor: a aba recarrega o status do canal quando volta a ter foco.
 */

export const ROTA_ADMIN_CANAL = '/admin/ao-vivo/youtube';
/** Onde fica o painel do canal (Parâmetros & Configurações). */
export const ROTA_PAINEL_CANAL = '/admin/configuracoes?aba=youtube';

const CANAL = 'nexus:youtube-oauth';
const CHAVE_STORAGE = 'nexus:youtube-oauth-resultado';
const NOME_JANELA = 'nexus-youtube-oauth';

export interface ResultadoConexao {
  ok: boolean;
  mensagem?: string;
}

interface Aviso {
  youtube: string;
  mensagem?: string;
  /** Identifica o aviso (evita tratar o mesmo resultado duas vezes, por canais diferentes). */
  id: string;
}

const temBroadcast = () => typeof BroadcastChannel !== 'undefined';

/**
 * Abre o popup já no clique (fora do clique o navegador o bloqueia) e o leva para a URL do Google
 * quando ela chegar. Sem popup, devolve ``null`` e quem chamou navega na própria aba.
 */
export const abrirPopupConexao = (): { ir: (url: string) => void; fechar: () => void } | null => {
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
  let ultimo = '';
  const tratar = (aviso: Aviso | null | undefined) => {
    if (!aviso?.youtube || aviso.id === ultimo) return;
    ultimo = aviso.id;
    aoReceber({ ok: aviso.youtube === 'conectado', mensagem: aviso.mensagem });
  };

  const canal = temBroadcast() ? new BroadcastChannel(CANAL) : null;
  if (canal) canal.onmessage = (ev: MessageEvent<Aviso>) => tratar(ev.data);

  const aoMudarStorage = (ev: StorageEvent) => {
    if (ev.key !== CHAVE_STORAGE || !ev.newValue) return;
    try {
      tratar(JSON.parse(ev.newValue) as Aviso);
    } catch {
      /* valor inválido */
    }
  };
  window.addEventListener('storage', aoMudarStorage);

  return () => {
    canal?.close();
    window.removeEventListener('storage', aoMudarStorage);
  };
};

/**
 * Volta do Google (``ROTA_ADMIN_CANAL?youtube=...``): avisa a aba do NEXUS, mostra o resultado e tenta
 * fechar a janela. Devolve ``true`` nesse caso (o app não deve ser montado).
 */
export const entregarResultadoDoPopup = (): boolean => {
  if (window.location.pathname.replace(/\/$/, '') !== ROTA_ADMIN_CANAL) return false;
  const params = new URLSearchParams(window.location.search);
  const youtube = params.get('youtube');
  if (!youtube) return false;

  const aviso: Aviso = {
    youtube,
    mensagem: params.get('mensagem') ?? undefined,
    id: `${Date.now()}-${Math.random().toString(36).slice(2)}`,
  };
  if (temBroadcast()) {
    const canal = new BroadcastChannel(CANAL);
    canal.postMessage(aviso);
    canal.close();
  }
  try {
    localStorage.setItem(CHAVE_STORAGE, JSON.stringify(aviso));
    localStorage.removeItem(CHAVE_STORAGE);
  } catch {
    /* armazenamento indisponível: a aba recarrega o canal ao ganhar foco */
  }

  const ok = youtube === 'conectado';
  document.title = ok ? 'YouTube conectado' : 'Conexão com o YouTube';
  const raiz = document.getElementById('root');
  if (raiz) {
    raiz.setAttribute(
      'style',
      'font-family:system-ui,sans-serif;padding:2rem;color:#cbd5e1;background:#0f172a;min-height:100vh;' +
        'display:flex;flex-direction:column;gap:1rem;align-items:flex-start',
    );
    const titulo = document.createElement('p');
    titulo.style.cssText = `font-size:1.1rem;font-weight:600;color:${ok ? '#6ee7b7' : '#fca5a5'}`;
    titulo.textContent = ok ? 'Canal do YouTube conectado.' : 'A conexão não foi concluída.';
    const texto = document.createElement('p');
    texto.textContent = ok
      ? 'Pode fechar esta janela e voltar ao NEXUS.'
      : aviso.mensagem || 'Feche esta janela e tente de novo pelo NEXUS.';
    const botao = document.createElement('button');
    botao.textContent = 'Fechar janela';
    botao.style.cssText =
      'padding:.5rem 1rem;border-radius:.75rem;border:1px solid #334155;background:#1e293b;color:#fff;cursor:pointer';
    botao.onclick = () => window.close();
    // Fora de um popup o navegador ignora window.close(): o link leva de volta ao NEXUS.
    const link = document.createElement('a');
    link.href = ROTA_PAINEL_CANAL;
    link.textContent = 'Ir para o NEXUS';
    link.style.cssText = 'color:#7dd3fc;text-decoration:underline';
    raiz.replaceChildren(titulo, texto, botao, link);
  }
  // Fecha sozinha quando der certo; no erro deixa a mensagem visível.
  if (ok) window.setTimeout(() => window.close(), 300);
  return true;
};
