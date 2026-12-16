"""Regras das vendas EAD.

Disciplina à venda na loja = liberada pelo calendário da Turma EAD do aluno **e** publicada pelo
admin no AVA (``ava_disciplina_config.publicado`` com aulas). Preço sempre do AVA (R$ 45 padrão),
com o livro físico opcional (R$ 25 padrão, sem licença). Vencido o prazo sem concluir, a
disciplina só volta com novo pagamento (RN-03): a recompra ganha prazo novo a partir da liberação.
"""
from __future__ import annotations

import logging
from datetime import date, datetime, timedelta, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple

from fastapi import HTTPException, status

from app.core.marca import marca
from app.core.security import hash_password
from app.modules.auth.repository import get_auth_repository
from app.modules.auth.schemas import LoginResponse, UserResponse
from app.modules.auth.service import AuthService
from app.modules.notificacoes import notificar_perfil
from app.modules.carga_horaria import cronograma as cr
from app.modules.cupons.service import aplicar_cupom
from app.modules.carga_horaria.repository import get_carga_horaria_repository
from app.modules.carga_horaria.service import CargaHorariaService, regras_do_calendario
from app.modules.ead_vendas.repository import JaInscrito, PostgresVendasEadRepository, TurmaLotada
from app.modules.ead_vendas.schemas import (
    CheckoutIn,
    CupomLojaIn,
    CupomLojaOut,
    CursoLivreDetalheOut,
    CursoLivreLojaOut,
    CursoLivreVitrineOut,
    DisciplinaCursoLivreOut,
    ResponsavelPagamentoIn,
    DisciplinaLojaOut,
    DisciplinaVitrineOut,
    EnderecoOut,
    InscricaoIn,
    LojaOut,
    PedidoAlunoOut,
    TurmaLojaOut,
    TurmaVitrineDetalheOut,
    TurmaVitrineOut,
)
from app.modules.financeiro import pedidos as regras_pedido
from app.modules.financeiro.cobranca_service import CobrancaService
from app.modules.financeiro.gateways.base import EnderecoPagador, Pagador
from app.modules.financeiro.repository import get_financeiro_repository
from app.modules.financeiro.service import FinanceiroService
from app.modules.instalacao.licenca import hoje_local
from app.core.documentos import DocumentoInternacional, cpf_valido, limpar_telefone, normalizar_cpf, validar_identificacao
from app.core.endereco import MSG_SO_LICENCA, no_brasil

logger = logging.getLogger(__name__)


def identificacao_ou_422(cpf: Optional[str], doc: DocumentoInternacional) -> Optional[str]:
    """CPF válido ou documento internacional completo; devolve o CPF só com dígitos (ou None)."""
    try:
        return validar_identificacao(cpf, doc.doc_internacional_tipo, doc.doc_internacional_numero,
                                     doc.doc_internacional_pais)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"{exc}.")

_PAGOS = {"pago", "paga", "aprovado", "aprovada", "confirmado", "confirmada", "liberado", "liberada", "concluido",
          "paid", "received", "confirmed", "received_in_cash"}
_LIMITE_INSCRICOES_IP = 5      # por janela
_JANELA_INSCRICOES_MIN = 60
_CAMPOS_ENDERECO = ("cep", "logradouro", "numero", "complemento", "bairro", "cidade", "uf")


def _hoje() -> date:
    return datetime.now(timezone.utc).date()


def _data(valor: Any) -> Optional[date]:
    if isinstance(valor, datetime):
        return valor.date()
    return valor if isinstance(valor, date) else None


def _vagas_restantes(t: Dict[str, Any]) -> Optional[int]:
    return max(int(t["vagas"]) - int(t.get("total_alunos") or 0), 0) if t.get("vagas") else None


def _turma_vitrine(t: Dict[str, Any]) -> TurmaVitrineOut:
    dados = {k: t.get(k) for k in TurmaVitrineOut.model_fields if k in t}
    dados.update(vagas_restantes=_vagas_restantes(t), total_disciplinas=int(t.get("total_disciplinas") or 0))
    return TurmaVitrineOut(**dados)


