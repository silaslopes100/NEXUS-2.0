"""Conteúdo da página inicial pública (landing page), editado pelo Admin.

Fica em `configuracoes` (chave `landing.conteudo`, com auditoria). O que o Admin não preencheu
vem dos textos padrão abaixo, que são os da antiga vitrine de matrícula EAD.
"""
from __future__ import annotations

import logging
from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, File, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, ValidationError

from app.core.blob_upload import MB, EscopoUpload
from app.modules.admin.dependencies import get_admin_service, require_admin_user
from app.modules.admin.service import AdminService
from app.modules.auth.dependencies import get_client_ip
from app.modules.auth.schemas import UserResponse
from app.modules.comunicacao.schemas import ArquivoIn, UploadIn, UploadOut

logger = logging.getLogger(__name__)

CHAVE_LANDING = "landing.conteudo"

# Imagem de fundo do topo: fica no armazenamento público (a página é aberta sem login).
LANDING_UPLOAD = EscopoUpload(
    prefixo="landing",
    categorias={"imagem": (5 * MB, {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"})},
    rota_local="/admin/landing/imagens/local",
    rotulo="página inicial",
    nome_item="Imagem",
)

Icone = Literal["usuarios", "calendario", "pagamento", "trofeu", "livro", "online", "certificado", "estrela"]


class Destaque(BaseModel):
    selo: str = Field("Inscrições abertas", max_length=60)
    titulo: str = Field("Estude de onde estiver,", max_length=120)
    titulo_destaque: str = Field("no seu ritmo.", max_length=80)
    # {preco} vira o menor preço por disciplina das turmas abertas.
    subtitulo: str = Field("Matrícula gratuita. Você só paga cada disciplina quando ela for liberada: "
                        "a partir de {preco}, com o livro físico opcional.", max_length=400)
    botao: str = Field("Ver turmas abertas", max_length=40)
    imagem: Optional[ArquivoIn] = None


class Passo(BaseModel):
    icone: Icone = "estrela"
    titulo: str = Field(max_length=60)
    texto: str = Field(max_length=200)


class SecaoTurmas(BaseModel):
    mostrar: bool = True
    titulo: str = Field("Turmas EAD abertas", max_length=80)
    subtitulo: str = Field("Escolha a turma e garanta sua vaga.", max_length=200)


class SecaoNovidades(BaseModel):
    """Posts do feed que o Admin marcou para a página inicial."""
    mostrar: bool = True
    titulo: str = Field("Novidades", max_length=80)
    subtitulo: str = Field("", max_length=200)


class SecaoSobre(BaseModel):
    mostrar: bool = False
    titulo: str = Field("Sobre nós", max_length=80)
    texto: str = Field("", max_length=3000)


class Contato(BaseModel):
    email: str = Field("", max_length=120)
    telefone: str = Field("", max_length=40)
    whatsapp: str = Field("", max_length=40)
    endereco: str = Field("", max_length=200)


class LandingConteudo(BaseModel):
    destaque: Destaque = Field(default_factory=Destaque)
    mostrar_passos: bool = True
    passos: List[Passo] = Field(max_length=8, default_factory=lambda: [
        Passo(icone="usuarios", titulo="Escolha sua turma", texto="Inscrição gratuita: crie seu acesso em menos de 2 minutos."),
        Passo(icone="calendario", titulo="Siga o calendário", texto="As disciplinas são liberadas em sequência, no ritmo da turma."),
        Passo(icone="pagamento", titulo="Pague por disciplina", texto="Pix ou boleto, só quando a disciplina abrir. Sem mensalidade."),
        Passo(icone="trofeu", titulo="Estude e conquiste", texto="Videoaulas, materiais, avaliações online, XP e ranking."),
    ])
    turmas: SecaoTurmas = Field(default_factory=SecaoTurmas)
    novidades: SecaoNovidades = Field(default_factory=SecaoNovidades)
    sobre: SecaoSobre = Field(default_factory=SecaoSobre)
    contato: Contato = Field(default_factory=Contato)


def conteudo_atual(service: AdminService) -> LandingConteudo:
    valor = (service.repo.get_configuracao(CHAVE_LANDING) or {}).get("valor") or {}
    try:
        return LandingConteudo.model_validate(valor)
    except ValidationError:
        logger.warning("Conteúdo da landing inválido no banco; usando o padrão.")
        return LandingConteudo()


router = APIRouter(tags=["Página inicial"])


@router.get("/landing", response_model=LandingConteudo, summary="Conteúdo público da página inicial")
async def obter(service: AdminService = Depends(get_admin_service)) -> LandingConteudo:
    return conteudo_atual(service)


@router.put("/admin/landing", response_model=LandingConteudo, summary="Salva o conteúdo da página inicial")
async def salvar(
    dados: LandingConteudo,
    request: Request,
    admin: UserResponse = Depends(require_admin_user),
    service: AdminService = Depends(get_admin_service),
) -> LandingConteudo:
    anterior = conteudo_atual(service).destaque.imagem
    nova = dados.destaque.imagem
    if nova and (not anterior or nova.url != anterior.url):
        # Só aceita arquivo enviado por /admin/landing/imagens/upload (nada de URL de fora no CSS da página).
        v = LANDING_UPLOAD.validar_anexo(url=nova.url, pathname=nova.pathname, nome=nova.nome, mime=nova.mime,
                                         tamanho=nova.tamanho)
        dados.destaque.imagem = nova.model_copy(update={"url": v.url, "pathname": v.storage_key, "nome": v.nome})
    service.set_configuracao(chave=CHAVE_LANDING, valor=dados.model_dump(), actor_user_id=admin.id,
                             client_ip=get_client_ip(request))
    if anterior and (not dados.destaque.imagem or dados.destaque.imagem.url != anterior.url):
        await LANDING_UPLOAD.excluir([anterior.url])
    return dados


@router.post("/admin/landing/imagens/upload", response_model=UploadOut, dependencies=[Depends(require_admin_user)])
async def preparar_upload_imagem(payload: UploadIn):
    """Imagem de fundo do topo (JPEG, PNG ou WebP até 5 MB): devolve o token para envio direto."""
    return LANDING_UPLOAD.emitir_upload(payload.nome, payload.mime, payload.tamanho)


@router.post("/admin/landing/imagens/local", dependencies=[Depends(require_admin_user)])
async def upload_imagem_local(pathname: str, arquivo: UploadFile = File(...)):
    """Somente desenvolvimento (sem CHAT_BLOB_READ_WRITE_TOKEN)."""
    return await LANDING_UPLOAD.salvar_local(pathname, arquivo)


@router.get("/admin/landing/imagens/local/{arquivo}")
async def ler_imagem_local(arquivo: str):
    """Somente desenvolvimento: serve a imagem salva em disco (pública, como a página)."""
    return FileResponse(LANDING_UPLOAD.caminho_local(arquivo), headers={"Cache-Control": "public, max-age=3600"})
