"""Endpoints das dashboards por perfil (Polo, Escola, Professor e Aluno).

Escopo (RN-09) reaproveita ``check_polo_scope``/``check_escola_scope``. Professor só vê o próprio
detalhe; Polo/Escola veem os professores da sua unidade. Os retornos são dicionários prontos para a
tela (datas ISO, percentuais já calculados).
"""
from __future__ import annotations

import uuid
from datetime import date, timedelta
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.file_storage import academic_file_response
from app.modules.auth.dependencies import get_current_user, require_role
from app.modules.auth.roles import perfil_do_usuario
from app.modules.auth.schemas import UserResponse
from app.modules.dashboards import repository as repo
from app.modules.polos_escolas.dependencies import check_escola_scope, check_polo_scope

router = APIRouter(prefix="/dashboards", tags=["Dashboards por perfil"])

_POLO = ["admin", "secretario_geral", "polo"]
_ESCOLA = ["admin", "secretario_geral", "polo", "escola"]
_PROFESSOR = ["admin", "secretario_geral", "polo", "escola", "professor"]
_ALUNO = ["aluno"]


def _periodo(data_inicio: Optional[date], data_fim: Optional[date]) -> tuple[date, date]:
    """Padrão: últimos 30 dias até hoje."""
    fim = data_fim or date.today()
    inicio = data_inicio or (fim - timedelta(days=30))
    if inicio > fim:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Data de início maior que a data de fim")
    return inicio, fim


def _uuid(valor: Optional[str], campo: str) -> Optional[str]:
    if not valor:
        return None
    try:
        return str(uuid.UUID(str(valor)))
    except ValueError:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=f"{campo} inválido")


def _db(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except RuntimeError as exc:  # pool sem PG_DSN
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="Banco de dados indisponível") from exc


def _escopo_polo(user: UserResponse, polo_id: str, escola_id: Optional[str]) -> tuple[str, Optional[str]]:
    polo_id = _uuid(polo_id, "polo_id")
    escola_id = _uuid(escola_id, "escola_id")
    check_polo_scope(user, polo_id)
    if escola_id:
        check_escola_scope(user, escola_id)
    return polo_id, escola_id


def _escopo_escola(user: UserResponse, escola_id: str) -> str:
    escola_id = _uuid(escola_id, "escola_id")
    check_escola_scope(user, escola_id)
    return escola_id


def _resolver_professor(user: UserResponse, professor_id: str) -> str:
    """`me` → professor do usuário logado. Demais perfis: precisam ter o professor na sua unidade."""
    perfil = perfil_do_usuario(user)
    proprio = _db(repo.professor_por_usuario, str(user.id))
    if professor_id == "me":
        if not proprio:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Usuário sem cadastro de professor")
        return proprio
    professor_id = _uuid(professor_id, "professor_id")
    if perfil in ("admin", "secretario_geral") or professor_id == proprio:
        return professor_id
    if perfil == "polo" and user.polo_id and _db(repo.professor_na_unidade, professor_id, str(user.polo_id), None):
        return professor_id
    if perfil == "escola" and user.escola_id and _db(
            repo.professor_na_unidade, professor_id, None, str(user.escola_id)):
        return professor_id
    raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Acesso negado a este professor")


# ---------------------------------------------------------------------------
# Polo
# ---------------------------------------------------------------------------


@router.get("/polo/{polo_id}/resumo", dependencies=[Depends(require_role(_POLO))])
async def resumo_polo(polo_id: str, escola_id: Optional[str] = None, data_inicio: Optional[date] = None,
                      data_fim: Optional[date] = None, user: UserResponse = Depends(get_current_user)):
    polo_id, escola_id = _escopo_polo(user, polo_id, escola_id)
    inicio, fim = _periodo(data_inicio, data_fim)
    return _db(repo.resumo_unidade, polo_id, escola_id, inicio, fim)


@router.get("/polo/{polo_id}/escolas", dependencies=[Depends(require_role(_POLO))])
async def escolas_polo(polo_id: str, data_inicio: Optional[date] = None, data_fim: Optional[date] = None,
                       user: UserResponse = Depends(get_current_user)):
    polo_id, _ = _escopo_polo(user, polo_id, None)
    inicio, fim = _periodo(data_inicio, data_fim)
    return _db(repo.escolas_do_polo, polo_id, inicio, fim)