def _curso_vitrine(c: Dict[str, Any]) -> CursoLivreVitrineOut:
    por_curso = c.get("modo_venda_ead", "curso") == "curso"
    return CursoLivreVitrineOut(
        id=c["id"], nome=c["nome"], descricao=c.get("descricao"), carga_horaria_total=c.get("carga_horaria_total"),
        total_disciplinas=int(c.get("total_disciplinas") or 0), modo_venda="curso" if por_curso else "disciplina",
        valor_ead=float(c["valor_ead"]) if por_curso else None,
        valor_minimo=None if por_curso or c.get("valor_minimo") is None else float(c["valor_minimo"]),
        capa_url=c.get("capa_url"),
    )


def linhas_por_conclusao(disciplinas: List[Dict[str, Any]], conclusoes: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Curso livre vendido por disciplina: sem calendário nem prazo; cada uma abre quando a anterior é concluída."""
    linhas: Dict[str, Dict[str, Any]] = {}
    anterior_concluida = True
    for d in disciplinas:
        concluida = d["id"] in conclusoes
        linhas[d["id"]] = {"situacao": "concluida" if concluida else "liberada" if anterior_concluida else "aguardando"}
        anterior_concluida = concluida
    return linhas


def _paga(compra: Optional[Dict[str, Any]]) -> bool:
    return bool(compra and (compra.get("liberada_em") or (compra.get("status_pagamento") or "").strip().lower() in _PAGOS))


def estado_curso(disciplinas: List[Dict[str, Any]], compras: Dict[str, Dict[str, Any]]) -> Tuple[str, Optional[str]]:
    """(estado, pedido em aberto) do curso livre pelas compras das disciplinas.

    shortcut: "comprado" = alguma disciplina paga; disciplina incluída no curso depois da compra não abre
    sozinha (o admin libera pela ficha do aluno). Upgrade: liberar no AVA por compra do curso.
    """
    das_disciplinas = [compras.get(d["id"]) for d in disciplinas]
    if any(_paga(c) for c in das_disciplinas):
        return "comprado", None
    for c in das_disciplinas:
        if c and c.get("status_pagamento") == "pendente" and c.get("pagamento_status") == "pendente":
            return "pendente", c.get("pedido_id")
    if not any(d.get("publicado") and int(d.get("total_aulas") or 0) for d in disciplinas):
        return "em_breve", None
    return "disponivel", None


class VendasEadService:
    def __init__(self, repo: PostgresVendasEadRepository) -> None:
        self.repo = repo
        self.carga = get_carga_horaria_repository()
        self.fin_repo = get_financeiro_repository()

    # ------------------------------------------------------------------ cronograma

    def _cronograma(self, turma_id: str, curso_id: str, inicio: date, conclusoes: Dict[str, date],
                    hoje: date) -> tuple[Dict[str, Dict[str, Any]], Any]:
        contexto = self.carga.contexto_turma(turma_id) or {}
        regras = regras_do_calendario(contexto.get("calendario"))
        disciplinas = CargaHorariaService(self.carga)._disciplinas_ead(curso_id)
        linhas = cr.cronograma_ead(disciplinas, inicio, regras, conclusoes, hoje)
        return {l["disciplina_id"]: l for l in linhas}, regras

    # ------------------------------------------------------------------ vitrine

    def vitrine(self) -> List[TurmaVitrineOut]:
        return [_turma_vitrine(t) for t in self.repo.turmas_abertas()]

    def _turma_aberta(self, turma_id: str) -> Dict[str, Any]:
        t = self.repo.turma(turma_id)
        if not t:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Turma EAD não encontrada ou com matrículas encerradas.")
        return t

    def turma(self, turma_id: str) -> TurmaVitrineDetalheOut:
        t = self._turma_aberta(turma_id)
        hoje = _hoje()
        inicio = max(_data(t.get("data_inicio")) or hoje, hoje)  # quem entra hoje começa hoje (ou no início)
        crono, regras = self._cronograma(t["id"], t["curso_id"], inicio, {}, hoje)
        disciplinas = []
        for d in self.repo.disciplinas_venda(t["curso_id"]):
            linha = crono.get(d["id"], {})
            disciplinas.append(DisciplinaVitrineOut(
                id=d["id"], nome=d["nome"], semestre=d.get("semestre"), carga_horaria=int(d.get("carga_horaria") or 0),
                valor_ead=float(d["valor_ead"]), livro_disponivel=bool(d["livro_disponivel"]),
                valor_livro_ead=float(d["valor_livro_ead"]), prazo_dias=linha.get("prazo_dias"),
                libera_em_prevista=linha.get("liberada_em"),
            ))
        base = _turma_vitrine(t)
        return TurmaVitrineDetalheOut(**base.model_dump(), liberacao=regras.ead_liberacao, disciplinas=disciplinas)

    def cursos_livres(self) -> List[CursoLivreVitrineOut]:
        return [_curso_vitrine(c) for c in self.repo.cursos_livres_abertos()]

    def _curso_aberto(self, curso_id: str) -> Dict[str, Any]:
        c = self.repo.curso_livre(curso_id)
        if not c:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Curso livre não encontrado ou fora de venda.")
        return c

    def curso_livre(self, curso_id: str) -> CursoLivreDetalheOut:
        c = self._curso_aberto(curso_id)
        por_disciplina = c.get("modo_venda_ead") == "disciplina"
        disciplinas = [DisciplinaCursoLivreOut(id=d["id"], nome=d["nome"], carga_horaria=int(d.get("carga_horaria") or 0),
                                               total_aulas=int(d.get("total_aulas") or 0),
                                               valor_ead=float(d["valor_ead"]) if por_disciplina else None)
                       for d in self.repo.disciplinas_venda(c["id"])]
        return CursoLivreDetalheOut(**_curso_vitrine(c).model_dump(), disciplinas=disciplinas)

    # ------------------------------------------------------------------ inscrição pública

    def inscrever(self, dados: InscricaoIn, ip: Optional[str]) -> LoginResponse:
        if dados.site:  # honeypot preenchido: robô
            raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Não foi possível concluir a inscrição.")
        if not dados.aceite_termos:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="É preciso aceitar os termos para se matricular.")
        if ip and self.repo.inscricoes_recentes_do_ip(ip, _JANELA_INSCRICOES_MIN) >= _LIMITE_INSCRICOES_IP:
            raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS,
                                detail="Muitas inscrições a partir desta rede. Tente novamente mais tarde.")
        cpf = identificacao_ou_422(dados.cpf, dados)
        if dados.data_nascimento >= _hoje() or dados.data_nascimento.year < 1900:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Data de nascimento inválida.")
        email = dados.email.strip().lower()
        if self.repo.email_em_uso(email) or (cpf and self.repo.cpf_em_uso(cpf)):
            raise HTTPException(status.HTTP_409_CONFLICT,
                                detail=f"Você já tem cadastro no {marca().nome_curto}. Entre com o seu e-mail e senha para se matricular.")
        if dados.curso_id:  # curso livre: matrícula no curso, sem turma nem vagas
            alvo = self._curso_aberto(dados.curso_id)
            destino = {"curso_id": alvo["id"]}
            rotulo = f"Curso livre: {alvo['nome']}"
        else:
            alvo = self._turma_aberta(dados.turma_id)
            if _vagas_restantes(alvo) == 0:
                raise HTTPException(status.HTTP_409_CONFLICT, detail="As vagas desta turma esgotaram.")
            destino = {"turma_id": alvo["id"]}
            rotulo = f"Turma: {alvo['nome']}"
        perfil_id = self.repo.perfil_aluno_id()
        if not perfil_id:
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="Inscrições indisponíveis no momento.")
        try:
            criado = self.repo.criar_aluno_inscrito({
                "nome": dados.nome.strip(), "sobrenome": dados.sobrenome.strip(), "email": email, "cpf": cpf,
                **dados.campos_doc(),
                "celular": limpar_telefone(dados.celular), "data_nascimento": dados.data_nascimento,
                "senha_hash": hash_password(dados.senha), "perfil_id": perfil_id,
            }, **destino)
        except TurmaLotada:
            raise HTTPException(status.HTTP_409_CONFLICT, detail="As vagas desta turma esgotaram.")
        except LookupError as exc:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(exc))
        auth_repo = get_auth_repository()
        auth_repo.record_audit_log(usuario_id=criado["usuario_id"], acao="inscricao_ead", entidade="alunos",
                                   entidade_id=criado["aluno_id"],
                                   dados_depois={**destino, "destino": rotulo}, ip=ip)
        notificar_perfil("admin", titulo=f"Nova inscrição EAD: {dados.nome.strip()} {dados.sobrenome.strip()}",
                         mensagem=rotulo, link="/admin/ead/matriculas", evento="ead_inscricao")
        usuario = auth_repo.get_user_by_email(email)
        if not usuario:  # não deveria acontecer
            raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Inscrição feita; entre com o seu e-mail.")
        auth_repo.update_user_last_login(criado["usuario_id"])
        return AuthService(auth_repo).emitir_sessao(usuario, ip)

    def inscrever_aluno(self, ctx: Dict[str, Any], turma_id: str) -> LojaOut:
        turma = self._turma_aberta(turma_id)
        try:
            self.repo.inscrever_aluno(ctx["aluno"]["id"], turma["id"])
        except JaInscrito:
            raise HTTPException(status.HTTP_409_CONFLICT, detail="Você já está nesta turma.")
        except TurmaLotada:
            raise HTTPException(status.HTTP_409_CONFLICT, detail="As vagas desta turma esgotaram.")
        except LookupError as exc:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(exc))
        return self.loja(ctx)

    def entrar_no_curso(self, ctx: Dict[str, Any], curso_id: str) -> LojaOut:
        """Aluno já cadastrado entra num curso livre (no preço único, a compra também matricula)."""
        curso = self._curso_aberto(curso_id)
        try:
            self.repo.inscrever_no_curso(ctx["aluno"]["id"], curso["id"])
        except JaInscrito:
            pass  # já está no curso: só devolve a loja
        except LookupError as exc:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(exc))
        return self.loja(ctx)

    # ------------------------------------------------------------------ loja

    @staticmethod
    def _estado(d: Dict[str, Any], linha: Dict[str, Any], compra: Optional[Dict[str, Any]], ao_vencer: str,
                hoje: date, bolsista: bool = False) -> Dict[str, Any]:
        prazo_dias = linha.get("prazo_dias")
        saida: Dict[str, Any] = {"libera_em": linha.get("liberada_em"), "data_limite": linha.get("data_limite"),
                                 "prazo_dias": prazo_dias}
        pago = bool(compra and (compra.get("liberada_em")
                                or (compra.get("status_pagamento") or "").strip().lower() in _PAGOS))
        if pago:
            saida.update(pedido_id=compra.get("pedido_id"), com_livro=bool(compra.get("com_livro")))
            if linha.get("situacao") == "concluida":
                return {**saida, "estado": "concluida"}
            limite = linha.get("data_limite")
            liberada = _data(compra.get("liberada_em"))
            if limite and liberada and liberada > limite and prazo_dias:
                limite = liberada + timedelta(days=int(prazo_dias))
                saida["data_limite"] = limite
            vencida = bool(limite and hoje > limite and ao_vencer != "alertar") or bool(compra.get("reprovado_por_prazo"))
            return {**saida, "estado": "recompra" if vencida else "comprada"}
        if bolsista:  # bolsa integral: segue o calendário, sem compra
            if linha.get("situacao") == "concluida":
                return {**saida, "estado": "concluida"}
            if linha.get("situacao") == "aguardando":
                return {**saida, "estado": "aguardando"}
            if not d.get("publicado") or not int(d.get("total_aulas") or 0):
                return {**saida, "estado": "em_breve"}
            limite = linha.get("data_limite")
            vencida = bool(limite and hoje > limite and ao_vencer != "alertar")
            return {**saida, "estado": "encerrada" if vencida else "bolsa"}
        if compra and compra.get("status_pagamento") == "pendente" and compra.get("pagamento_status") == "pendente":
            return {**saida, "estado": "pendente", "pedido_id": compra.get("pedido_id"),
                    "com_livro": bool(compra.get("com_livro"))}
        if linha.get("situacao") == "aguardando":
            return {**saida, "estado": "aguardando"}
        if not d.get("publicado") or not int(d.get("total_aulas") or 0):
            return {**saida, "estado": "em_breve"}
        return {**saida, "estado": "disponivel"}

    def _compras(self, aluno_id: str) -> Dict[str, Dict[str, Any]]:
        """Compra que vale para cada disciplina do aluno."""
        compras: Dict[str, Dict[str, Any]] = {}
        for c in self.repo.compras_do_aluno(aluno_id):  # já vem da mais relevante para a menos
            compras.setdefault(c["disciplina_id"], c)
        return compras

    @staticmethod
    def _disciplina_loja(d: Dict[str, Any], estado: Dict[str, Any]) -> DisciplinaLojaOut:
        return DisciplinaLojaOut(
            id=d["id"], nome=d["nome"], semestre=d.get("semestre"), carga_horaria=int(d.get("carga_horaria") or 0),
            capa_url=d.get("capa_url"), descricao=d.get("descricao_ava"), total_aulas=int(d.get("total_aulas") or 0),
            valor_ead=float(d["valor_ead"]), livro_disponivel=bool(d["livro_disponivel"]),
            valor_livro_ead=float(d["valor_livro_ead"]), **estado,
        )

    def _cursos_loja(self, aluno_id: str) -> List[CursoLivreLojaOut]:
        compras = self._compras(aluno_id)
        hoje = _hoje()
        saida = []
        for c in self.repo.cursos_livres_do_aluno(aluno_id):
            disciplinas = self.repo.disciplinas_venda(c["id"])
            estado, pedido_id = estado_curso(disciplinas, compras)
            itens = []
            if c.get("modo_venda_ead") == "disciplina":
                conclusoes = {d_id: dt for (_, d_id), dt in
                              self.carga.conclusoes_ava([aluno_id], [d["id"] for d in disciplinas]).items()}
                linhas = linhas_por_conclusao(disciplinas, conclusoes)
                itens = [self._disciplina_loja(d, self._estado(d, linhas[d["id"]], compras.get(d["id"]), "alertar", hoje))
                         for d in disciplinas]
            saida.append(CursoLivreLojaOut(**_curso_vitrine(c).model_dump(), estado=estado, pedido_id=pedido_id,
                                           disciplinas=itens))
        return saida

    def _turmas_loja(self, aluno_id: str) -> List[TurmaLojaOut]:
        hoje = _hoje()
        turmas = self.repo.turmas_do_aluno(aluno_id)
        if not turmas:
            return []
        compras = self._compras(aluno_id)
        saida = []
        for t in turmas:
            disciplinas = self.repo.disciplinas_venda(t["curso_id"])
            conclusoes = {d_id: dt for (_, d_id), dt in
                          self.carga.conclusoes_ava([aluno_id], [d["id"] for d in disciplinas]).items()}
            inicio = CargaHorariaService._inicio_aluno(t.get("data_inicio"), t.get("data_matricula"))
            crono, regras = self._cronograma(t["id"], t["curso_id"], inicio, conclusoes, hoje)
            itens = [self._disciplina_loja(d, self._estado(d, crono.get(d["id"], {}), compras.get(d["id"]),
                                                           regras.ead_ao_vencer, hoje, bolsista=bool(t.get("bolsista"))))
                     for d in disciplinas]
            saida.append(TurmaLojaOut(id=t["id"], bolsista=bool(t.get("bolsista")), nome=t["nome"], codigo=t.get("codigo"), curso_id=t["curso_id"],
                                      curso_nome=t["curso_nome"], data_inicio=t.get("data_inicio"),
                                      data_fim=t.get("data_fim"), disciplinas=itens))
        return saida

    def loja(self, ctx: Dict[str, Any]) -> LojaOut:
        aluno_id = ctx["aluno"]["id"]
        turmas = self._turmas_loja(aluno_id)
        minhas = {t.id for t in turmas}
        cursos = self._cursos_loja(aluno_id)
        meus_cursos = {c.id for c in cursos}
        dados = self.repo.dados_aluno(aluno_id) or {}
        return LojaOut(
            nome=ctx["user"].nome,
            turmas=turmas,
            outras_turmas=[t for t in self.vitrine() if t.id not in minhas],
            cursos_livres=cursos,
            outros_cursos_livres=[c for c in self.cursos_livres() if c.id not in meus_cursos],
            endereco=EnderecoOut(**{c: dados.get(c) for c in _CAMPOS_ENDERECO}, pais=dados.get("pais") or "BR"),
            tem_cpf=cpf_valido(normalizar_cpf(dados.get("cpf") or "")),
        )

    # ------------------------------------------------------------------ checkout

    def _localizar(self, aluno_id: str, disciplina_id: str,
                   turma_id: Optional[str]) -> Tuple[str, Optional[str], DisciplinaLojaOut]:
        """(rótulo, turma_id, disciplina): da turma do aluno ou, sem turma_id, de um curso livre por disciplina."""
        for t in self._turmas_loja(aluno_id):
            if turma_id and t.id != turma_id:
                continue
            for d in t.disciplinas:
                if d.id == disciplina_id:
                    return t.nome, t.id, d
        if not turma_id:
            for c in self._cursos_loja(aluno_id):
                for d in c.disciplinas:
                    if d.id == disciplina_id:
                        return f"Curso livre {c.nome}", None, d
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Disciplina não encontrada nas suas turmas EAD.")

    def _pagador(self, dados: Dict[str, Any], endereco: Dict[str, Any],
                 responsavel: Optional[ResponsavelPagamentoIn] = None) -> Pagador:
        cpf = normalizar_cpf(dados.get("cpf") or "")
        if not cpf_valido(cpf) and responsavel:
            # Aluno sem CPF (estrangeiro): a cobrança sai no nome de quem paga.
            return Pagador(
                nome=responsavel.nome, documento=responsavel.documento, email=responsavel.email,
                endereco=EnderecoPagador(**responsavel.endereco.model_dump()),
                referencia=str(dados["aluno_id"]),
            )
        nome = f"{dados.get('nome') or ''} {dados.get('sobrenome') or ''}".strip()
        if not cpf_valido(cpf):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY,
                                detail="Sem CPF no cadastro: informe um responsável pelo pagamento com CPF ou CNPJ.")
        if not nome or not dados.get("email"):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY,
                                detail="Seu cadastro precisa de nome, CPF válido e e-mail para gerar a cobrança. "
                                       "Fale com a secretaria.")
        # Endereço fora do Brasil não serve aos gateways brasileiros: vai vazio (o PIX não precisa dele).
        no_pais = no_brasil(endereco.get("pais"))
        return Pagador(
            nome=nome, documento=cpf, email=dados.get("email"), telefone=dados.get("telefone"),
            endereco=EnderecoPagador(**{c: endereco.get(c) for c in _CAMPOS_ENDERECO}) if no_pais else EnderecoPagador(),
            referencia=str(dados["aluno_id"]),
        )

    def _cancelar_pedido(self, pedido_id: str, motivo: str) -> None:
        try:
            FinanceiroService(self.fin_repo).alterar_status(pedido_id, "cancelado", None, origem="usuario",
                                                            observacao=motivo, campos={"motivo_cancelamento": motivo})
        except HTTPException:
            pass  # já cancelado/pago: nada a fazer
        self.repo.cancelar_compra_do_pedido(pedido_id)

    @staticmethod
    def _itens(d: Any, com_livro: bool) -> List[Dict[str, Any]]:
        itens = [{"produto_id": None, "disciplina_id": None, "descricao": f"Disciplina EAD — {d.nome}",
                  "quantidade": 1, "valor_unitario": regras_pedido.arredondar(d.valor_ead),
                  "valor_total": regras_pedido.arredondar(d.valor_ead)}]
        if com_livro:
            # disciplina_id no item do livro: a logística baixa o Estoque Central de livros no envio.
            itens.append({"produto_id": None, "disciplina_id": d.id, "descricao": f"Livro físico — {d.nome}",
                          "quantidade": 1, "valor_unitario": regras_pedido.arredondar(d.valor_livro_ead),
                          "valor_total": regras_pedido.arredondar(d.valor_livro_ead)})
        return itens

    @staticmethod
    def _cupom(codigo: Optional[str], aluno_id: str, itens: List[Dict[str, Any]]) -> Tuple[Any, Optional[str], Any]:
        """(bruto, cupom_id, desconto) dos itens; sem cupom, desconto zero."""
        bruto, _, _ = regras_pedido.calcular_totais([(i["valor_unitario"], i["quantidade"]) for i in itens])
        if not codigo or not codigo.strip():
            return bruto, None, 0
        cupom_id, desconto = aplicar_cupom(codigo, aluno_id, bruto, hoje_local())
        return bruto, cupom_id, desconto

    @staticmethod
    def _itens_curso(curso: Dict[str, Any]) -> List[Dict[str, Any]]:
        valor = regras_pedido.arredondar(curso["valor_ead"])
        return [{"produto_id": None, "disciplina_id": None, "descricao": f"Curso livre — {curso['nome']}",
                 "quantidade": 1, "valor_unitario": valor, "valor_total": valor}]

    def _curso_preco_unico(self, curso_id: str) -> Dict[str, Any]:
        curso = self._curso_aberto(curso_id)
        if curso.get("modo_venda_ead") != "curso":
            raise HTTPException(status.HTTP_409_CONFLICT, detail="Este curso é vendido por disciplina.")
        return curso

    def simular_cupom(self, ctx: Dict[str, Any], dados: CupomLojaIn) -> CupomLojaOut:
        """Prévia do desconto no checkout (nada é gravado)."""
        if dados.curso_id:
            itens = self._itens_curso(self._curso_preco_unico(dados.curso_id))
        else:
            _, _, d = self._localizar(ctx["aluno"]["id"], dados.disciplina_id, dados.turma_id)
            itens = self._itens(d, dados.com_livro)
        bruto, _, desconto = self._cupom(dados.codigo, ctx["aluno"]["id"], itens)
        return CupomLojaOut(codigo=dados.codigo.strip().upper(), valor_bruto=float(bruto), desconto=float(desconto),
                            valor_total=float(bruto - desconto))

    def _gerar_pedido(self, ctx: Dict[str, Any], dados: CheckoutIn, pagador: Pagador, itens: List[Dict[str, Any]],
                      tipo: str, observacao: str, entrega: Dict[str, Any],
                      criar_compras: Callable[[str, float], None]) -> PedidoAlunoOut:
        """Cupom, pedido, compras e cobrança; se a cobrança falha, o pedido é cancelado."""
        user: UserResponse = ctx["user"]
        aluno_id = ctx["aluno"]["id"]
        bruto, cupom_id, desconto = self._cupom(dados.cupom, aluno_id, itens)
        bruto, desconto, total = regras_pedido.calcular_totais([(i["valor_unitario"], i["quantidade"]) for i in itens],
                                                               desconto)
        pedido_id = self.fin_repo.create_pedido({
            "tipo": tipo, "polo_id": None, "escola_id": None, "aluno_id": aluno_id, "solicitante_id": user.id,
            "status": "aguardando_pagamento", "valor_bruto": bruto, "desconto": desconto, "valor_total": total,
            "cupom_id": cupom_id, "observacao": observacao, **entrega,
        }, itens, user.id)
        criar_compras(pedido_id, float(total))
        try:
            CobrancaService(self.fin_repo).gerar_cobranca_aluno(pedido_id, dados.meio, pagador, aluno_id)
        except HTTPException:
            self._cancelar_pedido(pedido_id, "Falha ao gerar a cobrança")
            raise
        return self.pedido(ctx, pedido_id)

    def _checkout_curso(self, ctx: Dict[str, Any], dados: CheckoutIn) -> PedidoAlunoOut:
        """Curso livre: preço único, uma compra por disciplina no mesmo pedido, sem livro físico."""
        aluno_id = ctx["aluno"]["id"]
        if dados.com_livro:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Curso livre não tem livro físico.")
        curso = self._curso_preco_unico(dados.curso_id)
        try:
            self.repo.inscrever_no_curso(aluno_id, curso["id"])
        except JaInscrito:
            pass  # já matriculado: segue para a compra
        except LookupError as exc:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(exc))
        disciplinas = self.repo.disciplinas_venda(curso["id"])
        estado, _ = estado_curso(disciplinas, self._compras(aluno_id))
        mensagens = {
            "pendente": "Já existe um pagamento em aberto para este curso.",
            "comprado": "Você já comprou este curso.",
            "em_breve": "O conteúdo deste curso ainda não foi publicado. Ele fica à venda assim que for.",
        }
        if estado != "disponivel":
            raise HTTPException(status.HTTP_409_CONFLICT, detail=mensagens.get(estado, "Curso indisponível."))

        cadastro = self.repo.dados_aluno(aluno_id) or {}
        endereco = {c: cadastro.get(c) for c in (*_CAMPOS_ENDERECO, "pais")}
        pagador = self._pagador(cadastro, endereco, dados.responsavel_pagamento)
        # Cobranças antigas vencidas/canceladas das disciplinas do curso saem do caminho.
        antigos = {p for d in disciplinas for p in self.repo.cancelar_compras_abertas(aluno_id, d["id"])}
        for antigo in antigos:
            self._cancelar_pedido(antigo, "Substituído por nova compra")

        ids = [d["id"] for d in disciplinas]
        return self._gerar_pedido(
            ctx, dados, pagador, self._itens_curso(curso), "ead", f"Aluno EAD · Curso livre {curso['nome']}", {},
            lambda pedido_id, total: self.repo.criar_compras_curso(aluno_id, pedido_id, ids, total),
        )

    def checkout(self, ctx: Dict[str, Any], dados: CheckoutIn) -> PedidoAlunoOut:
        if dados.curso_id:
            return self._checkout_curso(ctx, dados)
        aluno_id = ctx["aluno"]["id"]
        rotulo, turma_id, d = self._localizar(aluno_id, dados.disciplina_id, dados.turma_id)
        mensagens = {
            "pendente": "Já existe um pagamento em aberto para esta disciplina.",
            "comprada": "Você já comprou esta disciplina.",
            "concluida": "Você já concluiu esta disciplina.",
            "aguardando": "Esta disciplina ainda não foi liberada pelo calendário da sua turma." if turma_id
                          else "Conclua a disciplina anterior para liberar esta.",
            "em_breve": "O conteúdo desta disciplina ainda não foi publicado. Ela fica à venda assim que for.",
            "bolsa": "Você é bolsista: esta disciplina já está liberada sem custo.",
            "encerrada": "O prazo desta disciplina terminou. Fale com a secretaria para reabrir.",
        }
        if d.estado not in ("disponivel", "recompra"):
            raise HTTPException(status.HTTP_409_CONFLICT, detail=mensagens.get(d.estado, "Disciplina indisponível."))
        if dados.com_livro and not d.livro_disponivel:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="O livro físico não está disponível para esta disciplina.")

        cadastro = self.repo.dados_aluno(aluno_id) or {}
        if dados.com_livro and not no_brasil(cadastro.get("pais")):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail=MSG_SO_LICENCA)
        endereco = {c: cadastro.get(c) for c in (*_CAMPOS_ENDERECO, "pais")}
        if dados.endereco:
            endereco = dados.endereco.model_dump()
            endereco["cep"] = "".join(filter(str.isdigit, endereco["cep"]))
            endereco["uf"] = endereco["uf"].upper()
            self.repo.salvar_endereco(cadastro["usuario_id"], endereco)
        if dados.com_livro and not all(endereco.get(c) for c in ("cep", "logradouro", "numero", "cidade", "uf")):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Informe o endereço de entrega do livro.")
        pagador = self._pagador(cadastro, endereco, dados.responsavel_pagamento)

        # Cobranças antigas vencidas/canceladas da mesma disciplina saem do caminho.
        for antigo in self.repo.cancelar_compras_abertas(aluno_id, d.id):
            self._cancelar_pedido(antigo, "Substituído por nova compra")

        entrega = {f"entrega_{c}": endereco.get(c) for c in _CAMPOS_ENDERECO} if dados.com_livro else {}
        if dados.com_livro:
            entrega["entrega_nome"] = pagador.nome
            entrega["entrega_telefone"] = pagador.telefone
        return self._gerar_pedido(
            ctx, dados, pagador, self._itens(d, dados.com_livro), "ead_livro" if dados.com_livro else "ead",
            f"Aluno EAD · {rotulo}", entrega,
            lambda pedido_id, total: self.repo.criar_compra({
                "aluno_id": aluno_id, "disciplina_id": d.id, "valor": total, "pedido_id": pedido_id,
                "turma_id": turma_id, "com_livro": dados.com_livro}),
        )

    # ------------------------------------------------------------------ pedidos

    def pedidos(self, ctx: Dict[str, Any]) -> List[PedidoAlunoOut]:
        return [PedidoAlunoOut(**p) for p in self.repo.pedidos_do_aluno(ctx["aluno"]["id"])]

    def pedido(self, ctx: Dict[str, Any], pedido_id: str) -> PedidoAlunoOut:
        from app.modules.ava.repository import uuid_valido

        linhas = self.repo.pedidos_do_aluno(ctx["aluno"]["id"], pedido_id) if uuid_valido(pedido_id) else []
        if not linhas:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Pedido não encontrado.")
        return PedidoAlunoOut(**linhas[0])

    def cancelar(self, ctx: Dict[str, Any], pedido_id: str) -> PedidoAlunoOut:
        p = self.pedido(ctx, pedido_id)
        if p.status != "aguardando_pagamento":
            raise HTTPException(status.HTTP_409_CONFLICT, detail="Só pedidos aguardando pagamento podem ser cancelados.")
        cobranca = CobrancaService(self.fin_repo)
        if p.pagamento_id and p.pagamento_status in ("pendente", "vencido"):
            cobranca.cancelar_pagamento(p.pagamento_id, ctx["user"])
        self._cancelar_pedido(p.id, "Cancelado pelo aluno")
        return self.pedido(ctx, pedido_id)
