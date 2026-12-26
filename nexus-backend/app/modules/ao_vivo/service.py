"""Regras do módulo `ao_vivo`: sessões de aula ao vivo, agendamento no YouTube, token do relay e slides.

Toda aula é transmitida no canal do YouTube da escola, conectado pelo admin: a aula nasce agendada nele e
o token do relay leva o destino (servidor + chave dessa live) cifrado. O navegador do professor não
escolhe para onde transmitir nem vê a chave.
"""
from __future__ import annotations

import logging
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote, urlparse

import base64
import hashlib
import json

import httpx
import jwt
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fastapi import HTTPException, status

from app.core.blob_upload import MB, EscopoUpload
from app.core.config import settings
from app.core.crypto import SecretCryptoError, decrypt_secret, encrypt_secret
from app.modules.ao_vivo.repository import AoVivoRepositoryInterface, get_ao_vivo_repository
from app.modules.ao_vivo.schemas import ArquivoIn, AulaCreate, AulaUpdate, IncluirAvaIn, SlideCreate
from app.modules.ao_vivo.youtube import YouTubeApi, YouTubeErro, url_do_video
from app.modules.auth.roles import perfil_do_usuario
from app.modules.auth.schemas import UserResponse
from app.modules.instalacao.licenca import FUSO
from app.modules.notificacoes import notificar_usuarios
from app.modules.ava.embed import resolver_embed

logger = logging.getLogger(__name__)

RELAY_AUDIENCIA = "nexus-relay"
RELAY_VALIDADE_S = 120
OAUTH_AUDIENCIA = "nexus-youtube-oauth"
OAUTH_VALIDADE = timedelta(minutes=10)
_LIMITE_LISTA = 100
# Chat do YouTube: uma consulta ao Google por aula a cada 10 s (5 un. de cota cada), seja quem for que peça.
_CHAT_INTERVALO_S = 10
_CHAT_PAGINA = 100
_CHAT_TEXTO_MAX = 200  # limite do YouTube por mensagem
# Aulas agendadas continuam na lista do aluno até 3 h depois do horário (atrasos).
_TOLERANCIA_AGENDADA = timedelta(hours=3)

SLIDES_UPLOAD = EscopoUpload(
    prefixo="ao_vivo",
    categorias={"documento": (50 * MB, {"application/pdf": "pdf"})},
    rota_local="/ao-vivo/slides/local",
    rotulo="estúdio ao vivo",
    nome_item="Arquivo de slides",
)

# Capa da live: o YouTube aceita JPEG/PNG de até 2 MB (recomendado 1280x720).
CAPAS_UPLOAD = EscopoUpload(
    prefixo="ao_vivo_capas",
    categorias={"imagem": (2 * MB, {"image/jpeg": "jpg", "image/png": "png"})},
    rota_local="/ao-vivo/capas/local",
    rotulo="capa da aula ao vivo",
    nome_item="Imagem de capa",
)

# status atual -> ação -> novo status
_TRANSICOES = {
    "iniciar": {"preparando": "ao_vivo"},
    "encerrar": {"preparando": "encerrada", "ao_vivo": "encerrada"},
}

# Campos que, alterados no NEXUS, são repassados à transmissão no YouTube.
_CAMPOS_YOUTUBE = ("titulo", "descricao", "agendada_para", "visibilidade")

_transporte_youtube: Optional[httpx.AsyncBaseTransport] = None


def set_youtube_transport(transporte: Optional[httpx.AsyncBaseTransport]) -> None:
    """Testes: troca o transporte HTTP das chamadas ao Google."""
    global _transporte_youtube
    _transporte_youtube = transporte


def youtube_configurado() -> bool:
    return bool(settings.YOUTUBE_CLIENT_ID and settings.YOUTUBE_CLIENT_SECRET and settings.YOUTUBE_TOKEN_KEY)


def redirect_uri_youtube() -> str:
    base = settings.PUBLIC_API_URL or "http://localhost:8000"
    return settings.YOUTUBE_REDIRECT_URI or f"{base}/ao-vivo/youtube/callback"


# Para onde o Google devolve o admin depois de conectar o canal (tela do painel admin).
ROTA_ADMIN_CANAL = "/admin/ao-vivo/youtube"


