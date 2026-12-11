"""Validação de documentos: CPF/CNPJ brasileiros e o documento internacional (alternativa ao CPF)."""
from __future__ import annotations

import re
from typing import Any, Dict, Literal, Optional

from pydantic import BaseModel, Field, field_validator

TIPOS_DOC_INTERNACIONAL = {
    "passaporte": "Passaporte",
    "rne_crnm": "RNE/CRNM",
    "id_estrangeiro": "Documento de identidade estrangeiro",
    "outro": "Documento",
}
TipoDocInternacional = Literal["passaporte", "rne_crnm", "id_estrangeiro", "outro"]


def normalizar_documento(valor: Optional[str]) -> str:
    """Remove máscara: mantém só dígitos."""
    return re.sub(r"\D", "", valor or "")


def _cpf_valido(d: str) -> bool:
    if len(d) != 11 or d == d[0] * 11:
        return False
    for tamanho in (9, 10):
        soma = sum(int(d[i]) * (tamanho + 1 - i) for i in range(tamanho))
        digito = (soma * 10) % 11 % 10
        if digito != int(d[tamanho]):
            return False
    return True


def _cnpj_valido(d: str) -> bool:
    if len(d) != 14 or d == d[0] * 14:
        return False
    pesos_1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    pesos_2 = [6] + pesos_1
    for pesos, pos in ((pesos_1, 12), (pesos_2, 13)):
        soma = sum(int(d[i]) * pesos[i] for i in range(len(pesos)))
        resto = soma % 11
        digito = 0 if resto < 2 else 11 - resto
        if digito != int(d[pos]):
            return False
    return True


def documento_valido(valor: Optional[str]) -> bool:
    """True para CPF (11 dígitos) ou CNPJ (14 dígitos) com dígitos verificadores corretos."""
    d = normalizar_documento(valor)
    return _cpf_valido(d) if len(d) == 11 else _cnpj_valido(d) if len(d) == 14 else False


def limpar_telefone(valor: Optional[str]) -> str:
    """Só dígitos, mantendo o "+" inicial do formato internacional (E.164)."""
    digitos = normalizar_documento(valor)
    return f"+{digitos}" if digitos and (valor or "").strip().startswith("+") else digitos


def normalizar_telefone(valor: Optional[str]) -> Optional[str]:
    """Brasil: DDD + número (10/11 dígitos). Exterior: E.164 (+ e 8–15 dígitos). ValueError se inválido."""
    limpo = limpar_telefone(valor)
    if not limpo:
        return None
    total = len(limpo.lstrip("+"))
    if (limpo.startswith("+") and 8 <= total <= 15) or (not limpo.startswith("+") and total in (10, 11)):
        return limpo
    raise ValueError("Telefone inválido: informe DDD + número ou o código do país (+)")


def normalizar_cpf(cpf: Optional[str]) -> str:
    return normalizar_documento(cpf)


def cpf_valido(cpf: Optional[str]) -> bool:
    return _cpf_valido(normalizar_documento(cpf))


class DocumentoInternacional(BaseModel):
    """Campos do documento internacional, reaproveitados pelos schemas de cadastro."""

    doc_internacional_tipo: Optional[TipoDocInternacional] = None
    doc_internacional_numero: Optional[str] = Field(default=None, max_length=40)
    doc_internacional_pais: Optional[str] = None

    @field_validator("doc_internacional_numero", "doc_internacional_pais", mode="before")
    @classmethod
    def _limpar(cls, v: Any) -> Any:
        if isinstance(v, str):
            v = v.strip().upper()
            return v or None
        return v

    @field_validator("doc_internacional_pais")
    @classmethod
    def _pais(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and not re.fullmatch(r"[A-Z]{2}", v):
            raise ValueError("País emissor inválido")
        return v

    def campos_doc(self) -> Dict[str, Optional[str]]:
        return {
            "doc_internacional_tipo": self.doc_internacional_tipo,
            "doc_internacional_numero": self.doc_internacional_numero,
            "doc_internacional_pais": self.doc_internacional_pais,
        }


def validar_identificacao(
    cpf: Optional[str],
    doc_tipo: Optional[str],
    doc_numero: Optional[str],
    doc_pais: Optional[str],
    obrigatorio: bool = True,
) -> Optional[str]:
    """CPF válido ou documento internacional completo. Devolve o CPF só com dígitos (ou None).

    Levanta ValueError com a mensagem para o usuário.
    """
    cpf_digitos = normalizar_documento(cpf) or None
    doc = (doc_tipo, doc_numero, doc_pais)
    if any(doc) and not all(doc):
        raise ValueError("Documento internacional: informe tipo, número e país emissor")
    if cpf_digitos and not _cpf_valido(cpf_digitos):
        raise ValueError("CPF inválido")
    if obrigatorio and not cpf_digitos and not any(doc):
        raise ValueError("Informe o CPF ou um documento internacional")
    return cpf_digitos


def documento_exibicao(row: Dict[str, Any], prefixo_cpf: str = "CPF ") -> str:
    """Texto do documento para PDFs e listas: CPF formatado ou o documento internacional."""
    cpf = normalizar_documento(row.get("cpf"))
    if len(cpf) == 11:
        return f"{prefixo_cpf}{cpf[:3]}.{cpf[3:6]}.{cpf[6:9]}-{cpf[9:]}"
    if row.get("doc_internacional_numero"):
        rotulo = TIPOS_DOC_INTERNACIONAL.get(row.get("doc_internacional_tipo") or "", "Documento")
        return f"{rotulo} {row['doc_internacional_numero']} ({row.get('doc_internacional_pais') or '-'})"
    return f"{prefixo_cpf}{row.get('cpf')}" if row.get("cpf") else ""
