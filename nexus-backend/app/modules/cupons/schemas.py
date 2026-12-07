from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator


class CupomIn(BaseModel):
    codigo: str = Field(min_length=3, max_length=40, pattern=r"^[A-Za-z0-9_-]+$")
    tipo: Literal["percentual", "valor"]
    valor: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    valido_de: Optional[date] = None
    valido_ate: Optional[date] = None
    limite_usos: Optional[int] = Field(default=None, ge=1)
    uma_vez_por_aluno: bool = False
    ativo: bool = True

    @field_validator("codigo", mode="before")
    @classmethod
    def _maiusculo(cls, v: object) -> object:
        return v.strip().upper() if isinstance(v, str) else v

    @model_validator(mode="after")
    def _coerente(self) -> "CupomIn":
        if self.tipo == "percentual" and self.valor > 100:
            raise ValueError("O desconto percentual vai até 100%.")
        if self.valido_de and self.valido_ate and self.valido_ate < self.valido_de:
            raise ValueError("A data final da validade é anterior à inicial.")
        return self


class CupomOut(BaseModel):
    id: str
    codigo: str
    tipo: Literal["percentual", "valor"]
    valor: float
    valido_de: Optional[date] = None
    valido_ate: Optional[date] = None
    limite_usos: Optional[int] = None
    uma_vez_por_aluno: bool = False
    ativo: bool = True
    usos: int = 0