@router.get("/polo/{polo_id}/turmas", dependencies=[Depends(require_role(_POLO))])
async def turmas_polo(polo_id: str, escola_id: Optional[str] = None, user: UserResponse = Depends(get_current_user)):
    polo_id, escola_id = _escopo_polo(user, polo_id, escola_id)
    return _db(repo.turmas_formacao, polo_id, escola_id)


@router.get("/polo/{polo_id}/professores", dependencies=[Depends(require_role(_POLO))])
async def professores_polo(polo_id: str, escola_id: Optional[str] = None, data_inicio: Optional[date] = None,
                           data_fim: Optional[date] = None, user: UserResponse = Depends(get_current_user)):
    polo_id, escola_id = _escopo_polo(user, polo_id, escola_id)
    inicio, fim = _periodo(data_inicio, data_fim)
    return _db(repo.professores_unidade, polo_id, escola_id, inicio, fim)


@router.get("/polo/{polo_id}/alunos", dependencies=[Depends(require_role(_POLO))])
async def alunos_polo(polo_id: str, escola_id: Optional[str] = None, data_inicio: Optional[date] = None,
                      data_fim: Optional[date] = None, busca: Optional[str] = None, situacao: Optional[str] = None,
                      em_risco: bool = False, limite: int = Query(20, ge=1, le=100), pagina: int = Query(1, ge=1),
                      user: UserResponse = Depends(get_current_user)):
    polo_id, escola_id = _escopo_polo(user, polo_id, escola_id)
    inicio, fim = _periodo(data_inicio, data_fim)
    return _db(repo.alunos_unidade, polo_id, escola_id, inicio, fim, busca, situacao, em_risco,
               limite, (pagina - 1) * limite)


@router.get("/polo/{polo_id}/serie", dependencies=[Depends(require_role(_POLO))])
async def serie_polo(polo_id: str, escola_id: Optional[str] = None, meses: int = Query(12, ge=3, le=24),
                     user: UserResponse = Depends(get_current_user)):
    polo_id, escola_id = _escopo_polo(user, polo_id, escola_id)
    return _db(repo.serie_mensal, polo_id, escola_id, meses)


# ---------------------------------------------------------------------------
# Escola
# ---------------------------------------------------------------------------


@router.get("/escola/{escola_id}/resumo", dependencies=[Depends(require_role(_ESCOLA))])
async def resumo_escola(escola_id: str, data_inicio: Optional[date] = None, data_fim: Optional[date] = None,
                        user: UserResponse = Depends(get_current_user)):
    escola_id = _escopo_escola(user, escola_id)
    inicio, fim = _periodo(data_inicio, data_fim)
    return _db(repo.resumo_unidade, None, escola_id, inicio, fim)


@router.get("/escola/{escola_id}/turmas", dependencies=[Depends(require_role(_ESCOLA))])
async def turmas_escola(escola_id: str, user: UserResponse = Depends(get_current_user)):
    escola_id = _escopo_escola(user, escola_id)
    return _db(repo.turmas_formacao, None, escola_id)


@router.get("/escola/{escola_id}/alunos", dependencies=[Depends(require_role(_ESCOLA))])
async def alunos_escola(escola_id: str, data_inicio: Optional[date] = None, data_fim: Optional[date] = None,
                        busca: Optional[str] = None, situacao: Optional[str] = None, em_risco: bool = False,
                        limite: int = Query(20, ge=1, le=100), pagina: int = Query(1, ge=1),
                        user: UserResponse = Depends(get_current_user)):
    escola_id = _escopo_escola(user, escola_id)
    inicio, fim = _periodo(data_inicio, data_fim)
    return _db(repo.alunos_unidade, None, escola_id, inicio, fim, busca, situacao, em_risco,
               limite, (pagina - 1) * limite)


@router.get("/escola/{escola_id}/professores", dependencies=[Depends(require_role(_ESCOLA))])
async def professores_escola(escola_id: str, data_inicio: Optional[date] = None, data_fim: Optional[date] = None,
                             user: UserResponse = Depends(get_current_user)):
    escola_id = _escopo_escola(user, escola_id)
    inicio, fim = _periodo(data_inicio, data_fim)
    return _db(repo.professores_unidade, None, escola_id, inicio, fim)


