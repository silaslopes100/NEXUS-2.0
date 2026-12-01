"""Configuração white-label de uma instalação (marca, tema, logos, edição, módulos e perfis).

Os valores padrão reproduzem a instalação original (NEXUS 2.0 / ETADEMP, edição completa,
tudo ligado): uma instalação sem config gravada se comporta exatamente como antes.
"""
from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.modulos import EDICOES, SelecaoInvalida, selecao_padrao, validar_selecao

_HEX = r"^#[0-9A-Fa-f]{6}$"
# Nome de asset gravado pela própria instalação: <tipo>-<hash>.png (ou .ico para o favicon)
NOME_ASSET = r"^[a-z0-9-]{1,40}-[a-f0-9]{16}\.(?:png|ico)$"

_MODULOS_PADRAO, _PERFIS_PADRAO = selecao_padrao("completo")


class Marca(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nome: str = Field("NEXUS 2.0", min_length=1, max_length=60)
    nome_curto: str = Field("NEXUS", min_length=1, max_length=20)
    subtitulo: str = Field("Plataforma Educacional Integrada", max_length=120)
    # Instituição mantenedora (aparece em PDFs, certificados e na vitrine).
    instituicao: str = Field("ETADEMP", max_length=120)
    # Prefixo dos números de matrícula e de licença gerados (ex.: NX-2026-0000001).
    prefixo_codigos: str = Field("NX", pattern=r"^[A-Z]{2,4}$")

    @field_validator("nome", "nome_curto", "subtitulo", "instituicao")
    @classmethod
    def _limpar(cls, v: str) -> str:
        return " ".join(v.split())


class Tema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Cor principal (botões, links, destaques azuis) e cor de destaque (amarelo da marca).
    cor_primaria: str = Field("#2563EB", pattern=_HEX)
    cor_destaque: str = Field("#FFB800", pattern=_HEX)
    padrao: Literal["escuro", "claro"] = "escuro"
    permitir_alternar: bool = True

    @field_validator("cor_primaria", "cor_destaque")
    @classmethod
    def _maiusculas(cls, v: str) -> str:
        return v.upper()


class Logos(BaseModel):
    """Arquivos enviados pelo Console (nomes dos assets). Ausente = arte padrão embutida."""

    model_config = ConfigDict(extra="forbid")

    logo: Optional[str] = Field(None, pattern=NOME_ASSET)
    logo_negativo: Optional[str] = Field(None, pattern=NOME_ASSET)
    # Ícones gerados a partir do ícone quadrado: tamanho -> nome do asset.
    icones: Dict[str, str] = Field(default_factory=dict)

    @field_validator("icones")
    @classmethod
    def _icones(cls, v: Dict[str, str]) -> Dict[str, str]:
        import re

        for chave, nome in v.items():
            if not re.fullmatch(r"[a-z0-9-]{1,20}", chave) or not re.fullmatch(NOME_ASSET, nome):
                raise ValueError("Ícone inválido")
        return v


class InstalacaoConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    versao: int = Field(0, ge=0)
    edicao: Literal["completo", "ead"] = "completo"
    marca: Marca = Field(default_factory=Marca)
    tema: Tema = Field(default_factory=Tema)
    logos: Logos = Field(default_factory=Logos)
    modulos_ativos: List[str] = Field(default_factory=lambda: list(_MODULOS_PADRAO))
    perfis_ativos: List[str] = Field(default_factory=lambda: list(_PERFIS_PADRAO))

    @model_validator(mode="after")
    def _selecao(self) -> "InstalacaoConfig":
        try:
            modulos, perfis = validar_selecao(self.edicao, self.modulos_ativos, self.perfis_ativos)
        except SelecaoInvalida as exc:
            raise ValueError(str(exc)) from exc
        self.modulos_ativos, self.perfis_ativos = modulos, perfis
        return self

    def modulo_ativo(self, chave: str) -> bool:
        return chave in self.modulos_ativos

    def perfil_ativo(self, perfil_canonico: str) -> bool:
        from app.core.modulos import perfil_opcional

        return not perfil_opcional(perfil_canonico) or perfil_canonico in self.perfis_ativos


class ConfigPublica(BaseModel):
    """O que qualquer visitante (inclusive a tela de login) recebe."""

    versao: int
    edicao: str
    edicao_nome: str
    marca: Marca
    tema: Tema
    logos: Dict[str, Optional[str]]
    icones: Dict[str, str]
    modulos_ativos: List[str]
    perfis_ativos: List[str]
    # Situação da licença de uso (None quando a instalação não exige licença).
    licenca: Optional[Dict[str, Any]] = None


class LicencaEnvio(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=20, max_length=4000)


def config_publica(cfg: InstalacaoConfig) -> ConfigPublica:
    def url(nome: Optional[str]) -> Optional[str]:
        return f"/instalacao/assets/{nome}" if nome else None

    return ConfigPublica(
        versao=cfg.versao,
        edicao=cfg.edicao,
        edicao_nome=EDICOES[cfg.edicao].nome,
        marca=cfg.marca,
        tema=cfg.tema,
        logos={"logo": url(cfg.logos.logo), "logo_negativo": url(cfg.logos.logo_negativo)},
        icones={k: url(v) or "" for k, v in cfg.logos.icones.items()},
        modulos_ativos=cfg.modulos_ativos,
        perfis_ativos=cfg.perfis_ativos,
    )


TipoAsset = Literal["logo", "logo_negativo", "icone"]
