"""Cliente mínimo da YouTube Data API v3 (OAuth do Google + transmissões ao vivo).

Usa httpx direto, sem as bibliotecas do Google. O ``transport`` é injetável para os testes.
Fluxo de agendamento: ``liveBroadcasts.insert`` (título, descrição, horário, visibilidade) →
``liveStreams.insert`` (entrada RTMP 720p30) → ``liveBroadcasts.bind`` → ``thumbnails.set`` (capa).
Com ``enableAutoStart``/``enableAutoStop`` a live entra e sai do ar sozinha quando o vídeo do relay
chega e para.
"""
from __future__ import annotations

import hashlib
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional
from urllib.parse import urlencode

import httpx

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
REVOKE_URL = "https://oauth2.googleapis.com/revoke"
API = "https://www.googleapis.com/youtube/v3"
UPLOAD_API = "https://www.googleapis.com/upload/youtube/v3"
ESCOPO = "https://www.googleapis.com/auth/youtube"

TITULO_MAX = 100          # limite do YouTube (caracteres)
DESCRICAO_MAX_BYTES = 5000

# Motivos do Google -> mensagem para o usuário.
_MENSAGENS = {
    "liveStreamingNotEnabled": "O canal do YouTube não tem transmissões ao vivo habilitadas. Ative em "
                               "YouTube Studio → Transmitir ao vivo (a liberação pode levar até 24 h).",
    "invalidScheduledStartTime": "Data e hora de início inválidas: escolha um horário no futuro.",
    "quotaExceeded": "A cota diária da API do YouTube acabou. Tente de novo amanhã.",
    "rateLimitExceeded": "Muitas requisições ao YouTube agora. Tente de novo em alguns minutos.",
    "invalid_grant": "O acesso ao canal do YouTube foi revogado ou expirou. Peça ao administrador para "
                     "reconectar o canal.",
    "redundantTransition": "A transmissão já está nesse estado no YouTube.",
    "invalidTransition": "O YouTube não permite essa mudança de estado agora.",
    "liveBroadcastNotFound": "A transmissão não existe mais no YouTube.",
    "liveChatEnded": "O chat desta transmissão já foi encerrado no YouTube.",
    "liveChatDisabled": "O chat está desativado nesta transmissão do YouTube.",
    "liveChatNotFound": "O chat desta transmissão não existe no YouTube.",
    "forbidden": "O YouTube não permitiu esta ação no chat da transmissão.",
}
_CAPA_RECUSADA = ("O YouTube recusou a capa. Para usar capas personalizadas o canal precisa ser verificado "
                  "(YouTube Studio → Configurações → Canal → Qualificação de recursos).")


class YouTubeErro(Exception):
    """Falha numa chamada ao Google. ``motivo`` é o ``reason``/``error`` do Google."""

    def __init__(self, status_http: int, motivo: str, mensagem: str) -> None:
        super().__init__(mensagem)
        self.status_http = status_http
        self.motivo = motivo
        self.mensagem = mensagem

    @property
    def token_revogado(self) -> bool:
        return self.motivo in ("invalid_grant", "unauthorized_client")


def _erro(resp: httpx.Response, capa: bool = False) -> YouTubeErro:
    motivo, detalhe = "erro", resp.text[:300]
    try:
        corpo = resp.json()
        err = corpo.get("error")
        if isinstance(err, dict):
            detalhe = err.get("message") or detalhe
            motivos = err.get("errors") or []
            if motivos and motivos[0].get("reason"):
                motivo = motivos[0]["reason"]
        elif isinstance(err, str):
            motivo, detalhe = err, corpo.get("error_description") or err
    except ValueError:
        pass
    if capa and resp.status_code in (400, 403):
        return YouTubeErro(resp.status_code, motivo, _CAPA_RECUSADA)
    return YouTubeErro(resp.status_code, motivo, _MENSAGENS.get(motivo, f"O YouTube recusou o pedido: {detalhe}"))


def texto_youtube(texto: Optional[str], limite: int, em_bytes: bool = False) -> str:
    """O YouTube recusa '<' e '>' em título e descrição, e limita o tamanho."""
    limpo = (texto or "").replace("<", "‹").replace(">", "›").strip()
    if not em_bytes:
        return limpo[:limite]
    dados = limpo.encode("utf-8")[:limite]
    return dados.decode("utf-8", errors="ignore")


def horario_youtube(quando: Optional[datetime]) -> str:
    """``scheduledStartTime`` é obrigatório e não pode estar no passado: no mínimo daqui a 1 minuto."""
    minimo = datetime.now(timezone.utc) + timedelta(minutes=1)
    if quando is None or quando < minimo:
        quando = minimo
    return quando.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def url_do_video(broadcast_id: str) -> str:
    return f"https://www.youtube.com/watch?v={broadcast_id}"