@router.get("/escola/{escola_id}/serie", dependencies=[Depends(require_role(_ESCOLA))])
async def serie_escola(escola_id: str, meses: int = Query(12, ge=3, le=24), user: UserResponse = Depends(get_current_user)):
    escola_id = _escopo_escola(user, escola_id)
    return _db(repo.serie_mensal, None, escola_id, meses)


# ---------------------------------------------------------------------------
# Professor
# ---------------------------------------------------------------------------


@router.get("/professor/{professor_id}/detalhe", dependencies=[Depends(require_role(_PROFESSOR))])
async def detalhe_professor(professor_id: str, data_inicio: Optional[date] = None, data_fim: Optional[date] = None,
                            user: UserResponse = Depends(get_current_user)):
    pid = _resolver_professor(user, professor_id)
    inicio, fim = _periodo(data_inicio, data_fim)
    dados = _db(repo.professor_detalhe, pid, inicio, fim)
    if not dados:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Professor não encontrado")
    return dados


@router.get("/professor/{professor_id}/aulas/{aula_id}/chamada", dependencies=[Depends(require_role(_PROFESSOR))])
async def chamada_aula(professor_id: str, aula_id: str, user: UserResponse = Depends(get_current_user)):
    pid = _resolver_professor(user, professor_id)
    dados = _db(repo.chamada_da_aula, pid, _uuid(aula_id, "aula_id"))
    if not dados:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Aula não encontrada")
    return dados


@router.get("/professor/{professor_id}/materiais/{material_id}/arquivo",
            dependencies=[Depends(require_role(_PROFESSOR))])
async def baixar_material(professor_id: str, material_id: str, user: UserResponse = Depends(get_current_user)):
    pid = _resolver_professor(user, professor_id)
    material = _db(repo.material_do_professor, pid, _uuid(material_id, "material_id"))
    if not material:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Material não encontrado")
    return await academic_file_response(material)


# ---------------------------------------------------------------------------
# Aluno
# ---------------------------------------------------------------------------


@router.get("/aluno/me/resumo", dependencies=[Depends(require_role(_ALUNO))])
async def resumo_aluno(user: UserResponse = Depends(get_current_user)):
    dados = _db(repo.aluno_resumo, str(user.id))
    if not dados:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Usuário sem cadastro de aluno")
    return dados


# ---------------------------------------------------------------------------
# Calendário
# ---------------------------------------------------------------------------


