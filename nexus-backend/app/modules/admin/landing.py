"""Conteúdo da página inicial pública (landing page), editado pelo Admin.

Fica em `configuracoes` (chave `landing.conteudo`, com auditoria). O que o Admin não preencheu
vem dos textos padrão abaixo, que são os da antiga vitrine de matrícula EAD.
"""
from __future__ import annotations

import logging
from typing import Iterable, List, Literal, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, ValidationError, model_validator

from app.core.blob_upload import MB, EscopoUpload
from app.core.marca import marca
from app.modules.admin.dependencies import get_admin_service, require_admin_user
from app.modules.admin.service import AdminService
from app.modules.auth.dependencies import get_client_ip
from app.modules.auth.schemas import UserResponse
from app.modules.comunicacao.link_preview import detectar_embed, normalizar_url
from app.modules.comunicacao.schemas import ArquivoIn, UploadIn, UploadOut

logger = logging.getLogger(__name__)

CHAVE_LANDING = "landing.conteudo"
# Perfil da instalação original: vale até o Admin salvar o campo (mesmo vazio). Outras instituições começam sem.
INSTAGRAM_PADRAO = {"ETADEMP": "@etadempead"}

# Imagem de fundo do topo: fica no armazenamento público (a página é aberta sem login).
LANDING_UPLOAD = EscopoUpload(
    prefixo="landing",
    categorias={"imagem": (5 * MB, {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"})},
    rota_local="/admin/landing/imagens/local",
    rotulo="página inicial",
    nome_item="Imagem",
)

# Foto ou vídeo dos destaques (mesmo limite de vídeo do feed).
DESTAQUES_UPLOAD = EscopoUpload(
    prefixo="landing_destaques",
    categorias={
        "imagem": (5 * MB, {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}),
        "video": (100 * MB, {"video/mp4": "mp4", "video/webm": "webm"}),
    },
    rota_local="/admin/landing/destaques/local",
    rotulo="destaque da página inicial",
    nome_item="Foto ou vídeo",
)

MAX_IMAGENS = 10
MAX_DESTAQUES = 10

Icone = Literal["usuarios", "calendario", "pagamento", "trofeu", "livro", "online", "certificado", "estrela"]


class Destaque(BaseModel):
    selo: str = Field("Inscrições abertas", max_length=60)
    titulo: str = Field("Estude de onde estiver,", max_length=120)
    titulo_destaque: str = Field("no seu ritmo.", max_length=80)
    # {preco} vira o menor preço por disciplina das turmas abertas.
    subtitulo: str = Field("Matrícula gratuita. Você só paga cada disciplina quando ela for liberada: "
                        "a partir de {preco}, com o livro físico opcional.", max_length=400)
    botao: str = Field("Ver turmas abertas", max_length=40)
    mostrar_entrar: bool = True  # botão "Acessar minha conta"
    # Fotos de fundo do topo, em carrossel na ordem da lista.
    imagens: List[ArquivoIn] = Field(default_factory=list, max_length=MAX_IMAGENS)

    @model_validator(mode="before")
    @classmethod
    def _imagem_unica_antiga(cls, dados):
        """Conteúdo salvo antes do carrossel tinha uma única `imagem`."""
        if isinstance(dados, dict) and "imagens" not in dados and dados.get("imagem"):
            dados = {**dados, "imagens": [dados["imagem"]]}
        return dados


class Passo(BaseModel):
    icone: Icone = "estrela"
    titulo: str = Field(max_length=60)
    texto: str = Field(max_length=200)


class SecaoTurmas(BaseModel):
    mostrar: bool = True
    titulo: str = Field("Turmas EAD abertas", max_length=80)
    subtitulo: str = Field("Escolha a turma e garanta sua vaga.", max_length=200)


class ItemDestaque(BaseModel):
    """Cartão do carrossel: textos e uma mídia (arquivo enviado ou link do YouTube/Vimeo)."""
    titulo: str = Field("", max_length=120)
    citacao: str = Field("", max_length=600)
    nome: str = Field("", max_length=80)
    cargo: str = Field("", max_length=120)
    arquivo: Optional[ArquivoIn] = None
    link: str = Field("", max_length=500)
    # Calculados a partir do link ao salvar.
    embed_tipo: Optional[Literal["youtube", "vimeo"]] = None
    embed_id: Optional[str] = None


class SecaoDestaques(BaseModel):
    mostrar: bool = False
    titulo: str = Field("", max_length=80)
    itens: List[ItemDestaque] = Field(default_factory=list, max_length=MAX_DESTAQUES)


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
    instagram: str = Field("", max_length=120)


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
    destaques: SecaoDestaques = Field(default_factory=SecaoDestaques)
    novidades: SecaoNovidades = Field(default_factory=SecaoNovidades)
    sobre: SecaoSobre = Field(default_factory=SecaoSobre)
    contato: Contato = Field(default_factory=Contato)


def conteudo_atual(service: AdminService) -> LandingConteudo:
    valor = (service.repo.get_configuracao(CHAVE_LANDING) or {}).get("valor") or {}
    try:
        conteudo = LandingConteudo.model_validate(valor)
    except ValidationError:
        logger.warning("Conteúdo da landing inválido no banco; usando o padrão.")
        conteudo = LandingConteudo()
    if "instagram" not in conteudo.contato.model_fields_set:
        conteudo.contato.instagram = INSTAGRAM_PADRAO.get(marca().instituicao, "")
    return conteudo


def _arquivos_destaques(conteudo: LandingConteudo) -> List[ArquivoIn]:
    return [i.arquivo for i in conteudo.destaques.itens if i.arquivo]


def _validar_arquivo(escopo: EscopoUpload, arquivo: ArquivoIn, anteriores: Iterable[str]) -> ArquivoIn:
    """Só aceita o que já estava salvo ou foi enviado pela rota do escopo (nada de URL de fora na página)."""
    if arquivo.url in anteriores:
        return arquivo
    v = escopo.validar_anexo(url=arquivo.url, pathname=arquivo.pathname, nome=arquivo.nome, mime=arquivo.mime,
                             tamanho=arquivo.tamanho)
    return arquivo.model_copy(update={"url": v.url, "pathname": v.storage_key, "nome": v.nome})


def _validar_destaque(item: ItemDestaque, anteriores: Iterable[str]) -> ItemDestaque:
    if item.arquivo:
        return item.model_copy(update={"arquivo": _validar_arquivo(DESTAQUES_UPLOAD, item.arquivo, anteriores),
                                       "link": "", "embed_tipo": None, "embed_id": None})
    if not item.link.strip():
        return item.model_copy(update={"link": "", "embed_tipo": None, "embed_id": None})
    link = normalizar_url(item.link)
    embed = detectar_embed(link)
    if not embed:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY,
                            detail="Link de vídeo inválido nos destaques: use um endereço do YouTube ou do Vimeo.")
    return item.model_copy(update={"link": link, **embed})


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
    atual = conteudo_atual(service)
    fotos_antes = {i.url for i in atual.destaque.imagens}
    midias_antes = {a.url for a in _arquivos_destaques(atual)}
    dados.destaque.imagens = [_validar_arquivo(LANDING_UPLOAD, i, fotos_antes) for i in dados.destaque.imagens]
    dados.destaques.itens = [_validar_destaque(i, midias_antes) for i in dados.destaques.itens]
    service.set_configuracao(chave=CHAVE_LANDING, valor=dados.model_dump(), actor_user_id=admin.id,
                             client_ip=get_client_ip(request))
    await LANDING_UPLOAD.excluir(sorted(fotos_antes - {i.url for i in dados.destaque.imagens}))
    await DESTAQUES_UPLOAD.excluir(sorted(midias_antes - {a.url for a in _arquivos_destaques(dados)}))
    return dados


@router.post("/admin/landing/imagens/upload", response_model=UploadOut, dependencies=[Depends(require_admin_user)])
async def preparar_upload_imagem(payload: UploadIn):
    """Foto do carrossel do topo (JPEG, PNG ou WebP até 5 MB): devolve o token para envio direto."""
    return LANDING_UPLOAD.emitir_upload(payload.nome, payload.mime, payload.tamanho)


@router.post("/admin/landing/imagens/local", dependencies=[Depends(require_admin_user)])
async def upload_imagem_local(pathname: str, arquivo: UploadFile = File(...)):
    """Somente desenvolvimento (sem CHAT_BLOB_READ_WRITE_TOKEN)."""
    return await LANDING_UPLOAD.salvar_local(pathname, arquivo)


@router.get("/admin/landing/imagens/local/{arquivo}")
async def ler_imagem_local(arquivo: str):
    """Somente desenvolvimento: serve a imagem salva em disco (pública, como a página)."""
    return FileResponse(LANDING_UPLOAD.caminho_local(arquivo), headers={"Cache-Control": "public, max-age=3600"})


@router.post("/admin/landing/destaques/upload", response_model=UploadOut, dependencies=[Depends(require_admin_user)])
async def preparar_upload_destaque(payload: UploadIn):
    """Foto (até 5 MB) ou vídeo MP4/WebM (até 100 MB) de um destaque: devolve o token para envio direto."""
    return DESTAQUES_UPLOAD.emitir_upload(payload.nome, payload.mime, payload.tamanho)


@router.post("/admin/landing/destaques/local", dependencies=[Depends(require_admin_user)])
async def upload_destaque_local(pathname: str, arquivo: UploadFile = File(...)):
    """Somente desenvolvimento (sem CHAT_BLOB_READ_WRITE_TOKEN)."""
    return await DESTAQUES_UPLOAD.salvar_local(pathname, arquivo)


@router.get("/admin/landing/destaques/local/{arquivo}")
async def ler_destaque_local(arquivo: str):
    """Somente desenvolvimento: serve a mídia salva em disco (pública, como a página)."""
    return FileResponse(DESTAQUES_UPLOAD.caminho_local(arquivo), headers={"Cache-Control": "public, max-age=3600"})