def selar_destino(rtmp_url: str, chave: str, segredo: str) -> str:
    """Cifra o destino para o relay: AES-256-GCM, chave = SHA-256("nexus-relay-destino:" + RELAY_SECRET).

    Formato: base64url(nonce de 12 bytes || texto cifrado || tag de 16 bytes), sem padding.
    """
    chave_aes = hashlib.sha256(f"nexus-relay-destino:{segredo}".encode()).digest()
    nonce = secrets.token_bytes(12)
    cifrado = AESGCM(chave_aes).encrypt(nonce, json.dumps({"rtmpUrl": rtmp_url, "streamKey": chave}).encode(), None)
    return base64.urlsafe_b64encode(nonce + cifrado).decode().rstrip("=")


def _agora() -> datetime:
    return datetime.now(timezone.utc)


def _eh_admin(user: UserResponse) -> bool:
    return perfil_do_usuario(user) == "admin"


def _nao_encontrada() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, detail="Aula ao vivo não encontrada.")


def _embed(youtube_url: Optional[str]) -> Optional[Dict[str, Any]]:
    if not youtube_url:
        return None
    try:
        return resolver_embed(youtube_url)
    except HTTPException:
        return None


def _saida(aula: Dict[str, Any]) -> Dict[str, Any]:
    return {**aula, "embed": _embed(aula.get("youtube_url"))}


def _texto(valor: Optional[str]) -> Optional[str]:
    limpo = (valor or "").strip()
    return limpo or None


def _validar_agendamento(quando: datetime) -> datetime:
    if quando.tzinfo is None:
        quando = quando.replace(tzinfo=timezone.utc)
    agora = _agora()
    if quando < agora - timedelta(minutes=5):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Escolha uma data e hora no futuro.")
    if quando > agora + timedelta(days=365):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Agende com no máximo um ano de antecedência.")
    return quando


def _validar_capa(arquivo: ArquivoIn) -> Tuple[str, str]:
    v = CAPAS_UPLOAD.validar_anexo(url=arquivo.url, pathname=arquivo.pathname, nome=arquivo.nome,
                                   mime=arquivo.mime, tamanho=arquivo.tamanho)
    return v.url, v.storage_key


async def _ler_capa(url: str) -> Tuple[bytes, str]:
    mime = "image/png" if url.lower().endswith(".png") else "image/jpeg"
    if url.startswith(CAPAS_UPLOAD.local_url_prefix):
        return CAPAS_UPLOAD.caminho_local(url.rsplit("/", 1)[1]).read_bytes(), mime
    async with httpx.AsyncClient(timeout=20.0) as c:
        r = await c.get(url)
        r.raise_for_status()
        return r.content, mime


def _http(e: YouTubeErro) -> HTTPException:
    if e.token_revogado or e.motivo in ("liveStreamingNotEnabled", "semCanal"):
        codigo = status.HTTP_409_CONFLICT
    elif e.motivo == "invalidScheduledStartTime":
        codigo = status.HTTP_422_UNPROCESSABLE_ENTITY
    elif e.motivo in ("quotaExceeded", "rateLimitExceeded") or e.status_http >= 500:
        codigo = status.HTTP_503_SERVICE_UNAVAILABLE
    else:
        codigo = status.HTTP_502_BAD_GATEWAY
    return HTTPException(codigo, detail=e.mensagem)


def _validar_volta(volta: str) -> str:
    """A origem do frontend para onde o Google devolve o admin: só as liberadas no CORS (ou localhost em dev)."""
    v = (volta or "").strip().rstrip("/")
    alvo = urlparse(v)
    if alvo.scheme not in ("http", "https") or not alvo.hostname or alvo.path or alvo.query:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Origem inválida.")
    if v in [o.rstrip("/") for o in settings.CORS_ORIGINS]:
        return v
    if settings.ENVIRONMENT.lower() != "production" and alvo.hostname in ("localhost", "127.0.0.1"):
        return v
    raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Origem não permitida.")