@router.get("/calendario", dependencies=[Depends(get_current_user)])
async def calendario(mes: str = Query(..., pattern=r"^\d{4}-\d{2}$"), polo_id: Optional[str] = None,
                     escola_id: Optional[str] = None, escopo: Optional[str] = Query(None, pattern="^(professor|aluno)$"),
                     user: UserResponse = Depends(get_current_user)) -> Dict[str, Any]:
    """Aulas do mês (AAAA-MM). `escopo=professor|aluno` usa o vínculo do usuário logado."""
    ano, m = (int(x) for x in mes.split("-"))
    if not 1 <= m <= 12:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Mês inválido")
    inicio = date(ano, m, 1)
    fim = (date(ano + (m == 12), m % 12 + 1, 1)) - timedelta(days=1)
    perfil = perfil_do_usuario(user)
    kwargs: Dict[str, Any] = {}
    if escopo == "professor":
        kwargs["professor_id"] = _resolver_professor(user, "me")
    elif escopo == "aluno":
        aluno_id = _db(repo.aluno_por_usuario, str(user.id))
        if not aluno_id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Usuário sem cadastro de aluno")
        kwargs["aluno_id"] = aluno_id
    elif escola_id:
        if perfil not in ("admin", "secretario_geral", "polo", "escola"):
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Perfil não autorizado")
        kwargs["escola_id"] = _escopo_escola(user, escola_id)
        if polo_id:
            kwargs["polo_id"], _ = _escopo_polo(user, polo_id, None)
    elif polo_id:
        if perfil not in ("admin", "secretario_geral", "polo"):
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Perfil não autorizado")
        kwargs["polo_id"], _ = _escopo_polo(user, polo_id, None)
    elif perfil not in ("admin", "secretario_geral"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Informe polo_id, escola_id ou escopo")
    dias = _db(repo.calendario_aulas, inicio, fim, **kwargs)
    return {"mes": mes, "inicio": inicio.isoformat(), "fim": fim.isoformat(), "dias": dias}


# ---------------------------------------------------------------------------
# Finanças e Logística (filtros padrão do módulo financeiro)
# ---------------------------------------------------------------------------

from app.modules.auth.dependencies import require_area  # noqa: E402
from app.modules.dashboards import financeiro_repository as fin  # noqa: E402
from app.modules.financeiro.operacao_service import OperacaoService  # noqa: E402
from app.modules.financeiro.router import filtros_periodo, get_operacao_service  # noqa: E402
from app.modules.financeiro.schemas import FiltrosPeriodo  # noqa: E402
from app.modules.financeiro.service import escopo_do_usuario  # noqa: E402


def _variacao(atual: float, anterior: float) -> Optional[float]:
    return round((atual - anterior) / anterior * 100, 1) if anterior else None


@router.get("/financeiro", dependencies=[Depends(require_area("financeiro"))])
async def dashboard_financeiro(filtros: FiltrosPeriodo = Depends(filtros_periodo),
                               user: UserResponse = Depends(get_current_user),
                               operacao: OperacaoService = Depends(get_operacao_service)):
    """Vendas (data do pedido) com comparação ao período anterior, caixa (data do pagamento),
    contas a receber por vencimento, inadimplência e ocorrências."""
    atual, anterior = fin.resolver_periodo(filtros)
    escopo = escopo_do_usuario(user)
    vendas = operacao.kpis_vendas(atual, user).model_dump()
    vendas_ant = operacao.kpis_vendas(anterior, user).model_dump()
    caixa = _db(fin.caixa, atual, escopo)
    caixa_ant = _db(fin.caixa, anterior, escopo)
    receber = _db(fin.contas_a_receber, atual, escopo)
    vencido_total = receber["vencido_1_30"] + receber["vencido_31_60"] + receber["vencido_60_mais"]
    base_inad = float(caixa["recebido"] or 0) + float(receber["total_aberto"] or 0)
    return {
        "periodo": {"inicio": atual.data_inicio, "fim": atual.data_fim},
        "periodo_anterior": {"inicio": anterior.data_inicio, "fim": anterior.data_fim},
        "vendas": vendas,
        "variacao": {
            "receita_paga": _variacao(vendas["receita_paga"], vendas_ant["receita_paga"]),
            "pedidos_pagos": _variacao(vendas["pedidos_pagos"], vendas_ant["pedidos_pagos"]),
            "ticket_medio": _variacao(vendas["ticket_medio"], vendas_ant["ticket_medio"]),
            "recebido": _variacao(float(caixa["recebido"] or 0), float(caixa_ant["recebido"] or 0)),
        },
        "caixa": caixa,
        "contas_a_receber": {**receber, "vencido_total": round(vencido_total, 2)},
        "inadimplencia_pct": round(vencido_total / base_inad * 100, 1) if base_inad else None,
        "ocorrencias": _db(fin.ocorrencias, atual, escopo),
        **_db(fin.receita_por_uf_e_disciplina, atual, escopo),
    }


@router.get("/financeiro/serie", dependencies=[Depends(require_area("financeiro"))])
async def serie_financeira(filtros: FiltrosPeriodo = Depends(filtros_periodo),
                           user: UserResponse = Depends(get_current_user)):
    return _db(fin.serie_financeira, filtros, escopo_do_usuario(user))


@router.get("/logistica", dependencies=[Depends(require_area("logistica"))])
async def dashboard_logistica(filtros: FiltrosPeriodo = Depends(filtros_periodo),
                              user: UserResponse = Depends(get_current_user)):
    """Fila de envio e envelhecimento, trânsito, enviados/entregues no período, prazos, transportadoras,
    destinos, trocas e estoque (ruptura)."""
    atual, _ = fin.resolver_periodo(filtros)
    dados = _db(fin.logistica, atual, escopo_do_usuario(user))
    return {"periodo": {"inicio": atual.data_inicio, "fim": atual.data_fim}, **dados}


@router.get("/logistica/serie", dependencies=[Depends(require_area("logistica"))])
async def serie_logistica(filtros: FiltrosPeriodo = Depends(filtros_periodo),
                          user: UserResponse = Depends(get_current_user)):
    return _db(fin.serie_logistica, filtros, escopo_do_usuario(user))