# Access tokens duram ~1 h; o cache evita trocar o refresh token a cada chamada (por instância).
_cache_access: Dict[str, tuple] = {}


class YouTubeApi:
    def __init__(self, client_id: str, client_secret: str, transport: Optional[httpx.AsyncBaseTransport] = None):
        self.client_id = client_id
        self.client_secret = client_secret
        self.transport = transport

    def _cliente(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(transport=self.transport, timeout=httpx.Timeout(30.0, connect=10.0))

    # ------------------------------------------------------------------ OAuth

    def url_autorizacao(self, state: str, redirect_uri: str) -> str:
        return f"{AUTH_URL}?" + urlencode({
            "client_id": self.client_id, "redirect_uri": redirect_uri, "response_type": "code",
            "scope": ESCOPO, "access_type": "offline", "prompt": "consent",
            "include_granted_scopes": "true", "state": state,
        })

    async def trocar_codigo(self, code: str, redirect_uri: str) -> Dict[str, Any]:
        async with self._cliente() as c:
            r = await c.post(TOKEN_URL, data={
                "code": code, "client_id": self.client_id, "client_secret": self.client_secret,
                "redirect_uri": redirect_uri, "grant_type": "authorization_code",
            })
        if r.status_code != 200:
            raise _erro(r)
        return r.json()

    async def access_token(self, refresh_token: str) -> str:
        chave = hashlib.sha256(refresh_token.encode()).hexdigest()
        em_cache = _cache_access.get(chave)
        if em_cache and em_cache[1] > time.time() + 60:
            return em_cache[0]
        async with self._cliente() as c:
            r = await c.post(TOKEN_URL, data={
                "refresh_token": refresh_token, "client_id": self.client_id,
                "client_secret": self.client_secret, "grant_type": "refresh_token",
            })
        if r.status_code != 200:
            _cache_access.pop(chave, None)
            raise _erro(r)
        dados = r.json()
        _cache_access[chave] = (dados["access_token"], time.time() + int(dados.get("expires_in", 3600)))
        return dados["access_token"]

    async def revogar(self, token: str) -> None:
        async with self._cliente() as c:
            await c.post(REVOKE_URL, data={"token": token})

    # ------------------------------------------------------------------ API

    async def _chamar(self, metodo: str, url: str, access: str, *, params: Optional[dict] = None,
                      json: Optional[dict] = None, conteudo: Optional[bytes] = None,
                      tipo: Optional[str] = None, capa: bool = False) -> Dict[str, Any]:
        headers = {"Authorization": f"Bearer {access}"}
        if tipo:
            headers["Content-Type"] = tipo
        async with self._cliente() as c:
            r = await c.request(metodo, url, params=params, json=json, content=conteudo, headers=headers)
        if r.status_code >= 400:
            raise _erro(r, capa=capa)
        return r.json() if r.content else {}

    async def meu_canal(self, access: str) -> Dict[str, Optional[str]]:
        dados = await self._chamar("GET", f"{API}/channels", access, params={"part": "snippet", "mine": "true"})
        itens = dados.get("items") or []
        if not itens:
            raise YouTubeErro(404, "semCanal", "A conta Google escolhida não tem um canal do YouTube.")
        canal = itens[0]
        snippet = canal.get("snippet") or {}
        imagem = ((snippet.get("thumbnails") or {}).get("default") or {}).get("url")
        return {"id": canal["id"], "titulo": snippet.get("title"), "imagem": imagem}

    def _corpo_broadcast(self, d: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "snippet": {
                "title": texto_youtube(d["titulo"], TITULO_MAX),
                "description": texto_youtube(d.get("descricao"), DESCRICAO_MAX_BYTES, em_bytes=True),
                "scheduledStartTime": horario_youtube(d.get("agendada_para")),
            },
            "status": {"privacyStatus": d.get("visibilidade") or "unlisted", "selfDeclaredMadeForKids": False},
        }

    async def criar_transmissao(self, access: str, d: Dict[str, Any]) -> Dict[str, str]:
        corpo = self._corpo_broadcast(d)
        corpo["contentDetails"] = {"enableAutoStart": True, "enableAutoStop": True, "enableDvr": True,
                                   "recordFromStart": True, "enableEmbed": True, "latencyPreference": "low"}
        broadcast = await self._chamar("POST", f"{API}/liveBroadcasts", access,
                                       params={"part": "snippet,status,contentDetails"}, json=corpo)
        try:
            stream = await self._chamar("POST", f"{API}/liveStreams", access, params={"part": "snippet,cdn,contentDetails"},
                                        json={"snippet": {"title": texto_youtube(f"NEXUS · {d['titulo']}", TITULO_MAX)},
                                              "cdn": {"ingestionType": "rtmp", "resolution": "720p", "frameRate": "30fps"},
                                              "contentDetails": {"isReusable": False}})
            await self._chamar("POST", f"{API}/liveBroadcasts/bind", access,
                               params={"id": broadcast["id"], "streamId": stream["id"], "part": "id,contentDetails"})
        except YouTubeErro:
            # Não deixa uma transmissão órfã no canal.
            try:
                await self._chamar("DELETE", f"{API}/liveBroadcasts", access, params={"id": broadcast["id"]})
            except YouTubeErro:
                pass
            raise
        return {"broadcast_id": broadcast["id"], "stream_id": stream["id"]}

    async def atualizar_transmissao(self, access: str, broadcast_id: str, d: Dict[str, Any]) -> None:
        corpo = {"id": broadcast_id, **self._corpo_broadcast(d)}
        await self._chamar("PUT", f"{API}/liveBroadcasts", access, params={"part": "snippet,status"}, json=corpo)

    async def enviar_capa(self, access: str, broadcast_id: str, conteudo: bytes, mime: str) -> None:
        await self._chamar("POST", f"{UPLOAD_API}/thumbnails/set", access,
                           params={"videoId": broadcast_id, "uploadType": "media"},
                           conteudo=conteudo, tipo=mime, capa=True)

    async def chave(self, access: str, stream_id: str) -> Dict[str, str]:
        dados = await self._chamar("GET", f"{API}/liveStreams", access, params={"part": "cdn", "id": stream_id})
        itens = dados.get("items") or []
        if not itens:
            raise YouTubeErro(404, "liveStreamNotFound", "A entrada de vídeo da transmissão não existe mais no YouTube.")
        info = (itens[0].get("cdn") or {}).get("ingestionInfo") or {}
        return {"rtmp_url": info.get("ingestionAddress") or "rtmp://a.rtmp.youtube.com/live2",
                "stream_key": info.get("streamName") or ""}

    async def encerrar(self, access: str, broadcast_id: str) -> None:
        await self._chamar("POST", f"{API}/liveBroadcasts/transition", access,
                           params={"broadcastStatus": "complete", "id": broadcast_id, "part": "status"})

    async def excluir(self, access: str, broadcast_id: str, stream_id: Optional[str]) -> None:
        await self._chamar("DELETE", f"{API}/liveBroadcasts", access, params={"id": broadcast_id})
        if stream_id:
            try:
                await self._chamar("DELETE", f"{API}/liveStreams", access, params={"id": stream_id})
            except YouTubeErro:
                pass

    # ------------------------------------------------------------------ chat da live

    async def chat_id(self, access: str, broadcast_id: str) -> Optional[str]:
        dados = await self._chamar("GET", f"{API}/liveBroadcasts", access, params={"part": "snippet", "id": broadcast_id})
        itens = dados.get("items") or []
        return ((itens[0].get("snippet") or {}).get("liveChatId")) if itens else None

    async def ler_chat(self, access: str, chat_id: str, page_token: Optional[str]) -> Dict[str, Any]:
        """Mensagens novas desde ``page_token`` (5 un. de cota por chamada)."""
        params = {"liveChatId": chat_id, "part": "snippet,authorDetails", "maxResults": 200}
        if page_token:
            params["pageToken"] = page_token
        dados = await self._chamar("GET", f"{API}/liveChat/messages", access, params=params)
        itens = []
        for m in dados.get("items") or []:
            snippet, autor = m.get("snippet") or {}, m.get("authorDetails") or {}
            # Só texto comum e Super Chat com texto; eventos (entrada, banimento…) são ignorados.
            texto = snippet.get("displayMessage") or (snippet.get("textMessageDetails") or {}).get("messageText")
            if snippet.get("type") not in ("textMessageEvent", "superChatEvent") or not texto or not m.get("id"):
                continue
            itens.append({"yt_id": m["id"], "autor_nome": autor.get("displayName") or "YouTube",
                          "autor_imagem": autor.get("profileImageUrl"), "autor_e_dono": bool(autor.get("isChatOwner")),
                          "texto": texto,
                          "publicado_em": snippet.get("publishedAt") or datetime.now(timezone.utc).isoformat()})
        return {"items": itens, "next_token": dados.get("nextPageToken"),
                "intervalo_ms": int(dados.get("pollingIntervalMillis") or 0)}

    async def enviar_chat(self, access: str, chat_id: str, texto: str) -> None:
        await self._chamar("POST", f"{API}/liveChat/messages", access, params={"part": "snippet"},
                           json={"snippet": {"liveChatId": chat_id, "type": "textMessageEvent",
                                             "textMessageDetails": {"messageText": texto}}})