def _avisar_turma(aula: Dict[str, Any], titulo: str, mensagem: Optional[str]) -> None:
    """Alunos da turma da aula. Aula aberta a todos não avisa."""
    # shortcut: aula "para todos" seria um aviso a cada aluno da instalação; avisar por licença da disciplina se pedirem.
    if aula.get("turma_id"):
        notificar_usuarios(turma_id=str(aula["turma_id"]), titulo=titulo, mensagem=mensagem,
                           link="/aluno/ao-vivo", evento="aula_ao_vivo")

class AoVivoService:
    def __init__(self, repo: Optional[AoVivoRepositoryInterface] = None,
                 youtube: Optional[YouTubeApi] = None) -> None:
        self.repo = repo or get_ao_vivo_repository()
        self.youtube = youtube or YouTubeApi(settings.YOUTUBE_CLIENT_ID, settings.YOUTUBE_CLIENT_SECRET,
                                             transport=_transporte_youtube)

    # ------------------------------------------------------------------ acesso

    def _exigir_turma(self, user: UserResponse, turma_id: Optional[str]) -> None:
        # Sem turma: slides de aula aberta, exclusivos do Admin.
        if not _eh_admin(user) and (not turma_id or not self.repo.leciona_na_turma(str(user.id), turma_id)):
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Você não leciona nesta turma.")

    def _aula_do_docente(self, user: UserResponse, aula_id: str) -> Dict[str, Any]:
        aula = self.repo.obter_aula(aula_id)
        if not aula:
            raise _nao_encontrada()
        # Aula aberta não tem professor: só o Admin gerencia.
        if not _eh_admin(user) and aula.get("professor_usuario_id") != str(user.id):
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Esta aula ao vivo é de outro professor.")
        return aula

    # ------------------------------------------------------------------ canal do YouTube

    def canal(self) -> Dict[str, Any]:
        c = self.repo.obter_canal()
        base = {"configurado": youtube_configurado(), "conectado": bool(c), "redirect_uri": redirect_uri_youtube()}
        if not c:
            return base
        return {**base, **{k: c.get(k) for k in ("canal_id", "canal_titulo", "canal_imagem", "conectado_em", "erro")}}

    def _exigir_configurado(self) -> None:
        if not youtube_configurado():
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE,
                                detail="Agendamento no YouTube indisponível: o servidor não tem as credenciais do "
                                       "Google configuradas (YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, YOUTUBE_TOKEN_KEY).")

    def url_conexao(self, user: UserResponse, volta: str) -> str:
        self._exigir_configurado()
        state = jwt.encode({
            "sub": str(user.id), "aud": OAUTH_AUDIENCIA, "volta": _validar_volta(volta),
            "n": secrets.token_urlsafe(8), "exp": _agora() + OAUTH_VALIDADE,
        }, settings.SECRET_KEY, algorithm="HS256")
        return self.youtube.url_autorizacao(state, redirect_uri_youtube())

    async def concluir_conexao(self, code: Optional[str], state: str, erro: Optional[str]) -> str:
        """Callback do Google. Devolve a URL do frontend para onde redirecionar o admin."""
        try:
            dados = jwt.decode(state, settings.SECRET_KEY, algorithms=["HS256"], audience=OAUTH_AUDIENCIA)
        except jwt.PyJWTError as exc:
            raise HTTPException(status.HTTP_400_BAD_REQUEST,
                                detail="Link de conexão inválido ou expirado. Comece de novo pelo NEXUS.") from exc
        destino = f"{dados['volta']}{ROTA_ADMIN_CANAL}?"
        if erro or not code:
            return f"{destino}youtube=erro&mensagem=" + quote("A conexão com o YouTube foi cancelada.")
        self._exigir_configurado()
        try:
            tokens = await self.youtube.trocar_codigo(code, redirect_uri_youtube())
            refresh = tokens.get("refresh_token")
            if not refresh:
                raise YouTubeErro(400, "semRefresh",
                                  "O Google não liberou acesso permanente. Remova o acesso do NEXUS em "
                                  "myaccount.google.com/permissions e conecte de novo.")
            canal = await self.youtube.meu_canal(tokens["access_token"])
        except YouTubeErro as e:
            return f"{destino}youtube=erro&mensagem=" + quote(e.mensagem)
        self.repo.salvar_canal({
            "canal_id": canal["id"], "canal_titulo": canal["titulo"], "canal_imagem": canal["imagem"],
            "refresh_token_cifrado": encrypt_secret(refresh, key=settings.YOUTUBE_TOKEN_KEY),
            "conectado_por": dados["sub"],
        })
        return f"{destino}youtube=conectado"

    async def desconectar(self) -> None:
        c = self.repo.obter_canal()
        if not c:
            return
        try:
            await self.youtube.revogar(decrypt_secret(c["refresh_token_cifrado"], key=settings.YOUTUBE_TOKEN_KEY))
        except Exception:  # noqa: BLE001 — revogar é cortesia; a credencial sai do banco de qualquer jeito
            logger.warning("Não foi possível revogar o token do YouTube", exc_info=True)
        self.repo.remover_canal()

    async def _access(self) -> str:
        self._exigir_configurado()
        c = self.repo.obter_canal()
        if not c:
            raise HTTPException(status.HTTP_409_CONFLICT,
                                detail="Nenhum canal do YouTube conectado. Peça ao administrador para conectar o "
                                       "canal da escola em Aulas ao vivo.")
        try:
            refresh = decrypt_secret(c["refresh_token_cifrado"], key=settings.YOUTUBE_TOKEN_KEY)
        except SecretCryptoError as exc:
            raise HTTPException(status.HTTP_409_CONFLICT,
                                detail="Não foi possível ler a credencial do canal do YouTube (a YOUTUBE_TOKEN_KEY "
                                       "mudou?). Reconecte o canal.") from exc
        try:
            return await self.youtube.access_token(refresh)
        except YouTubeErro as e:
            if e.token_revogado:
                self.repo.marcar_erro_canal(e.mensagem)
            raise _http(e) from e

    async def _enviar_capa(self, access: str, broadcast_id: str, capa_url: Optional[str]) -> Optional[str]:
        """Envia a capa ao YouTube. Devolve um aviso se não deu (a transmissão continua valendo)."""
        if not capa_url:
            return None
        try:
            conteudo, mime = await _ler_capa(capa_url)
            await self.youtube.enviar_capa(access, broadcast_id, conteudo, mime)
        except YouTubeErro as e:
            return e.mensagem
        except (OSError, httpx.HTTPError, HTTPException):
            logger.warning("Falha ao ler a capa %s", capa_url, exc_info=True)
            return "Não foi possível ler a imagem de capa para enviar ao YouTube. Envie a capa de novo."
        return None

    async def _criar_no_youtube(self, dados: Dict[str, Any]) -> Dict[str, Any]:
        """Cria a live no canal da escola e devolve os campos ``youtube_*`` da aula."""
        access = await self._access()
        try:
            ids = await self.youtube.criar_transmissao(access, dados)
        except YouTubeErro as e:
            raise _http(e) from e
        aviso = await self._enviar_capa(access, ids["broadcast_id"], dados.get("capa_url"))
        return {"youtube_broadcast_id": ids["broadcast_id"], "youtube_stream_id": ids["stream_id"],
                "youtube_url": url_do_video(ids["broadcast_id"]), "youtube_aviso": aviso}

    async def _desfazer_no_youtube(self, campos: Dict[str, Any]) -> None:
        try:
            await self.youtube.excluir(await self._access(), campos["youtube_broadcast_id"],
                                       campos.get("youtube_stream_id"))
        except (YouTubeErro, HTTPException):
            logger.warning("Transmissão %s ficou órfã no YouTube", campos["youtube_broadcast_id"], exc_info=True)

    # ------------------------------------------------------------------ professor

    def minhas_turmas(self, user: UserResponse, busca: Optional[str]) -> List[Dict[str, Any]]:
        dono = None if _eh_admin(user) else str(user.id)
        return self.repo.vinculos(dono, busca, _LIMITE_LISTA)

    def listar(self, user: UserResponse) -> List[Dict[str, Any]]:
        dono = None if _eh_admin(user) else str(user.id)
        return [_saida(a) for a in self.repo.listar_aulas(dono, _LIMITE_LISTA)]

    async def criar(self, user: UserResponse, dados: AulaCreate) -> Dict[str, Any]:
        dono = self._dono_aberta(user, dados) if dados.publico == "todos" else self._dono_turma(user, dados)
        agendada = _validar_agendamento(dados.agendada_para) if dados.agendada_para else None
        capa_url, capa_pathname = _validar_capa(dados.capa) if dados.capa else (None, None)
        nova = {
            **dono, "criado_por": str(user.id), "titulo": dados.titulo.strip(), "publico": dados.publico,
            "descricao": _texto(dados.descricao), "agendada_para": agendada, "visibilidade": dados.visibilidade,
            "capa_url": capa_url, "capa_pathname": capa_pathname,
        }
        # A aula só existe agendada no canal da escola: se o YouTube recusar, nada é criado.
        youtube = await self._criar_no_youtube(nova)
        try:
            aula_id = self.repo.criar_aula({**nova, **youtube})
        except Exception:
            await self._desfazer_no_youtube(youtube)
            raise
        if agendada:
            _avisar_turma({**nova, **dono}, f"Aula ao vivo agendada: {nova['titulo']}",
                          f"{agendada.astimezone(FUSO):%d/%m/%Y às %H:%M}")
        return _saida(self.repo.obter_aula(aula_id))

    def _dono_turma(self, user: UserResponse, dados: AulaCreate) -> Dict[str, Any]:
        """Aula da turma: vínculo professor + disciplina + turma (o professor só usa os dele)."""
        vinculo = self.repo.obter_vinculo(str(dados.vinculo_id))
        if not vinculo:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Turma/disciplina não encontrada ou inativa.")
        if not _eh_admin(user) and vinculo["professor_usuario_id"] != str(user.id):
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Você não leciona nesta turma/disciplina.")
        return {"vinculo_id": vinculo["vinculo_id"], "turma_id": vinculo["turma_id"],
                "disciplina_id": vinculo["disciplina_id"], "professor_id": vinculo["professor_id"]}

    def _dono_aberta(self, user: UserResponse, dados: AulaCreate) -> Dict[str, Any]:
        """Aula para todos os alunos: só o Admin cria; a disciplina é a matéria da aula."""
        if not _eh_admin(user):
            raise HTTPException(status.HTTP_403_FORBIDDEN,
                                detail="Somente o Admin pode abrir uma aula ao vivo para todos os alunos.")
        disciplina = self.repo.disciplina_ativa(str(dados.disciplina_id))
        if not disciplina:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Disciplina não encontrada ou inativa.")
        return {"vinculo_id": None, "turma_id": None, "disciplina_id": disciplina["id"], "professor_id": None}

    def detalhe(self, user: UserResponse, aula_id: str) -> Dict[str, Any]:
        return _saida(self._aula_do_docente(user, aula_id))

    async def agendar_youtube(self, user: UserResponse, aula_id: str) -> Dict[str, Any]:
        aula = self._aula_do_docente(user, aula_id)
        if aula["status"] == "encerrada":
            raise HTTPException(status.HTTP_409_CONFLICT, detail="A aula já foi encerrada.")
        if aula.get("youtube_broadcast_id"):
            raise HTTPException(status.HTTP_409_CONFLICT, detail="Esta aula já está agendada no YouTube.")
        self.repo.atualizar_aula(aula_id, await self._criar_no_youtube(aula))
        return _saida(self.repo.obter_aula(aula_id))

    async def atualizar(self, user: UserResponse, aula_id: str, dados: AulaUpdate) -> Dict[str, Any]:
        aula = self._aula_do_docente(user, aula_id)
        if aula["status"] == "encerrada":
            raise HTTPException(status.HTTP_409_CONFLICT, detail="A aula já foi encerrada.")
        broadcast_id = aula.get("youtube_broadcast_id")
        campos: Dict[str, Any] = {}
        if dados.titulo is not None:
            campos["titulo"] = dados.titulo.strip()
        if dados.descricao is not None:
            campos["descricao"] = _texto(dados.descricao)
        if dados.visibilidade is not None:
            campos["visibilidade"] = dados.visibilidade
        if dados.limpar_agendamento:
            campos["agendada_para"] = None
        elif dados.agendada_para is not None:
            campos["agendada_para"] = _validar_agendamento(dados.agendada_para)
        capa_antiga = None
        if dados.capa is not None:
            campos["capa_url"], campos["capa_pathname"] = _validar_capa(dados.capa)
            capa_antiga = aula.get("capa_url")
        elif dados.remover_capa and aula.get("capa_url"):
            campos["capa_url"] = campos["capa_pathname"] = None
            capa_antiga = aula["capa_url"]

        if broadcast_id:
            muda_youtube = any(k in campos and campos[k] != aula.get(k) for k in _CAMPOS_YOUTUBE)
            capa_nova = dados.capa is not None
            if muda_youtube or capa_nova:
                access = await self._access()
                if muda_youtube:
                    try:
                        await self.youtube.atualizar_transmissao(access, broadcast_id, {**aula, **campos})
                    except YouTubeErro as e:
                        raise _http(e) from e
                if capa_nova:
                    campos["youtube_aviso"] = await self._enviar_capa(access, broadcast_id, campos["capa_url"])
        self.repo.atualizar_aula(aula_id, campos)
        if capa_antiga and capa_antiga != campos.get("capa_url"):
            await CAPAS_UPLOAD.excluir([capa_antiga])
        return _saida(self.repo.obter_aula(aula_id))

    async def mudar_status(self, user: UserResponse, aula_id: str, acao: str) -> Dict[str, Any]:
        aula = self._aula_do_docente(user, aula_id)
        novo = _TRANSICOES[acao].get(aula["status"])
        if not novo:
            raise HTTPException(status.HTTP_409_CONFLICT,
                                detail=f"Não é possível {acao} uma aula com status '{aula['status']}'.")
        campos: Dict[str, Any] = {"status": novo}
        if novo == "ao_vivo":
            campos["iniciada_em"] = _agora()
        else:
            campos["encerrada_em"] = _agora()
        self.repo.atualizar_aula(aula_id, campos)
        if novo == "ao_vivo":
            _avisar_turma(aula, f"Aula ao vivo começando: {aula.get('titulo') or ''}".strip(), None)
        if novo == "encerrada" and aula["status"] == "ao_vivo" and aula.get("youtube_broadcast_id"):
            # O YouTube encerra sozinho quando o vídeo para (enableAutoStop); isto só adianta.
            try:
                await self.youtube.encerrar(await self._access(), aula["youtube_broadcast_id"])
            except (YouTubeErro, HTTPException):
                pass
        return _saida(self.repo.obter_aula(aula_id))

    async def excluir(self, user: UserResponse, aula_id: str) -> None:
        aula = self._aula_do_docente(user, aula_id)
        if aula["status"] == "ao_vivo":
            raise HTTPException(status.HTTP_409_CONFLICT,
                                detail="A aula está no ar. Encerre a transmissão antes de excluir.")
        # Só apaga no YouTube a transmissão que nunca foi ao ar; a gravação de uma aula encerrada fica no canal.
        if aula.get("youtube_broadcast_id") and aula["status"] == "preparando":
            try:
                await self.youtube.excluir(await self._access(), aula["youtube_broadcast_id"],
                                           aula.get("youtube_stream_id"))
            except (YouTubeErro, HTTPException):
                logger.warning("Não foi possível excluir a transmissão %s no YouTube",
                               aula["youtube_broadcast_id"], exc_info=True)
        self.repo.excluir_aula(aula_id)
        if aula.get("capa_url"):
            await CAPAS_UPLOAD.excluir([aula["capa_url"]])

    async def token_relay(self, user: UserResponse, aula_id: str) -> Dict[str, Any]:
        aula = self._aula_do_docente(user, aula_id)
        if aula["status"] == "encerrada":
            raise HTTPException(status.HTTP_409_CONFLICT, detail="A aula já foi encerrada.")
        if not settings.RELAY_SECRET:
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE,
                                detail="Transmissão indisponível: o servidor de transmissão não está configurado.")
        if not aula.get("youtube_stream_id"):
            raise HTTPException(status.HTTP_409_CONFLICT,
                                detail="Esta aula não está agendada no canal do YouTube da escola. "
                                       "Agende-a em Aulas ao vivo antes de transmitir.")
        # Servidor e chave buscados no YouTube na hora; não ficam no banco nem chegam ao navegador em claro.
        access = await self._access()
        try:
            destino = await self.youtube.chave(access, aula["youtube_stream_id"])
        except YouTubeErro as e:
            raise _http(e) from e
        agora = _agora()
        token = jwt.encode({
            "sid": aula["id"], "sub": str(user.id), "turma_id": aula["turma_id"], "aud": RELAY_AUDIENCIA,
            "iat": agora, "exp": agora + timedelta(seconds=RELAY_VALIDADE_S),
            "dst": selar_destino(destino["rtmp_url"], destino["stream_key"], settings.RELAY_SECRET),
        }, settings.RELAY_SECRET, algorithm="HS256")
        return {"token": token, "relay_url": settings.RELAY_PUBLIC_URL or None, "expira_em_s": RELAY_VALIDADE_S}

    # ------------------------------------------------------------------ slides

    def listar_slides(self, user: UserResponse, turma_id: Optional[str]) -> List[Dict[str, Any]]:
        self._exigir_turma(user, turma_id)
        return self.repo.listar_slides(turma_id, str(user.id))

    def criar_slide(self, user: UserResponse, dados: SlideCreate) -> Dict[str, Any]:
        turma_id = str(dados.turma_id) if dados.turma_id else None
        self._exigir_turma(user, turma_id)
        a = dados.arquivo
        validado = SLIDES_UPLOAD.validar_anexo(url=a.url, pathname=a.pathname, nome=a.nome, mime=a.mime,
                                               tamanho=a.tamanho)
        slide_id = self.repo.criar_slide({
            "turma_id": turma_id, "enviado_por": str(user.id), "nome": validado.nome,
            "arquivo_url": validado.url, "arquivo_pathname": validado.storage_key,
            "tamanho": validado.tamanho, "paginas": dados.paginas,
        })
        return self.repo.obter_slide(slide_id)

    async def excluir_slide(self, user: UserResponse, slide_id: str) -> None:
        slide = self.repo.obter_slide(slide_id)
        if not slide:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Slides não encontrados.")
        self._exigir_turma(user, slide["turma_id"])
        if not slide["turma_id"] and slide.get("enviado_por") != str(user.id):
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Estes slides são de outro usuário.")
        self.repo.excluir_slide(slide_id)
        await SLIDES_UPLOAD.excluir([slide["arquivo_url"]])

    # ------------------------------------------------------------------ AVA

    def incluir_ava(self, user: UserResponse, aula_id: str, dados: IncluirAvaIn) -> Dict[str, Any]:
        """Aula finalizada -> aula do AVA da mesma disciplina, com o vídeo da live (YouTube).

        A rota já exige editor do AVA (Admin ou professor EAD); o professor EAD só inclui as aulas dele.
        """
        from app.modules.ava.admin_router import get_service as ava_service
        from app.modules.ava.repository import get_ava_repository
        from app.modules.ava.schemas import AulaCreateIn, ItemIn

        aula = self._aula_do_docente(user, aula_id)
        if aula["status"] != "encerrada":
            raise HTTPException(status.HTTP_409_CONFLICT, detail="Finalize a aula ao vivo antes de incluí-la no AVA.")
        if aula.get("ava_aula_id"):
            raise HTTPException(status.HTTP_409_CONFLICT, detail="Esta aula ao vivo já foi incluída no AVA.")
        url = (dados.youtube_url or "").strip() or aula.get("youtube_url")
        if not url:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY,
                                detail="Informe o link do vídeo da aula no YouTube.")
        if resolver_embed(url)["provedor"] != "youtube":
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Use o link do vídeo no YouTube.")
        capitulo = get_ava_repository().get_capitulo(str(dados.capitulo_id))
        if not capitulo or str(capitulo.get("disciplina_id")) != aula["disciplina_id"]:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY,
                                detail="Escolha um módulo do AVA da disciplina desta aula.")

        ava = ava_service()
        titulo = dados.titulo.strip()
        nova = ava.criar_aula(AulaCreateIn(capitulo_id=str(dados.capitulo_id), titulo=titulo,
                                           descricao=f"Gravação da aula ao vivo de {aula['disciplina_nome']}.",
                                           publicado=dados.publicado))
        ava.criar_item(nova.id, ItemIn(tipo="video_embed", titulo=titulo, url=url))
        self.repo.atualizar_aula(aula_id, {"ava_aula_id": nova.id})
        return {"ava_aula_id": nova.id, "disciplina_id": aula["disciplina_id"]}

    # ------------------------------------------------------------------ quem assiste

    def aulas_no_ar(self, user: UserResponse) -> List[Dict[str, Any]]:
        """Aulas abertas no ar (qualquer usuário) + as das turmas do aluno."""
        aluno = perfil_do_usuario(user) == "aluno" or bool(getattr(user, "tambem_aluno", False))
        return [_saida(a) for a in self.repo.aulas_no_ar(str(user.id), aluno)]
    def agendadas_do_aluno(self, user: UserResponse) -> List[Dict[str, Any]]:
        desde = _agora() - _TOLERANCIA_AGENDADA
        return [_saida(a) for a in self.repo.aulas_agendadas_do_aluno(str(user.id), desde)]

    # ------------------------------------------------------------------ chat do YouTube

    def _aula_visivel(self, user: UserResponse, aula_id: str) -> Dict[str, Any]:
        """Aula que o usuário pode ver: a que ele gerencia (ou Admin) ou uma no ar para ele."""
        aula = self.repo.obter_aula(aula_id)
        if aula and (_eh_admin(user) or aula.get("professor_usuario_id") == str(user.id)
                     or any(a["id"] == str(aula_id) for a in self.aulas_no_ar(user))):
            return aula
        raise _nao_encontrada()

    async def _sincronizar_chat(self, aula: Dict[str, Any]) -> Optional[str]:
        """Traz do YouTube as mensagens novas. Devolve um aviso se não deu; nunca levanta."""
        estado = self.repo.reservar_sync_chat(aula["id"], _CHAT_INTERVALO_S)
        if estado is None:  # outra requisição já consultou o Google nesta janela
            return None
        try:
            access = await self._access()
            chat_id = estado["chat_id"] or await self.youtube.chat_id(access, aula["youtube_broadcast_id"])
            if not chat_id:
                return "O YouTube ainda não abriu o chat desta transmissão."
            lido = await self.youtube.ler_chat(access, chat_id, estado["token"])
        except YouTubeErro as e:
            return e.mensagem
        except HTTPException as e:
            return str(e.detail)
        self.repo.gravar_chat_youtube(aula["id"], lido["items"])
        self.repo.salvar_estado_chat(aula["id"], chat_id, lido["next_token"] or estado["token"])
        return None

    async def chat_youtube(self, user: UserResponse, aula_id: str, depois: int) -> Dict[str, Any]:
        aula = self._aula_visivel(user, aula_id)
        aviso = None
        if aula["status"] == "ao_vivo" and aula.get("youtube_broadcast_id"):
            aviso = await self._sincronizar_chat(aula)
        itens = self.repo.listar_chat_youtube(aula["id"], depois, _CHAT_PAGINA)
        return {"items": itens, "ultimo": itens[-1]["ordem"] if itens else max(depois, 0), "aviso": aviso}

    async def enviar_chat_youtube(self, user: UserResponse, aula_id: str, texto: str) -> None:
        aula = self._aula_do_docente(user, aula_id)
        if aula["status"] != "ao_vivo" or not aula.get("youtube_broadcast_id"):
            raise HTTPException(status.HTTP_409_CONFLICT, detail="A aula não está no ar no YouTube.")
        limpo = _texto(texto)
        if not limpo:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Escreva a mensagem.")
        # Sai como o canal da escola: o prefixo diz quem falou.
        prefixo = f"[{(user.nome or '').strip() or 'Professor'}] "
        mensagem = (prefixo + limpo)[:_CHAT_TEXTO_MAX]
        access = await self._access()
        try:
            chat_id = await self.youtube.chat_id(access, aula["youtube_broadcast_id"])
            if not chat_id:
                raise HTTPException(status.HTTP_409_CONFLICT, detail="O YouTube ainda não abriu o chat desta transmissão.")
            await self.youtube.enviar_chat(access, chat_id, mensagem)
        except YouTubeErro as e:
            raise _http(e) from e
