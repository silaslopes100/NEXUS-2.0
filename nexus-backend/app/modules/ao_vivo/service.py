"""Regras do módulo `ao_vivo`: sessões de aula ao vivo, token do relay e slides do professor."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import jwt
from fastapi import HTTPException, status

from app.core.blob_upload import MB, EscopoUpload
from app.core.config import settings
from app.modules.ao_vivo.repository import AoVivoRepositoryInterface, get_ao_vivo_repository
from app.modules.ao_vivo.schemas import AulaCreate, AulaUpdate, SlideCreate
from app.modules.auth.roles import perfil_do_usuario
from app.modules.auth.schemas import UserResponse
from app.modules.ava.embed import resolver_embed

RELAY_AUDIENCIA = "nexus-relay"
RELAY_VALIDADE_S = 120
_LIMITE_LISTA = 100

SLIDES_UPLOAD = EscopoUpload(
    prefixo="ao_vivo",
    categorias={"documento": (50 * MB, {"application/pdf": "pdf"})},
    rota_local="/ao-vivo/slides/local",
    rotulo="estúdio ao vivo",
    nome_item="Arquivo de slides",
)

# status atual -> ação -> novo status
_TRANSICOES = {
    "iniciar": {"preparando": "ao_vivo"},
    "encerrar": {"preparando": "encerrada", "ao_vivo": "encerrada"},
}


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


class AoVivoService:
    def __init__(self, repo: Optional[AoVivoRepositoryInterface] = None) -> None:
        self.repo = repo or get_ao_vivo_repository()

    # ------------------------------------------------------------------ acesso

    def _exigir_turma(self, user: UserResponse, turma_id: str) -> None:
        if not _eh_admin(user) and not self.repo.leciona_na_turma(str(user.id), turma_id):
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Você não leciona nesta turma.")

    def _aula_do_docente(self, user: UserResponse, aula_id: str) -> Dict[str, Any]:
        aula = self.repo.obter_aula(aula_id)
        if not aula:
            raise _nao_encontrada()
        if not _eh_admin(user) and aula["professor_usuario_id"] != str(user.id):
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Esta aula ao vivo é de outro professor.")
        return aula

    # ------------------------------------------------------------------ professor

    def minhas_turmas(self, user: UserResponse, busca: Optional[str]) -> List[Dict[str, Any]]:
        dono = None if _eh_admin(user) else str(user.id)
        return self.repo.vinculos(dono, busca, _LIMITE_LISTA)

    def listar(self, user: UserResponse) -> List[Dict[str, Any]]:
        dono = None if _eh_admin(user) else str(user.id)
        return [_saida(a) for a in self.repo.listar_aulas(dono, _LIMITE_LISTA)]

    def criar(self, user: UserResponse, dados: AulaCreate) -> Dict[str, Any]:
        vinculo = self.repo.obter_vinculo(str(dados.vinculo_id))
        if not vinculo:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Turma/disciplina não encontrada ou inativa.")
        if not _eh_admin(user) and vinculo["professor_usuario_id"] != str(user.id):
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Você não leciona nesta turma/disciplina.")
        aula_id = self.repo.criar_aula({
            "vinculo_id": vinculo["vinculo_id"], "turma_id": vinculo["turma_id"],
            "disciplina_id": vinculo["disciplina_id"], "professor_id": vinculo["professor_id"],
            "criado_por": str(user.id), "titulo": dados.titulo.strip(),
        })
        return _saida(self.repo.obter_aula(aula_id))

    def detalhe(self, user: UserResponse, aula_id: str) -> Dict[str, Any]:
        return _saida(self._aula_do_docente(user, aula_id))

    def atualizar(self, user: UserResponse, aula_id: str, dados: AulaUpdate) -> Dict[str, Any]:
        aula = self._aula_do_docente(user, aula_id)
        if aula["status"] == "encerrada":
            raise HTTPException(status.HTTP_409_CONFLICT, detail="A aula já foi encerrada.")
        campos: Dict[str, Any] = {}
        if dados.titulo is not None:
            campos["titulo"] = dados.titulo.strip()
        if dados.youtube_url is not None:
            url = dados.youtube_url.strip()
            if url:
                embed = resolver_embed(url)
                if embed["provedor"] != "youtube":
                    raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY,
                                        detail="Cole o link da live no YouTube (youtube.com/live/... ou youtu.be/...).")
                url = embed["url"]
            campos["youtube_url"] = url or None
        self.repo.atualizar_aula(aula_id, campos)
        return _saida(self.repo.obter_aula(aula_id))

    def mudar_status(self, user: UserResponse, aula_id: str, acao: str) -> Dict[str, Any]:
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
        return _saida(self.repo.obter_aula(aula_id))

    def excluir(self, user: UserResponse, aula_id: str) -> None:
        aula = self._aula_do_docente(user, aula_id)
        if aula["status"] == "ao_vivo":
            raise HTTPException(status.HTTP_409_CONFLICT,
                                detail="A aula está no ar. Encerre a transmissão antes de excluir.")
        self.repo.excluir_aula(aula_id)

    def token_relay(self, user: UserResponse, aula_id: str) -> Dict[str, Any]:
        aula = self._aula_do_docente(user, aula_id)
        if aula["status"] == "encerrada":
            raise HTTPException(status.HTTP_409_CONFLICT, detail="A aula já foi encerrada.")
        if not settings.RELAY_SECRET:
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE,
                                detail="Transmissão indisponível: o servidor de transmissão não está configurado.")
        agora = _agora()
        token = jwt.encode({
            "sid": aula["id"], "sub": str(user.id), "turma_id": aula["turma_id"], "aud": RELAY_AUDIENCIA,
            "iat": agora, "exp": agora + timedelta(seconds=RELAY_VALIDADE_S),
        }, settings.RELAY_SECRET, algorithm="HS256")
        return {"token": token, "relay_url": settings.RELAY_PUBLIC_URL or None, "expira_em_s": RELAY_VALIDADE_S}

    # ------------------------------------------------------------------ slides

    def listar_slides(self, user: UserResponse, turma_id: str) -> List[Dict[str, Any]]:
        self._exigir_turma(user, turma_id)
        return self.repo.listar_slides(turma_id)

    def criar_slide(self, user: UserResponse, dados: SlideCreate) -> Dict[str, Any]:
        turma_id = str(dados.turma_id)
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
        self.repo.excluir_slide(slide_id)
        await SLIDES_UPLOAD.excluir([slide["arquivo_url"]])

    # ------------------------------------------------------------------ aluno

    def aulas_do_aluno(self, user: UserResponse) -> List[Dict[str, Any]]:
        return [_saida(a) for a in self.repo.aulas_no_ar_do_aluno(str(user.id))]
