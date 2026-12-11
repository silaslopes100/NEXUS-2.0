"""Camada de serviço (regras de negócio) do módulo `polos_escolas`."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status

from app.core.documentos import (  # noqa: F401 (cpf_valido/normalizar_cpf reexportados para ead_vendas)
    DocumentoInternacional,
    cpf_valido,
    normalizar_cpf,
)
from app.core.email import send_student_invite_email
from app.core.endereco import MSG_SO_LICENCA, no_brasil
from app.core.security import generate_secure_token, hash_password, hash_token, verify_password
from app.modules.auth.roles import nomes_equivalentes, perfil_canonico
from app.modules.notificacoes import notificar
from app.modules.polos_escolas import dashboard as dash
from app.modules.polos_escolas import licencas as lic
from app.modules.polos_escolas.repository import (
    PolosEscolasRepositoryInterface,
    get_polos_escolas_repository,
)
from app.modules.polos_escolas.schemas import (
    DadosFiscaisSchema,
    AlertaListResponse,
    AulaEscolaListResponse,
    AulaEscolaResponse,
    AlunoCreateRequest,
    AlunoVincularUsuarioRequest,
    AlunoDesistenteListResponse,
    AlunoDesistenteResponse,
    AlunoDrilldownEscolaListResponse,
    AlunoDrilldownEscolaResponse,
    AlunoPoloListResponse,
    AlunoPoloResponse,
    AlunoUpdateRequest,
    AnexoAulaResponse,
    AtaResponse,
    BoletoListResponse,
    BoletoResponse,
    CalendarioEadCreateRequest,
    CalendarioEadResponse,
    ChamadaAlunoResponse,
    ChamadaResponse,
    CompraLicencaListResponse,
    CompraLicencaResponse,
    DashboardDrilldownResponse,
    DashboardEscolaKpisResponse,
    DashboardFunilResponse,
    DashboardPoloKpisResponse,
    DashboardTreemapResponse,
    DonutResponse,
    EnderecoSchema,
    EscolaCreateRequest,
    EscolaListResponse,
    EscolaResponse,
    EscolaUpdateRequest,
    TurmaEscolaCreateRequest,
    TurmaEscolaListResponse,
    TurmaEscolaResponse,
    EvolucaoMesItem,
    EvolucaoResponse,
    FeedPostCreateRequest,
    FeedPostResponse,
    LembreteCreateRequest,
    LembreteResponse,
    LicencaCompraRequest,
    LicencaDevolverAlunoRequest,
    LicencaDevolverEscolaRequest,
    LicencaDistribuirRequest,
    LicencaReclassificarRequest,
    LicencaVenderRequest,
    LicencaDistribuirAlunosRequest,
    LicencaDistribuirAlunosResponse,
    LicencaLiberarRequest,
    EstoqueDisciplinaItem,
    EstoqueDisciplinaResponse,
    LicencaAlunoAtivaResponse,
    MessageResponse,
    MigracaoModalidadeRequest,
    MovimentacaoLicencaResponse,
    MovimentacaoListResponse,
    NotaCreateRequest,
    PerfilSenhaUpdateRequest,
    PerfilUpdateRequest,
    PerfilUsuarioResponse,
    PoloCreateRequest,
    PoloListResponse,
    PoloResponse,
    PoloUpdateRequest,
    ProfessorCardResponse,
    ProfessorCreateRequest,
    ProfessorDashboardResponse,
    ProfessorListItemResponse,
    ProfessorListResponse,
    ProfessorUpdateRequest,
    RelatorioDrilldownResponse,
    RequisicaoListResponse,
    RequisicaoResponse,
    ResumoOperacionalEscolaResponse,
    ResumoOperacionalPoloResponse,
    TopAlunoResponse,
    TreinamentoInscricaoResponse,
    TreinamentoResponse,
    TrocaPoloRequest,
    UsuarioVinculavelListResponse,
    UsuarioVinculavelResponse,
)

_PERFIS_FEED_AUTORIZADOS = {"professor", "polo", "escola", "admin", "diretor"}
_DIAS_CHURN = 365


def _criar_pedido_livros_liberados(polo_id: str, itens: List[Dict[str, Any]], actor_id: Optional[str], email: str) -> str:
    """Liberação do Admin com livros: pedido "kit" de R$ 0,00 já pago, direto para Pendentes de envio.

    As licenças já foram creditadas pela liberação; este pedido só alimenta a logística.
    """
    from datetime import datetime, timezone

    from app.modules.financeiro.repository import get_financeiro_repository

    repo = get_financeiro_repository()
    destino = repo.get_endereco_polo(polo_id) or {}
    nomes = {}
    from app.modules.polos_escolas.repository import get_polos_escolas_repository

    polos_repo = get_polos_escolas_repository()
    for item in itens:
        nomes[item["disciplina_id"]] = polos_repo.get_disciplina_nome(item["disciplina_id"]) or "Disciplina"
    agora = datetime.now(timezone.utc)
    pedido_id = repo.create_pedido(
        {
            "tipo": "kit", "polo_id": polo_id, "solicitante_id": actor_id, "status": "pago_aguardando_envio",
            "valor_bruto": 0, "desconto": 0, "valor_total": 0, "pago_em": agora,
            "observacao": f"Enviada pelo Admin: {email} (liberação sem cobrança - envio dos livros)",
            **{f"entrega_{c}": destino.get(c) for c in ("nome", "cep", "logradouro", "numero", "complemento",
                                                         "bairro", "cidade", "uf")},
        },
        [{"disciplina_id": i["disciplina_id"], "descricao": f"Livro - {nomes[i['disciplina_id']]}",
          "quantidade": int(i["quantidade"]), "valor_unitario": 0, "valor_total": 0} for i in itens],
        actor_id,
    )
    return (repo.get_pedido(pedido_id) or {}).get("numero") or pedido_id



def _doc_de(usuario: Optional[Dict[str, Any]]) -> Optional[DocumentoInternacional]:
    """Documento internacional gravado no usuário (None se não houver)."""
    if not usuario or not usuario.get("doc_internacional_numero"):
        return None
    return DocumentoInternacional.model_construct(
        doc_internacional_tipo=usuario.get("doc_internacional_tipo"),
        doc_internacional_numero=usuario.get("doc_internacional_numero"),
        doc_internacional_pais=usuario.get("doc_internacional_pais"),
    )

class PolosEscolasService:
    def __init__(self, repo: Optional[PolosEscolasRepositoryInterface] = None) -> None:
        self._repo = repo

    @property
    def repo(self) -> PolosEscolasRepositoryInterface:
        return self._repo or get_polos_escolas_repository()

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _perfil_id_do_papel(self, nome: str) -> Optional[str]:
        """Busca o perfil pelo nome informado ou por seus equivalentes."""
        for candidato in nomes_equivalentes(nome):
            perfil_id = self.repo.get_perfil_id_by_nome(candidato)
            if perfil_id:
                return perfil_id
        return None

    def _endereco_from(self, data: Dict[str, Any]) -> EnderecoSchema:
        return EnderecoSchema(
            logradouro=data.get("logradouro", "") or "",
            numero=data.get("numero", "") or "",
            complemento=data.get("complemento", "") or "",
            bairro=data.get("bairro", "") or "",
            cidade=data.get("cidade", "") or "",
            estado=data.get("estado") or data.get("uf") or "",
            cep=data.get("cep", "") or "",
            pais=data.get("pais") or "BR",
        )

    def _build_polo_response(self, polo: Dict[str, Any], usuarios_por_id: Optional[Dict[str, Dict[str, Any]]] = None) -> PoloResponse:
        coordenador = None
        coord_id = polo.get("coordenador_usuario_id")
        if coord_id:
            usuarios_por_id = usuarios_por_id or {}
            coordenador = usuarios_por_id.get(str(coord_id))
            if coordenador is None:
                # get_polo (sem mapa em lote) carrega o coordenador sob demanda
                coordenador = self.repo.get_usuario_by_id(str(coord_id))

        return PoloResponse(
            id=str(polo["id"]),
            nome=polo["nome"],
            endereco=self._endereco_from(polo),
            status=polo.get("status", "ativo"),
            coordenador_id=str(coord_id) if coord_id else None,
            coordenador_nome=coordenador.get("nome") if coordenador else None,
            coordenador_cpf=coordenador.get("cpf") if coordenador else None,
            coordenador_doc=_doc_de(coordenador),
            coordenador_email=coordenador.get("email") if coordenador else None,
            dados_fiscais=DadosFiscaisSchema.model_construct(
                documento_fiscal=polo.get("documento_fiscal"),
                razao_social=polo.get("razao_social"),
                email_financeiro=polo.get("email_financeiro"),
                telefone_financeiro=polo.get("telefone_financeiro"),
            ),
            criado_em=polo.get("criado_em"),
            atualizado_em=polo.get("atualizado_em"),
        )

    def _build_escola_response(self, escola: Dict[str, Any], usuarios_por_id: Optional[Dict[str, Dict[str, Any]]] = None) -> EscolaResponse:
        secretario = None
        sec_id = escola.get("secretario_usuario_id")
        if sec_id:
            usuarios_por_id = usuarios_por_id or {}
            secretario = usuarios_por_id.get(str(sec_id))

        secretario_nome = escola.get("secretario_nome") or (secretario.get("nome") if secretario else None)
        secretario_email = escola.get("secretario_email") or (secretario.get("email") if secretario else None)
        secretario_cpf = escola.get("secretario_cpf") or (secretario.get("cpf") if secretario else None)

        return EscolaResponse(
            id=str(escola["id"]),
            polo_id=str(escola["polo_id"]) if escola.get("polo_id") else None,
            polo_nome=escola.get("polo_nome"),
            nome=escola["nome"],
            endereco=self._endereco_from(escola),
            status=escola.get("status", "ativo"),
            secretario_id=str(sec_id) if sec_id else None,
            secretario_nome=secretario_nome,
            secretario_cpf=secretario_cpf,
            secretario_doc=_doc_de({
                "doc_internacional_tipo": escola.get("secretario_doc_tipo"),
                "doc_internacional_numero": escola.get("secretario_doc_numero"),
                "doc_internacional_pais": escola.get("secretario_doc_pais"),
            } if escola.get("secretario_doc_numero") else secretario),
            secretario_email=secretario_email,
            total_turmas=int(escola.get("total_turmas") or 0),
            criado_em=escola.get("criado_em"),
            atualizado_em=escola.get("atualizado_em"),
        )

    def _load_usuarios_by_ids(self, usuario_ids: List[str]) -> Dict[str, Dict[str, Any]]:
        ids = [str(uid) for uid in usuario_ids if uid]
        if not ids:
            return {}
        return self.repo.get_usuarios_by_ids(ids)

    def _validar_email_cpf_unicos(self, email: str, cpf: Optional[str]) -> None:
        if self.repo.get_usuario_by_email(email):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=f"O e-mail '{email}' já está em uso")
        # Documento internacional repetido: barrado pelo índice único do banco (409, ver main.py).
        if cpf and self.repo.get_usuario_by_cpf(cpf):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="O CPF informado já está cadastrado")

    # ------------------------------------------------------------------
    # 1. Polos (RN-01)
    # ------------------------------------------------------------------

    def create_polo(self, dados: PoloCreateRequest, actor_id: Optional[str], ip: Optional[str]) -> PoloResponse:
        with self.repo.transacao_criacao_polo() as repo:
            return PolosEscolasService(repo)._create_polo_na_transacao(dados, actor_id, ip)

    def _create_polo_na_transacao(self, dados: PoloCreateRequest, actor_id: Optional[str], ip: Optional[str]) -> PoloResponse:
        perfil_id = self._perfil_id_do_papel("coordenador_polo")
        if not perfil_id:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Perfil 'coordenador_polo' não configurado")

        endereco = dados.endereco or EnderecoSchema()
        polo_id = self.repo.create_polo({"nome": dados.nome, **endereco.model_dump()})
        if dados.dados_fiscais:
            self.repo.update_polo(polo_id, dados.dados_fiscais.model_dump())

        coordenador_id: Optional[str] = None

        if dados.coordenador_usuario_id:
            # Vincula usuário existente; promove ao perfil coordenador_polo se necessário
            coord = self.repo.get_usuario_para_vinculo(dados.coordenador_usuario_id)
            if not coord:
                raise HTTPException(
                    status.HTTP_404_NOT_FOUND,
                    detail="Usuário coordenador informado não encontrado",
                )
            # Bloqueia apenas se o usuário já for COORDENADOR de outro polo.
            # (Ter polo_id comum — aluno, professor — não impede a promoção.)
            perfis_coordenador = {
                str(perfil)
                for nome in nomes_equivalentes("coordenador_polo")
                if (perfil := self.repo.get_perfil_id_by_nome(nome))
            }
            ja_eh_coordenador = str(coord.get("perfil_id") or "") in perfis_coordenador
            if ja_eh_coordenador and coord.get("polo_id") and str(coord["polo_id"]) != str(polo_id):
                raise HTTPException(
                    status.HTTP_400_BAD_REQUEST,
                    detail="Usuário já é coordenador de outro polo",
                )
            # Promove ao perfil coordenador_polo se ainda não tiver
            if str(coord.get("perfil_id") or "") != str(perfil_id):
                self.repo.update_usuario(str(coord["id"]), {"perfil_id": perfil_id})
            # Vincula o usuário ao polo
            self.repo.update_usuario(str(coord["id"]), {"polo_id": polo_id})
            self.repo.update_polo(polo_id, {"coordenador_usuario_id": str(coord["id"])})
            coordenador_id = str(coord["id"])
        else:
            # Cria novo usuário coordenador a partir dos campos manuais
            self._validar_email_cpf_unicos(dados.coordenador_email, dados.coordenador_cpf)
            coordenador_id = self.repo.create_usuario(
                {
                    "nome": dados.coordenador_nome,
                    "email": dados.coordenador_email,
                    "cpf": dados.coordenador_cpf,
                    **(dados.coordenador_doc.campos_doc() if dados.coordenador_doc else {}),
                    "senha_hash": hash_password(dados.coordenador_senha),
                    "senha_algoritmo": "argon2id",
                    "perfil_id": perfil_id,
                    "polo_id": polo_id,
                }
            )
            self.repo.update_polo(polo_id, {"coordenador_usuario_id": coordenador_id})

        self.repo.record_audit_log(
            usuario_id=actor_id,
            acao="polo_criado",
            entidade="polos",
            entidade_id=polo_id,
            dados_depois={"nome": dados.nome, "coordenador_id": coordenador_id},
            ip=ip,
        )
        return self.get_polo(polo_id)

    def update_polo(
        self, polo_id: str, dados: PoloUpdateRequest, actor_id: Optional[str], ip: Optional[str]
    ) -> PoloResponse:
        polo = self.repo.get_polo(polo_id)
        if not polo:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Polo não encontrado")

        update_dict: Dict[str, Any] = {}
        if dados.nome is not None:
            update_dict["nome"] = dados.nome
        if dados.endereco is not None:
            update_dict.update(dados.endereco.model_dump())
        if dados.status is not None:
            update_dict["status"] = dados.status
        if dados.dados_fiscais is not None:
            update_dict.update(dados.dados_fiscais.model_dump())

        # NOVO: trocar/vincular usuário coordenador
        if dados.coordenador_usuario_id:
            novo_coord = self.repo.get_usuario_by_id(dados.coordenador_usuario_id)
            if not novo_coord:
                raise HTTPException(
                    status.HTTP_404_NOT_FOUND,
                    detail="Usuário coordenador informado não encontrado",
                )
            update_dict["coordenador_usuario_id"] = dados.coordenador_usuario_id
            # Promove ao perfil coordenador_polo se necessário
            perfil_id = self._perfil_id_do_papel("coordenador_polo")
            if perfil_id and novo_coord.get("perfil_id") != perfil_id:
                self.repo.update_usuario(str(novo_coord["id"]), {"perfil_id": perfil_id})

        if update_dict:
            self.repo.update_polo(polo_id, update_dict)

        # Sincroniza dados do coordenador (atual ou novo)
        coord_id = update_dict.get("coordenador_usuario_id") or polo.get("coordenador_usuario_id")
        if coord_id:
            coord_update: Dict[str, Any] = {}
            if dados.coordenador_nome is not None:
                coord_update["nome"] = dados.coordenador_nome
            if dados.coordenador_cpf is not None:
                coord_update["cpf"] = normalizar_cpf(dados.coordenador_cpf) or None
            if dados.coordenador_doc is not None:
                coord_update.update(dados.coordenador_doc.campos_doc())
            if dados.coordenador_email is not None:
                coord_update["email"] = dados.coordenador_email
            if dados.coordenador_senha:
                coord_update["senha_hash"] = hash_password(dados.coordenador_senha)
                coord_update["senha_algoritmo"] = "argon2id"

            # Se vinculou um novo usuário, garante que o polo_id dele fique apontando para este Polo
            if dados.coordenador_usuario_id:
                coord_update["polo_id"] = polo_id

            if coord_update:
                self.repo.update_usuario(str(coord_id), coord_update)

        self.repo.record_audit_log(
            usuario_id=actor_id,
            acao="polo_atualizado",
            entidade="polos",
            entidade_id=polo_id,
            dados_antes=polo,
            dados_depois=update_dict,
            ip=ip,
        )
        return self.get_polo(polo_id)

    def delete_polo(self, polo_id: str, actor_id: Optional[str], ip: Optional[str]) -> MessageResponse:
        polo = self.repo.get_polo(polo_id)
        if not polo:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Polo não encontrado")
        self.repo.update_polo(polo_id, {"status": "inativo"})
        coord_id = polo.get("coordenador_usuario_id")
        if coord_id:
            self.repo.update_usuario(str(coord_id), {"status": "inativo"})
        self.repo.record_audit_log(
            usuario_id=actor_id, acao="polo_desativado", entidade="polos", entidade_id=polo_id, ip=ip
        )
        return MessageResponse(message="Polo desativado com sucesso")

    def get_polo(self, polo_id: str) -> PoloResponse:
        polo = self.repo.get_polo(polo_id)
        if not polo:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Polo não encontrado")
        return self._build_polo_response(polo)

    def list_polos(
        self, limit: int = 50, offset: int = 0, search: Optional[str] = None, polo_id: Optional[str] = None
    ) -> PoloListResponse:
        total, items = self.repo.list_polos(limit=limit, offset=offset, search=search, polo_id=polo_id)
        usuario_ids = [str(p.get("coordenador_usuario_id")) for p in items if p.get("coordenador_usuario_id")]
        usuarios_por_id = self._load_usuarios_by_ids(usuario_ids)
        return PoloListResponse(
            total=total,
            items=[self._build_polo_response(p, usuarios_por_id=usuarios_por_id) for p in items],
            limit=limit,
            offset=offset,
        )

    # ------------------------------------------------------------------
    # 2. Escolas (RN-01)
    # ------------------------------------------------------------------

    def create_escola(
        self, polo_id: str, dados: EscolaCreateRequest, actor_id: Optional[str], ip: Optional[str]
    ) -> EscolaResponse:
        with self.repo.transacao_criacao_escola() as repo:
            return PolosEscolasService(repo)._create_escola_na_transacao(polo_id, dados, actor_id, ip)

    def _create_escola_na_transacao(
        self, polo_id: str, dados: EscolaCreateRequest, actor_id: Optional[str], ip: Optional[str]
    ) -> EscolaResponse:
        if not self.repo.get_polo(polo_id):
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Polo não encontrado")

        perfil_id = self._perfil_id_do_papel("secretario_escola")
        if not perfil_id:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Perfil 'secretario_escola' não configurado")

        if dados.secretario_usuario_id:
            secretario = self.repo.get_usuario_para_vinculo(dados.secretario_usuario_id)
            if not secretario:
                raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Usuário secretário informado não encontrado")
            perfis_escola = {
                str(perfil)
                for nome in nomes_equivalentes("secretario_escola")
                if (perfil := self.repo.get_perfil_id_by_nome(nome))
            }
            if str(secretario.get("perfil_id") or "") not in perfis_escola:
                raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Usuário não possui perfil de escola")
            if secretario.get("status") != "ativo":
                raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Usuário secretário está inativo")
            if secretario.get("escola_id"):
                raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Usuário já está vinculado a uma escola")
            if secretario.get("polo_id") and str(secretario["polo_id"]) != str(polo_id):
                raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Usuário está vinculado a outro polo")
        else:
            if not dados.secretario_nome or not dados.secretario_email or not dados.secretario_senha:
                raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Dados do secretário incompletos")
            self._validar_email_cpf_unicos(dados.secretario_email, dados.secretario_cpf)

        endereco = dados.endereco or EnderecoSchema()
        escola_id = self.repo.create_escola({"polo_id": polo_id, "nome": dados.nome, **endereco.model_dump()})

        if dados.secretario_usuario_id:
            secretario_id = dados.secretario_usuario_id
            self.repo.update_usuario(secretario_id, {"polo_id": polo_id, "escola_id": escola_id})
        else:
            if not dados.secretario_senha:
                raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Dados do secretário incompletos")
            secretario_id = self.repo.create_usuario(
                {
                    "nome": dados.secretario_nome,
                    "email": dados.secretario_email,
                    "cpf": dados.secretario_cpf,
                    **(dados.secretario_doc.campos_doc() if dados.secretario_doc else {}),
                    "senha_hash": hash_password(dados.secretario_senha),
                    "senha_algoritmo": "argon2id",
                    "perfil_id": perfil_id,
                    "polo_id": polo_id,
                    "escola_id": escola_id,
                }
            )

        self.repo.record_audit_log(
            usuario_id=actor_id,
            acao="escola_criada",
            entidade="escolas",
            entidade_id=escola_id,
            dados_depois={"nome": dados.nome, "polo_id": polo_id, "secretario_id": secretario_id},
            ip=ip,
        )
        return self.get_escola(escola_id)

    def update_escola(
        self, escola_id: str, dados: EscolaUpdateRequest, actor_id: Optional[str], ip: Optional[str]
    ) -> EscolaResponse:
        escola = self.repo.get_escola(escola_id)
        if not escola:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Escola não encontrada")

        update_dict: Dict[str, Any] = {}
        if dados.nome is not None:
            update_dict["nome"] = dados.nome
        if dados.endereco is not None:
            update_dict.update(dados.endereco.model_dump())
        if dados.status is not None:
            update_dict["status"] = dados.status

        # NOVO: mover escola para outro polo
        if dados.polo_id is not None:
            if not self.repo.get_polo(dados.polo_id):
                raise HTTPException(
                    status.HTTP_404_NOT_FOUND,
                    detail="Polo informado não encontrado",
                )
            update_dict["polo_id"] = dados.polo_id

        # Vincular/trocar secretário: o vínculo vive apenas em usuarios.escola_id
        novo_sec_id = dados.secretario_usuario_id
        if novo_sec_id:
            novo_sec = self.repo.get_usuario_by_id(novo_sec_id)
            if not novo_sec:
                raise HTTPException(
                    status.HTTP_404_NOT_FOUND,
                    detail="Usuário secretário informado não encontrado",
                )

        if update_dict:
            self.repo.update_escola(escola_id, update_dict)

        antigo_sec_id = escola.get("secretario_usuario_id")
        if novo_sec_id and antigo_sec_id and str(antigo_sec_id) != str(novo_sec_id):
            self.repo.update_usuario(str(antigo_sec_id), {"escola_id": None})

        # Sincroniza dados do secretário (atual ou novo)
        sec_id = novo_sec_id or antigo_sec_id
        if sec_id:
            sec_update: Dict[str, Any] = {}
            if dados.secretario_nome is not None:
                sec_update["nome"] = dados.secretario_nome
            if dados.secretario_cpf is not None:
                sec_update["cpf"] = normalizar_cpf(dados.secretario_cpf) or None
            if dados.secretario_doc is not None:
                sec_update.update(dados.secretario_doc.campos_doc())
            if dados.secretario_email is not None:
                sec_update["email"] = dados.secretario_email
            if dados.secretario_senha:
                sec_update["senha_hash"] = hash_password(dados.secretario_senha)
                sec_update["senha_algoritmo"] = "argon2id"

            if novo_sec_id:
                sec_update["escola_id"] = escola_id
            if novo_sec_id or "polo_id" in update_dict:
                sec_update["polo_id"] = update_dict.get("polo_id") or escola.get("polo_id")

            if sec_update:
                self.repo.update_usuario(str(sec_id), sec_update)

        if novo_sec_id:
            update_dict["secretario_usuario_id"] = novo_sec_id

        self.repo.record_audit_log(
            usuario_id=actor_id,
            acao="escola_atualizada",
            entidade="escolas",
            entidade_id=escola_id,
            dados_antes=escola,
            dados_depois=update_dict,
            ip=ip,
        )
        return self.get_escola(escola_id)

    def get_escola(self, escola_id: str) -> EscolaResponse:
        escola = self.repo.get_escola(escola_id)
        if not escola:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Escola não encontrada")
        return self._build_escola_response(escola)

    def list_escolas(
        self,
        polo_id: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
        q: Optional[str] = None,
        status_filter: Optional[str] = None,
        sem_polo: bool = False,
    ) -> EscolaListResponse:
        total, items = self.repo.list_escolas(
            polo_id=polo_id,
            limit=limit,
            offset=offset,
            q=q,
            status_filter=status_filter,
            sem_polo=sem_polo,
        )
        return EscolaListResponse(
            total=total,
            items=[self._build_escola_response(e) for e in items],
            limit=limit,
            offset=offset,
        )

    # ------------------------------------------------------------------
    # 3. Vincular Usuários (NOVO)
    # ------------------------------------------------------------------

    def list_usuarios_vinculaveis(
        self,
        perfil_nome: Optional[str] = None,
        q: Optional[str] = None,
        polo_id: Optional[str] = None,
        escola_id: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
        incluir_sem_polo: bool = False,
    ) -> UsuarioVinculavelListResponse:
        total, items = self.repo.list_usuarios_por_perfil(
            perfil_nome=perfil_nome,
            q=q,
            polo_id=polo_id,
            escola_id=escola_id,
            limit=limit,
            offset=offset,
            incluir_sem_polo=incluir_sem_polo,
        )
        return UsuarioVinculavelListResponse(
            total=total,
            items=[
                UsuarioVinculavelResponse(
                    id=str(u["id"]),
                    nome=u.get("nome", ""),
                    sobrenome=u.get("sobrenome", ""),
                    email=u.get("email"),
                    cpf=u.get("cpf"),
                    perfil_nome=u.get("perfil_nome"),
                    polo_id=str(u["polo_id"]) if u.get("polo_id") else None,
                    escola_id=str(u["escola_id"]) if u.get("escola_id") else None,
                    status=u.get("status"),
                )
                for u in items
            ],
            limit=limit,
            offset=offset,
        )

    # ------------------------------------------------------------------
    # 4. Dashboard do Polo (RN-03, RN-04)
    # ------------------------------------------------------------------

    def dashboard_kpis_polo(self, polo_id: str) -> DashboardPoloKpisResponse:
        self.get_polo(polo_id)
        return dash.calcular_kpis_polo(self.repo, polo_id)

    def dashboard_funil(self, polo_id: str) -> DashboardFunilResponse:
        self.get_polo(polo_id)
        return dash.calcular_funil(self.repo, polo_id)

    def dashboard_treemap(self, polo_id: str) -> DashboardTreemapResponse:
        self.get_polo(polo_id)
        return dash.calcular_treemap(self.repo, polo_id)

    def dashboard_drilldown(self, polo_id: str) -> DashboardDrilldownResponse:
        self.get_polo(polo_id)
        return dash.calcular_drilldown(self.repo, polo_id)

    def dashboard_alertas(self, polo_id: str) -> AlertaListResponse:
        self.get_polo(polo_id)
        itens = dash.calcular_alertas_polo(self.repo, polo_id)
        return AlertaListResponse(total=len(itens), items=itens)

    def resumo_operacional_polo(self, polo_id: str) -> ResumoOperacionalPoloResponse:
        """Contagens operacionais agregadas do Polo (tela de detalhe)."""
        self.get_polo(polo_id)
        return dash.calcular_resumo_operacional_polo(self.repo, polo_id)

    def relatorio_drilldown(self, polo_id: str) -> RelatorioDrilldownResponse:
        self.get_polo(polo_id)
        return dash.gerar_relatorio_drilldown(self.repo, polo_id)

    # ------------------------------------------------------------------
    # 5. Fluxo de Licenças (RN-02)
    # ------------------------------------------------------------------

    def _validar_disciplina(self, disciplina_id: Optional[str]) -> None:
        """Disciplina informada precisa existir (None = saldo "Sem disciplina")."""
        if disciplina_id and not self.repo.get_disciplina_nome(disciplina_id):
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Disciplina não encontrada")

    def estoque_por_disciplina(
        self, polo_id: Optional[str] = None, escola_id: Optional[str] = None
    ) -> EstoqueDisciplinaResponse:
        if escola_id:
            self.get_escola(escola_id)
        else:
            self.get_polo(polo_id)
        itens = [EstoqueDisciplinaItem(**{**i, "materia_id": str(i["materia_id"]) if i.get("materia_id") else None})
                 for i in self.repo.list_estoque_por_disciplina(polo_id=polo_id, escola_id=escola_id)]
        return EstoqueDisciplinaResponse(
            polo_id=None if escola_id else polo_id,
            escola_id=escola_id,
            total_disponivel=sum(i.quantidade_disponivel for i in itens),
            total_vendida=sum(i.quantidade_vendida for i in itens),
            items=itens,
        )

    def licencas_ativas_aluno(self, aluno_id: str) -> List[LicencaAlunoAtivaResponse]:
        def _txt(valor: Any) -> Optional[str]:
            return str(valor) if valor else None

        return [
            LicencaAlunoAtivaResponse(
                id=str(lic["id"]), aluno_id=str(lic["aluno_id"]), escola_id=_txt(lic.get("escola_id")),
                polo_id=_txt(lic.get("polo_id")), materia_id=_txt(lic.get("materia_id")),
                disciplina_nome=lic.get("disciplina_nome"), numero_licenca=lic.get("numero_licenca"),
                ativada_em=lic.get("ativada_em"),
            )
            for lic in self.repo.list_licencas_aluno_ativas(aluno_id)
        ]

    def distribuir_licencas_alunos(
        self, polo_id: str, dados: LicencaDistribuirAlunosRequest, actor_id: Optional[str], ip: Optional[str]
    ) -> LicencaDistribuirAlunosResponse:
        self.get_polo(polo_id)
        self._validar_disciplina(dados.disciplina_id)
        resultado = lic.distribuir_para_alunos(
            self.repo, polo_id, dados.disciplina_id, dados.turma_id, dados.aluno_ids, actor_id)
        self.repo.record_audit_log(
            usuario_id=actor_id,
            acao="licencas_distribuidas_alunos",
            entidade="licencas_alunos",
            entidade_id=dados.turma_id,
            dados_depois={"disciplina_id": dados.disciplina_id, "turma_id": dados.turma_id,
                          "distribuidas": resultado["distribuidas"], "ja_possuiam": resultado["ja_possuiam"]},
            ip=ip,
        )
        return LicencaDistribuirAlunosResponse(**resultado)

    def liberar_licencas_admin(
        self, polo_id: str, dados: LicencaLiberarRequest, actor_id: Optional[str], ip: Optional[str]
    ) -> MessageResponse:
        polo = self.get_polo(polo_id)
        if dados.enviar_livros and not no_brasil(polo.endereco.pais):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail=MSG_SO_LICENCA)
        for item in dados.itens:
            self._validar_disciplina(item.disciplina_id)
        admin = self.repo.get_usuario_by_id(actor_id) if actor_id else None
        email = (admin or {}).get("email") or "admin"
        itens = [i.model_dump() for i in dados.itens]
        movimentos = lic.liberar_pelo_admin(self.repo, polo_id, itens, actor_id, email, dados.observacao)
        pedido_numero = None
        if dados.enviar_livros:
            pedido_numero = _criar_pedido_livros_liberados(polo_id, itens, actor_id, email)
        total = sum(i["quantidade"] for i in itens)
        self.repo.record_audit_log(
            usuario_id=actor_id,
            acao="licencas_liberadas_admin",
            entidade="licencas_movimentacoes",
            entidade_id=movimentos[0] if movimentos else None,
            dados_depois={"polo_id": polo_id, "itens": itens, "enviada_por": f"Enviada pelo Admin: {email}",
                          "pedido_livros": pedido_numero},
            ip=ip,
        )
        extra = f" Pedido de envio dos livros: {pedido_numero}." if pedido_numero else ""
        notificar(titulo=f"{total} licença(s) liberada(s) pelo Admin", mensagem=extra.strip() or None,
                  link="/polo/licencas", destino_polo_id=str(polo_id), evento="licencas_movimentadas")
        return MessageResponse(message=f"{total} licença(s) liberada(s) ao Polo.{extra}")

    def checar_escopo_licenca(self, licenca_id: str, user: Any) -> Dict[str, Any]:
        """Admin vê todas; Polo só as do seu Polo; Escola só as da sua Escola."""
        from app.modules.auth.roles import perfil_do_usuario

        licenca = self.repo.get_licenca_aluno(licenca_id)
        if not licenca:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Licença não encontrada")
        perfil = perfil_do_usuario(user)
        if perfil == "polo" and str(licenca.get("polo_id")) != str(user.polo_id):
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Licença não encontrada")
        if perfil == "escola" and str(licenca.get("escola_id")) != str(user.escola_id):
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Licença não encontrada")
        return licenca

    def alunos_turma_para_licenca(self, polo_id: str, turma_id: str, disciplina_id: str) -> Dict[str, Any]:
        turma = self.repo.get_turma(turma_id)
        if not turma or str(turma.get("polo_id")) != str(polo_id):
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Turma não encontrada neste Polo")
        alunos = []
        for a in self.repo.list_alunos_da_turma(turma_id):
            ativa = self.repo.get_licenca_aluno_ativa(a["aluno_id"], materia_id=disciplina_id)
            alunos.append({**{k: (str(v) if k.endswith("_id") and v else v) for k, v in a.items()},
                           "possui_licenca": bool(ativa),
                           "numero_licenca": (ativa or {}).get("numero_licenca")})
        saldo = self.repo.get_estoque(polo_id=polo_id, materia_id=disciplina_id)["quantidade_disponivel"]
        return {"turma": {k: (str(v) if v is not None else None) for k, v in turma.items()},
                "saldo_disponivel": int(saldo), "alunos": alunos}

    def cartoes_acesso_pdf(self, licenca_ids: List[str], user: Any) -> bytes:
        from app.modules.polos_escolas.cartoes import gerar_cartoes_acesso

        cartoes = []
        for licenca_id in dict.fromkeys(licenca_ids):
            lic = self.checar_escopo_licenca(licenca_id, user)
            if lic.get("status") != "ativa" or not lic.get("numero_licenca"):
                continue
            usuario = self.repo.get_aluno_usuario(str(lic["aluno_id"])) or {}
            cartoes.append({
                "aluno_nome": " ".join(p for p in [usuario.get("nome"), usuario.get("sobrenome")] if p) or "Aluno",
                "disciplina_nome": self.repo.get_disciplina_nome(str(lic["materia_id"])) if lic.get("materia_id") else "Licença",
                "numero_licenca": lic["numero_licenca"],
            })
        if not cartoes:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Nenhuma licença ativa para gerar cartões")
        return gerar_cartoes_acesso(cartoes)

    def regerar_numero_licenca(self, licenca_id: str, actor_id: Optional[str], ip: Optional[str]) -> Dict[str, str]:
        licenca = self.repo.get_licenca_aluno(licenca_id)
        if not licenca or licenca.get("status") != "ativa":
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Licença ativa não encontrada")
        numero = self.repo.regerar_numero_licenca(licenca_id)
        self.repo.record_audit_log(usuario_id=actor_id, acao="licenca_numero_regerado", entidade="licencas_alunos",
                                   entidade_id=licenca_id, dados_depois={"aluno_id": str(licenca["aluno_id"])}, ip=ip)
        return {"licenca_id": str(licenca_id), "numero_licenca": numero}

    def reclassificar_licencas(
        self, polo_id: str, dados: LicencaReclassificarRequest, actor_id: Optional[str], ip: Optional[str]
    ) -> MessageResponse:
        self.get_polo(polo_id)
        self._validar_disciplina(dados.de_disciplina_id)
        self._validar_disciplina(dados.para_disciplina_id)
        mov_id = lic.reclassificar_saldo_polo(self.repo, polo_id, dados, actor_id)
        self.repo.record_audit_log(
            usuario_id=actor_id,
            acao="licencas_reclassificadas",
            entidade="licencas_movimentacoes",
            entidade_id=mov_id,
            dados_depois=dados.model_dump(),
            ip=ip,
        )
        return MessageResponse(message=f"{dados.quantidade} licenças reclassificadas")

    def comprar_licencas(
        self, polo_id: str, dados: LicencaCompraRequest, actor_id: Optional[str], ip: Optional[str]
    ) -> MessageResponse:
        self.get_polo(polo_id)
        self._validar_disciplina(dados.disciplina_id)
        resultado = lic.comprar_licencas(self.repo, polo_id, dados, actor_id)
        self.repo.record_audit_log(
            usuario_id=actor_id,
            acao="licencas_compradas",
            entidade="pedidos",
            entidade_id=resultado["compra_id"],
            dados_depois={"quantidade": dados.quantidade, "fornecedor": dados.fornecedor},
            ip=ip,
        )
        return MessageResponse(message=f"{dados.quantidade} licenças adquiridas com sucesso")

    def distribuir_licencas(
        self, polo_id: str, dados: LicencaDistribuirRequest, actor_id: Optional[str], ip: Optional[str]
    ) -> MessageResponse:
        self.get_polo(polo_id)
        if not self.repo.get_escola(dados.escola_id):
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Escola não encontrada")
        self._validar_disciplina(dados.disciplina_id)
        mov_id = lic.distribuir_para_escola(self.repo, polo_id, dados, actor_id)
        self.repo.record_audit_log(
            usuario_id=actor_id,
            acao="licencas_distribuidas",
            entidade="licencas_movimentacoes",
            entidade_id=mov_id,
            dados_depois={"escola_id": dados.escola_id, "quantidade": dados.quantidade,
                          "disciplina_id": dados.disciplina_id},
            ip=ip,
        )
        notificar(titulo=f"{dados.quantidade} licença(s) recebida(s) do Polo",
                  mensagem=self.repo.get_disciplina_nome(dados.disciplina_id), link="/escola/licencas",
                  destino_escola_id=str(dados.escola_id), evento="licencas_movimentadas")
        return MessageResponse(message=f"{dados.quantidade} licenças distribuídas para a escola")

    def vender_licencas(
        self, escola_id: str, dados: LicencaVenderRequest, actor_id: Optional[str], ip: Optional[str]
    ) -> MessageResponse:
        escola = self.repo.get_escola(escola_id)
        if not escola:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Escola não encontrada")
        self._validar_disciplina(dados.disciplina_id)
        mov_id = lic.vender_para_aluno(self.repo, escola_id, escola.get("polo_id"), dados, actor_id)
        self.repo.record_audit_log(
            usuario_id=actor_id,
            acao="licenca_vendida",
            entidade="licencas_movimentacoes",
            entidade_id=mov_id,
            dados_depois={"aluno_id": dados.aluno_id},
            ip=ip,
        )
        usuario = self.repo.get_aluno_usuario(str(dados.aluno_id)) or {}
        notificar(titulo="Nova licença liberada", mensagem=self.repo.get_disciplina_nome(dados.disciplina_id),
                  link="/aluno/disciplinas", destino_usuario_id=str(usuario["id"]) if usuario.get("id") else None,
                  evento="licencas_movimentadas")
        return MessageResponse(message="Licença vendida ao aluno com sucesso")

    def devolver_escola(
        self, escola_id: str, dados: LicencaDevolverEscolaRequest, actor_id: Optional[str], ip: Optional[str]
    ) -> MessageResponse:
        escola = self.repo.get_escola(escola_id)
        if not escola:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Escola não encontrada")
        self._validar_disciplina(dados.disciplina_id)
        mov_id = lic.devolver_de_escola_para_polo(self.repo, escola_id, escola["polo_id"], dados, actor_id)
        self.repo.record_audit_log(
            usuario_id=actor_id,
            acao="licencas_devolvidas_polo",
            entidade="licencas_movimentacoes",
            entidade_id=mov_id,
            dados_depois={"quantidade": dados.quantidade},
            ip=ip,
        )
        notificar(titulo=f"{dados.quantidade} licença(s) devolvida(s) por {escola.get('nome') or 'uma Escola'}",
                  mensagem=self.repo.get_disciplina_nome(dados.disciplina_id), link="/polo/licencas",
                  destino_polo_id=str(escola["polo_id"]), evento="licencas_movimentadas")
        return MessageResponse(message=f"{dados.quantidade} licenças devolvidas ao Polo")

    def devolver_aluno(
        self, aluno_id: str, actor_id: Optional[str], ip: Optional[str], licenca_id: Optional[str] = None
    ) -> MessageResponse:
        mov_id = lic.devolver_de_aluno_para_escola(self.repo, aluno_id, actor_id, licenca_id)
        self.repo.record_audit_log(
            usuario_id=actor_id,
            acao="licenca_devolvida_escola",
            entidade="licencas_movimentacoes",
            entidade_id=mov_id,
            dados_depois={"aluno_id": aluno_id},
            ip=ip,
        )
        return MessageResponse(message="Licença devolvida à escola com sucesso")

    def list_movimentacoes(self, polo_id: str, limit: int = 50, offset: int = 0) -> MovimentacaoListResponse:
        self.get_polo(polo_id)
        total, items = self.repo.list_movimentacoes(polo_id, limit=limit, offset=offset)
        return MovimentacaoListResponse(
            total=total,
            items=[MovimentacaoLicencaResponse(**{**m, "id": str(m["id"])}) for m in items],
            limit=limit,
            offset=offset,
        )

    def list_movimentacoes_escola(
        self, escola_id: str, limit: int = 50, offset: int = 0
    ) -> MovimentacaoListResponse:
        self.get_escola(escola_id)
        total, items = self.repo.list_movimentacoes_escola(
            escola_id, limit=limit, offset=offset
        )
        return MovimentacaoListResponse(
            total=total,
            items=[MovimentacaoLicencaResponse(**{**item, "id": str(item["id"])}) for item in items],
            limit=limit,
            offset=offset,
        )

    # ------------------------------------------------------------------
    # 6. Dashboard da Escola
    # ------------------------------------------------------------------

    def dashboard_kpis_escola(self, escola_id: str) -> DashboardEscolaKpisResponse:
        self.get_escola(escola_id)
        return dash.calcular_kpis_escola(self.repo, escola_id)

    def resumo_operacional_escola(self, escola_id: str) -> ResumoOperacionalEscolaResponse:
        """Contagens operacionais agregadas da Escola (drawer de detalhe)."""
        self.get_escola(escola_id)
        return dash.calcular_resumo_operacional_escola(self.repo, escola_id)

    def dashboard_donut(self, escola_id: str) -> DonutResponse:
        kpis = self.dashboard_kpis_escola(escola_id)
        return DonutResponse(vendidas=kpis.licencas_vendidas, nao_vendidas=kpis.licencas_nao_vendidas)

    def top_alunos_escola(self, escola_id: str, limit: int = 10) -> List[TopAlunoResponse]:
        self.get_escola(escola_id)
        itens = self.repo.top_alunos_escola(escola_id, limit=limit)
        return [
            TopAlunoResponse(
                aluno_id=str(i["aluno_id"]),
                nome=f"{i.get('nome', '')} {i.get('sobrenome', '')}".strip(),
                qtd_licencas=i["qtd_licencas"],
            )
            for i in itens
        ]

    def alunos_drilldown_escola(
        self, escola_id: str, limit: int = 50, offset: int = 0
    ) -> AlunoDrilldownEscolaListResponse:
        self.get_escola(escola_id)
        total, items = self.repo.list_alunos_licenciados_escola(escola_id, limit=limit, offset=offset)
        return AlunoDrilldownEscolaListResponse(
            total=total,
            items=[
                AlunoDrilldownEscolaResponse(
                    aluno_id=str(i["aluno_id"]),
                    nome=f"{i.get('nome', '')} {i.get('sobrenome', '')}".strip(),
                    qtd_licencas=1,
                    data_venda_ativacao=i.get("ativada_em"),
                    status=i["status"],
                )
                for i in items
            ],
            limit=limit,
            offset=offset,
        )

    def evolucao_escola(self, escola_id: str, meses: int = 12) -> EvolucaoResponse:
        self.get_escola(escola_id)
        itens = self.repo.evolucao_escola(escola_id, meses=meses)
        return EvolucaoResponse(
            escola_id=escola_id,
            items=[EvolucaoMesItem(ano=i["ano"], mes=i["mes"], vendidas=i["vendidas"], distribuidas=i["distribuidas"]) for i in itens],
        )

    def alertas_escola(self, escola_id: str) -> AlertaListResponse:
        self.get_escola(escola_id)
        itens = dash.calcular_alertas_escola(self.repo, escola_id)
        return AlertaListResponse(total=len(itens), items=itens)

    # ------------------------------------------------------------------
    # 7. Financeiro
    # ------------------------------------------------------------------

    def list_compras(
        self, polo_id: str, data_inicio: Optional[date], data_fim: Optional[date], limit: int, offset: int
    ) -> CompraLicencaListResponse:
        self.get_polo(polo_id)
        total, items = self.repo.list_compras(polo_id, data_inicio, data_fim, limit, offset)
        return CompraLicencaListResponse(
            total=total, items=[CompraLicencaResponse(**{**c, "id": str(c["id"])}) for c in items], limit=limit, offset=offset
        )

    def list_boletos(
        self, polo_id: str, data_inicio: Optional[date], data_fim: Optional[date], limit: int, offset: int
    ) -> BoletoListResponse:
        self.get_polo(polo_id)
        total, items = self.repo.list_boletos(polo_id, data_inicio, data_fim, limit, offset)
        return BoletoListResponse(
            total=total, items=[BoletoResponse(**{**b, "id": str(b["id"])}) for b in items], limit=limit, offset=offset
        )

    def get_boleto(self, polo_id: str, boleto_id: str) -> Dict[str, Any]:
        self.get_polo(polo_id)
        boleto = self.repo.get_boleto(boleto_id)
        if not boleto or str(boleto.get("polo_id")) != str(polo_id):
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Boleto não encontrado")
        return boleto

    # ------------------------------------------------------------------
    # 8. Alunos do Polo
    # ------------------------------------------------------------------

    def list_alunos_polo(
        self,
        polo_id: str,
        q: Optional[str],
        escola_id: Optional[str],
        status_filter: Optional[str],
        limit: int,
        offset: int,
    ) -> AlunoPoloListResponse:
        self.get_polo(polo_id)
        total, items = self.repo.list_alunos_polo(polo_id, q, escola_id, status_filter, limit, offset)
        out = []
        for a in items:
            if "presentes" in a:
                presentes, total_aulas = int(a["presentes"] or 0), int(a["total_aulas"] or 0)
            else:
                presentes, total_aulas = self.repo.contar_presencas_aluno(str(a["id"]))
            out.append(
                AlunoPoloResponse(
                    id=str(a["id"]),
                    usuario_id=str(a["usuario_id"]) if a.get("usuario_id") else None,
                    numero_matricula=a.get("numero_matricula"),
                    data_nascimento=a.get("data_nascimento"),
                    nome=a.get("nome", ""),
                    sobrenome=a.get("sobrenome", ""),
                    email=a.get("email"),
                    cpf=a.get("cpf"),
                    escola_id=str(a["escola_id"]) if a.get("escola_id") else None,
                    modalidade=a.get("modalidade", "polo"),
                    status=a.get("status", "ativo"),
                    quantidade_presencas=presentes,
                    percentual_presenca=round((presentes / total_aulas) * 100, 2) if total_aulas else 0.0,
                    criado_em=a.get("criado_em"),
                )
            )
        return AlunoPoloListResponse(total=total, items=out, limit=limit, offset=offset)

    def update_aluno(
        self, polo_id: str, aluno_id: str, dados: AlunoUpdateRequest, actor_id: Optional[str], ip: Optional[str]
    ) -> MessageResponse:
        aluno = self.repo.get_aluno_usuario(aluno_id)
        if not aluno or str(aluno.get("polo_id")) != str(polo_id):
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Aluno não encontrado neste Polo")
        update_dict = {k: v for k, v in dados.model_dump(exclude_unset=True).items() if v is not None}
        modalidade = update_dict.get("modalidade") or aluno.get("modalidade") or "polo"
        escola_destino = update_dict.get("escola_id", aluno.get("escola_id"))
        if modalidade == "ead" and update_dict.get("escola_id"):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Aluno EAD não pode ser vinculado a uma escola")
        if "escola_id" in update_dict:
            self._validar_escola_do_polo(update_dict["escola_id"], polo_id)
        if modalidade == "escola" and not escola_destino:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Modalidade 'escola' exige escola_id")
        if update_dict:
            self.repo.update_aluno(str(aluno["id"]), update_dict)
        self.repo.record_audit_log(
            usuario_id=actor_id,
            acao="aluno_atualizado",
            entidade="alunos",
            entidade_id=str(aluno["aluno_id"]),
            dados_antes=aluno,
            dados_depois=update_dict,
            ip=ip,
        )
        return MessageResponse(message="Aluno atualizado com sucesso")

    def registrar_nota(
        self, polo_id: str, aluno_id: str, dados: NotaCreateRequest, actor_id: Optional[str], ip: Optional[str]
    ) -> MessageResponse:
        aluno = self.repo.get_aluno_usuario(aluno_id)
        if not aluno or str(aluno.get("polo_id")) != str(polo_id):
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Aluno não encontrado neste Polo")
        nota_id = self.repo.registrar_nota(
            {
                "aluno_id": str(aluno["aluno_id"]),
                "materia_id": dados.materia_id,
                "valor": dados.valor,
                "descricao": dados.descricao,
                "lancado_por": actor_id,
            }
        )
        self.repo.record_audit_log(
            usuario_id=actor_id,
            acao="nota_registrada",
            entidade="notas",
            entidade_id=nota_id,
            dados_depois={"aluno_id": aluno_id, "valor": dados.valor},
            ip=ip,
        )
        return MessageResponse(message="Nota registrada com sucesso")

    def _validar_escola_do_polo(self, escola_id: Optional[str], polo_id: str) -> None:
        if not escola_id:
            return
        escola = self.repo.get_escola(str(escola_id))
        if not escola or str(escola.get("polo_id")) != str(polo_id):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="A escola informada não pertence a este Polo")

    def create_aluno(
        self, polo_id: str, dados: AlunoCreateRequest, actor_id: Optional[str], ip: Optional[str]
    ) -> AlunoPoloResponse:
        self.get_polo(polo_id)
        if dados.data_nascimento >= date.today():
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Data de nascimento inválida")
        if dados.modalidade == "ead" and dados.escola_id:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Aluno EAD não pode ser vinculado a uma escola")
        if dados.modalidade == "escola" and not dados.escola_id:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Modalidade 'escola' exige escola_id")
        self._validar_escola_do_polo(dados.escola_id, polo_id)

        cpf = dados.cpf  # já validado e normalizado pelo schema (ou None com documento internacional)
        self._validar_email_cpf_unicos(dados.email, cpf)
        perfil_id = self.repo.get_perfil_id_by_nome("aluno")
        if not perfil_id:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Perfil 'aluno' não configurado")

        aluno_id = self.repo.create_aluno(
            {
                "nome": dados.nome,
                "sobrenome": dados.sobrenome,
                "cpf": cpf,
                **dados.campos_doc(),
                "email": dados.email,
                "senha_hash": hash_password(str(uuid_token())),
                "senha_algoritmo": "argon2id",
                "perfil_id": perfil_id,
                "polo_id": polo_id,
                "escola_id": dados.escola_id,
                "modalidade": dados.modalidade,
                "data_nascimento": dados.data_nascimento,
            }
        )
        criado = self.repo.get_aluno_usuario(aluno_id) or {}
        usuario_id = str(criado["id"])
        matricula = criado.get("numero_matricula")

        raw_token = generate_secure_token(32)
        self.repo.create_password_reset(
            usuario_id,
            hash_token(raw_token),
            datetime.now(timezone.utc) + timedelta(hours=INVITE_TOKEN_EXPIRE_HOURS),
        )
        convite = send_student_invite_email(
            dados.email, dados.nome, matricula or "", raw_token, INVITE_TOKEN_EXPIRE_HOURS
        )

        self.repo.record_audit_log(
            usuario_id=actor_id,
            acao="aluno_cadastrado",
            entidade="alunos",
            entidade_id=aluno_id,
            dados_depois={"nome": dados.nome, "modalidade": dados.modalidade, "numero_matricula": matricula},
            ip=ip,
        )
        return AlunoPoloResponse(
            id=aluno_id,
            usuario_id=usuario_id,
            numero_matricula=matricula,
            data_nascimento=dados.data_nascimento,
            nome=dados.nome,
            sobrenome=dados.sobrenome or "",
            email=dados.email,
            cpf=cpf,
            escola_id=dados.escola_id,
            modalidade=dados.modalidade,
            status="ativo",
            quantidade_presencas=0,
            percentual_presenca=0.0,
            criado_em=criado.get("criado_em"),
            convite_enviado=convite,
        )

    def list_usuarios_aluno_disponiveis(
        self, polo_id: str, escola_id: Optional[str], somente_polo: bool,
        q: Optional[str], limit: int, offset: int,
    ) -> UsuarioVinculavelListResponse:
        self.get_polo(polo_id)
        self._validar_escola_do_polo(escola_id, polo_id)
        total, items = self.repo.list_usuarios_aluno_disponiveis(polo_id, escola_id, somente_polo, q, limit, offset)
        return UsuarioVinculavelListResponse(
            total=total, limit=limit, offset=offset,
            items=[UsuarioVinculavelResponse(
                id=str(u["id"]), nome=u.get("nome", ""), sobrenome=u.get("sobrenome", ""),
                email=u.get("email"), cpf=u.get("cpf"), perfil_nome=u.get("perfil_nome"),
                polo_id=str(u["polo_id"]) if u.get("polo_id") else None,
                escola_id=str(u["escola_id"]) if u.get("escola_id") else None, status=u.get("status"),
            ) for u in items],
        )

    def vincular_usuario_aluno(
        self, polo_id: str, dados: AlunoVincularUsuarioRequest, somente_polo: bool,
        actor_id: Optional[str], ip: Optional[str],
    ) -> AlunoPoloResponse:
        self.get_polo(polo_id)
        if dados.data_nascimento >= date.today():
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Data de nascimento inválida")
        if dados.modalidade == "ead" and dados.escola_id:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Aluno EAD não pode ser vinculado a uma escola")
        if dados.modalidade == "escola" and not dados.escola_id:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Modalidade 'escola' exige escola_id")
        self._validar_escola_do_polo(dados.escola_id, polo_id)
        with self.repo.transacao_criacao_escola() as repo:
            usuario = repo.get_usuario_para_vinculo(dados.usuario_id)
            if not usuario:
                raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Usuário não encontrado")
            perfil = repo.get_perfil_id_by_nome("aluno")
            if not perfil or str(usuario.get("perfil_id")) != str(perfil) or usuario.get("status") != "ativo":
                raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Usuário deve estar ativo e possuir perfil de aluno")
            if usuario.get("polo_id") and str(usuario["polo_id"]) != str(polo_id):
                raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Usuário está vinculado a outro polo")
            if somente_polo and str(usuario.get("polo_id")) != str(polo_id):
                raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Usuário não pertence a este polo")
            if usuario.get("escola_id") and str(usuario["escola_id"]) != str(dados.escola_id):
                raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Usuário está vinculado a outra escola")
            if not usuario.get("polo_id") and usuario.get("escola_id"):
                raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Usuário possui vínculo de escola sem polo")
            if repo.aluno_existe_para_usuario(dados.usuario_id):
                raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Usuário já possui cadastro de aluno")
            repo.update_usuario(dados.usuario_id, {"polo_id": polo_id, "escola_id": dados.escola_id})
            aluno_id = repo.create_aluno_de_usuario({
                "usuario_id": dados.usuario_id, "polo_id": polo_id, "escola_id": dados.escola_id,
                "modalidade": dados.modalidade, "data_nascimento": dados.data_nascimento,
            })
            criado = repo.get_aluno_usuario(aluno_id)
            if not criado:
                raise RuntimeError("Não foi possível recuperar o aluno cadastrado")
            repo.record_audit_log(
                usuario_id=actor_id, acao="aluno_cadastrado", entidade="alunos", entidade_id=aluno_id,
                dados_depois={"usuario_id": dados.usuario_id, "modalidade": dados.modalidade, "numero_matricula": criado.get("numero_matricula")}, ip=ip,
            )
            return AlunoPoloResponse(
                id=aluno_id, usuario_id=dados.usuario_id, numero_matricula=criado.get("numero_matricula"),
                data_nascimento=dados.data_nascimento, nome=usuario.get("nome", ""),
                sobrenome=usuario.get("sobrenome") or "", email=usuario.get("email"), cpf=usuario.get("cpf"),
                escola_id=dados.escola_id, modalidade=dados.modalidade, status="ativo", criado_em=criado.get("criado_em"),
            )

    # ------------------------------------------------------------------
    # Turmas da escola
    # ------------------------------------------------------------------

    def create_turma_escola(
        self, escola_id: str, dados: TurmaEscolaCreateRequest, actor_id: Optional[str], ip: Optional[str]
    ) -> TurmaEscolaResponse:
        escola = self.repo.get_escola(escola_id)
        if not escola:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Escola não encontrada")
        if dados.data_inicio and dados.data_fim and dados.data_fim < dados.data_inicio:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="data_fim anterior a data_inicio")
        turma_id = self.repo.create_turma_escola(
            {**dados.model_dump(), "escola_id": escola_id, "polo_id": str(escola["polo_id"])}
        )
        self.repo.record_audit_log(
            usuario_id=actor_id,
            acao="turma_criada",
            entidade="turmas",
            entidade_id=turma_id,
            dados_depois={"escola_id": escola_id, "nome": dados.nome},
            ip=ip,
        )
        return TurmaEscolaResponse(
            id=turma_id, escola_id=escola_id, polo_id=str(escola["polo_id"]), **dados.model_dump()
        )

    def list_turmas_escola(self, escola_id: str, limit: int, offset: int) -> TurmaEscolaListResponse:
        if not self.repo.get_escola(escola_id):
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Escola não encontrada")
        total, items = self.repo.list_turmas_escola(escola_id, limit, offset)
        return TurmaEscolaListResponse(
            total=total,
            items=[
                TurmaEscolaResponse(
                    id=str(t["id"]),
                    escola_id=str(t["escola_id"]),
                    polo_id=str(t["polo_id"]) if t.get("polo_id") else None,
                    curso_id=str(t["curso_id"]) if t.get("curso_id") else None,
                    nome=t["nome"],
                    data_inicio=t.get("data_inicio"),
                    data_fim=t.get("data_fim"),
                    total_alunos=int(t.get("total_alunos") or 0),
                    criado_em=t.get("criado_em"),
                )
                for t in items
            ],
            limit=limit,
            offset=offset,
        )

    def list_aulas_escola(self, escola_id: str, limit: int, offset: int) -> AulaEscolaListResponse:
        self.get_escola(escola_id)
        total, items = self.repo.list_aulas_escola(escola_id, limit, offset)
        return AulaEscolaListResponse(
            total=total,
            items=[
                AulaEscolaResponse(
                    id=str(item["id"]),
                    professor_id=str(item["professor_id"]),
                    professor_nome=item.get("professor_nome") or "",
                    materia_id=str(item["materia_id"]) if item.get("materia_id") else None,
                    data_aula=item["data_aula"],
                    conteudo=item.get("conteudo"),
                    total_aulas_previstas=item.get("total_aulas_previstas"),
                    criado_em=item.get("criado_em"),
                )
                for item in items
            ],
            limit=limit,
            offset=offset,
        )

    def solicitar_troca_polo(
        self, polo_id: str, aluno_id: str, dados: TrocaPoloRequest, actor_id: Optional[str], ip: Optional[str]
    ) -> RequisicaoResponse:
        aluno = self.repo.get_aluno_usuario(aluno_id)
        if not aluno or str(aluno.get("polo_id")) != str(polo_id):
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Aluno não encontrado neste Polo")

        referencia = aluno.get("atualizado_em") or aluno.get("criado_em")
        if referencia and _dias_desde(referencia) >= _DIAS_CHURN:
            raise HTTPException(
                status.HTTP_400_BAD_REQUEST,
                detail="Aluno sem movimentação há mais de 1 ano: deve ser tratado como desistente (RN-05)",
            )
        if not self.repo.get_polo(dados.polo_destino_id):
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Polo de destino não encontrado")

        req_id = self.repo.create_requisicao(
            {
                "aluno_id": aluno_id,
                "tipo": "troca_polo",
                "polo_origem_id": polo_id,
                "polo_destino_id": dados.polo_destino_id,
                "solicitado_por": actor_id,
            }
        )
        self.repo.record_audit_log(
            usuario_id=actor_id,
            acao="requisicao_troca_polo",
            entidade="requisicoes_troca",
            entidade_id=req_id,
            dados_depois={"aluno_id": aluno_id, "polo_destino_id": dados.polo_destino_id},
            ip=ip,
        )
        return RequisicaoResponse(
            id=req_id,
            aluno_id=aluno_id,
            tipo="troca_polo",
            polo_origem_id=polo_id,
            polo_destino_id=dados.polo_destino_id,
            status="pendente",
            solicitado_por=actor_id,
        )

    def solicitar_migracao_modalidade(
        self,
        polo_id: str,
        aluno_id: str,
        dados: MigracaoModalidadeRequest,
        actor_id: Optional[str],
        ip: Optional[str],
    ) -> RequisicaoResponse:
        aluno = self.repo.get_aluno_usuario(aluno_id)
        if not aluno or str(aluno.get("polo_id")) != str(polo_id):
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Aluno não encontrado neste Polo")

        req_id = self.repo.create_requisicao(
            {
                "aluno_id": aluno_id,
                "tipo": "migracao_modalidade",
                "polo_origem_id": polo_id,
                "modalidade_destino": dados.modalidade_destino,
                "solicitado_por": actor_id,
            }
        )
        self.repo.record_audit_log(
            usuario_id=actor_id,
            acao="requisicao_migracao_modalidade",
            entidade="requisicoes_troca",
            entidade_id=req_id,
            dados_depois={"aluno_id": aluno_id, "modalidade_destino": dados.modalidade_destino},
            ip=ip,
        )
        return RequisicaoResponse(
            id=req_id,
            aluno_id=aluno_id,
            tipo="migracao_modalidade",
            polo_origem_id=polo_id,
            modalidade_destino=dados.modalidade_destino,
            status="pendente",
            solicitado_por=actor_id,
        )

    def list_requisicoes(
        self, polo_id: str, tipo: Optional[str], status_filter: Optional[str], limit: int, offset: int
    ) -> RequisicaoListResponse:
        self.get_polo(polo_id)
        total, items = self.repo.list_requisicoes(polo_id, tipo, status_filter, limit, offset)
        return RequisicaoListResponse(
            total=total, items=[RequisicaoResponse(**{**r, "id": str(r["id"])}) for r in items], limit=limit, offset=offset
        )

    def list_alunos_desistentes(self, polo_id: str) -> AlunoDesistenteListResponse:
        self.get_polo(polo_id)
        candidatos = self.repo.list_alunos_desistentes(polo_id, dias_limite=_DIAS_CHURN)
        itens = []
        for c in candidatos:
            ref = c.get("atualizado_em") or c.get("criado_em")
            dias = c.get("dias_sem_movimentacao")
            if dias is None:
                dias = (datetime.now(timezone.utc) - ref).days if ref else 0
            self.repo.marcar_aluno_desistente(str(c["id"]))
            itens.append(
                AlunoDesistenteResponse(
                    aluno_id=str(c["id"]),
                    nome=f"{c.get('nome', '')} {c.get('sobrenome', '')}".strip(),
                    polo_id=polo_id,
                    ultima_movimentacao_em=c.get("atualizado_em") or c.get("criado_em"),
                    dias_sem_movimentacao=dias,
                )
            )
        return AlunoDesistenteListResponse(total=len(itens), items=itens)

    # ------------------------------------------------------------------
    # 9. Professores
    # ------------------------------------------------------------------

    def dashboard_professores(
        self, polo_id: str, data_inicio: Optional[date], data_fim: Optional[date]
    ) -> ProfessorDashboardResponse:
        self.get_polo(polo_id)
        r = self.repo.dashboard_professores(polo_id, data_inicio, data_fim)
        return ProfessorDashboardResponse(**r)

    def list_professores(
        self,
        polo_id: str,
        data_inicio: Optional[date],
        data_fim: Optional[date],
        limit: int,
        offset: int,
        escola_id: Optional[str] = None,
    ) -> ProfessorListResponse:
        if escola_id:
            school = self.get_escola(escola_id)
            if str(school.polo_id) != str(polo_id):
                raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Escola não encontrada neste Polo")
        else:
            self.get_polo(polo_id)
        total, items = self.repo.list_professores(
            polo_id, data_inicio, data_fim, limit, offset, escola_id=escola_id
        )
        return ProfessorListResponse(
            total=total,
            items=[
                ProfessorListItemResponse(
                    id=str(p["id"]),
                    usuario_id=str(p["usuario_id"]),
                    nome=p.get("nome", ""),
                    email=p.get("email"),
                    polo_id=str(p["polo_id"]) if p.get("polo_id") else None,
                    escola_id=str(p["escola_id"]) if p.get("escola_id") else None,
                    status=p.get("status", "ativo"),
                    quantidade_aulas=p.get("quantidade_aulas", 0),
                    horas_totais=p.get("horas_totais", 0),
                )
                for p in items
            ],
            limit=limit,
            offset=offset,
        )

    def get_professor_card(self, professor_id: str) -> ProfessorCardResponse:
        p = self.repo.get_professor(professor_id)
        if not p:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Professor não encontrado")
        return ProfessorCardResponse(
            id=str(p["id"]),
            usuario_id=str(p["usuario_id"]),
            nome=p.get("nome", ""),
            email=p.get("email"),
            polo_id=str(p["polo_id"]) if p.get("polo_id") else None,
            escola_id=str(p["escola_id"]) if p.get("escola_id") else None,
            materias=p.get("materias") or [],
            data_inicio=p.get("data_inicio"),
            quantidade_aulas=p.get("quantidade_aulas", 0),
            horas_totais=p.get("horas_totais", 0),
            valor_hora_aula=p.get("valor_hora_aula"),
            pix=p.get("pix"),
            conteudo_programatico=p.get("conteudo_programatico"),
            status=p.get("status", "ativo"),
        )

    def list_anexos_professor(
        self, professor_id: str, data_inicio: Optional[date], data_fim: Optional[date]
    ) -> List[AnexoAulaResponse]:
        itens = self.repo.list_anexos_professor(professor_id, data_inicio, data_fim)
        return [AnexoAulaResponse(**{**i, "id": str(i["id"]), "aula_id": str(i["aula_id"])}) for i in itens]

    def list_atas_professor(self, professor_id: str) -> List[AtaResponse]:
        itens = self.repo.list_atas_professor(professor_id)
        return [AtaResponse(**{**i, "id": str(i["id"]), "aula_id": str(i["aula_id"]), "professor_id": str(i["professor_id"])}) for i in itens]

    def list_chamada(self, professor_id: str, materia_id: str) -> ChamadaResponse:
        itens = self.repo.list_chamada(professor_id, materia_id)
        out = []
        for i in itens:
            total_previsto = i.get("total_previsto") or 0
            presencas = i.get("presencas", 0)
            pct = round((presencas / total_previsto) * 100, 2) if total_previsto else 0.0
            out.append(
                ChamadaAlunoResponse(
                    aluno_id=str(i["aluno_id"]),
                    nome=i.get("nome", ""),
                    presencas=presencas,
                    total_aulas_previstas=total_previsto,
                    percentual_presenca=pct,
                )
            )
        return ChamadaResponse(materia_id=materia_id, itens=out)

    def update_professor(
        self, professor_id: str, dados: ProfessorUpdateRequest, actor_id: Optional[str], ip: Optional[str]
    ) -> MessageResponse:
        if not self.repo.get_professor(professor_id):
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Professor não encontrado")
        update_dict = {k: v for k, v in dados.model_dump(exclude_unset=True).items() if v is not None and k != "perfil"}
        if update_dict:
            self.repo.update_professor(professor_id, update_dict)
        self.repo.record_audit_log(
            usuario_id=actor_id,
            acao="professor_atualizado",
            entidade="professores",
            entidade_id=professor_id,
            dados_depois=update_dict,
            ip=ip,
        )
        return MessageResponse(message="Professor atualizado com sucesso")

    def create_professor(
        self, polo_id: str, dados: ProfessorCreateRequest, actor_id: Optional[str], ip: Optional[str]
    ) -> ProfessorCardResponse:
        self.get_polo(polo_id)
        self._validar_email_cpf_unicos(dados.email, dados.cpf)
        perfil_id = self.repo.get_perfil_id_by_nome("professor")
        if not perfil_id:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Perfil 'professor' não configurado")

        usuario_id = self.repo.create_usuario(
            {
                "nome": dados.nome,
                "cpf": dados.cpf,
                **dados.campos_doc(),
                "email": dados.email,
                "senha_hash": hash_password(dados.senha),
                "senha_algoritmo": "argon2id",
                "perfil_id": perfil_id,
                "polo_id": polo_id,
                "escola_id": dados.escola_id,
            }
        )
        professor_id = self.repo.create_professor(
            {
                "usuario_id": usuario_id,
                "polo_id": polo_id,
                "escola_id": dados.escola_id,
                "materias": dados.materias,
                "data_inicio": dados.data_inicio,
                "quantidade_aulas": dados.quantidade_aulas,
                "horas_totais": dados.horas_totais,
                "valor_hora_aula": dados.valor_hora_aula,
                "pix": dados.pix,
                "conteudo_programatico": dados.conteudo_programatico,
            }
        )
        self.repo.record_audit_log(
            usuario_id=actor_id,
            acao="professor_cadastrado",
            entidade="professores",
            entidade_id=professor_id,
            dados_depois={"nome": dados.nome, "polo_id": polo_id},
            ip=ip,
        )
        return self.get_professor_card(professor_id)

    # ------------------------------------------------------------------
    # 10. Gestão Pedagógica (RN-08)
    # ------------------------------------------------------------------

    def create_feed_post(
        self, dados: FeedPostCreateRequest, actor_id: str, perfil_nome: str, ip: Optional[str]
    ) -> FeedPostResponse:
        if perfil_canonico(perfil_nome) not in _PERFIS_FEED_AUTORIZADOS:
            raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Perfil não autorizado a publicar no feed")
        post_id = self.repo.create_feed_post(
            {"autor_id": actor_id, "titulo": dados.titulo, "conteudo": dados.conteudo, "tags": dados.tags, "polo_id": dados.polo_id}
        )
        self.repo.record_audit_log(
            usuario_id=actor_id, acao="feed_post_criado", entidade="feed_noticias", entidade_id=post_id, ip=ip
        )
        return FeedPostResponse(
            id=post_id, autor_id=actor_id, titulo=dados.titulo, conteudo=dados.conteudo, tags=dados.tags, polo_id=dados.polo_id
        )

    def list_feed(self, polo_id: Optional[str], limit: int, offset: int) -> List[FeedPostResponse]:
        _, items = self.repo.list_feed_posts(polo_id, limit, offset)
        return [FeedPostResponse(**{**i, "id": str(i["id"]), "tags": i.get("tags") or []}) for i in items]

    def create_lembrete(
        self, dados: LembreteCreateRequest, actor_id: Optional[str], ip: Optional[str]
    ) -> LembreteResponse:
        lembrete_id = self.repo.create_lembrete(
            {
                "usuario_id": dados.usuario_id,
                "titulo": dados.titulo,
                "mensagem": dados.mensagem,
                "data_expiracao": dados.data_expiracao,
            }
        )
        self.repo.record_audit_log(
            usuario_id=actor_id, acao="lembrete_criado", entidade="lembretes", entidade_id=lembrete_id, ip=ip
        )
        return LembreteResponse(
            id=lembrete_id,
            usuario_id=dados.usuario_id,
            titulo=dados.titulo,
            mensagem=dados.mensagem,
            data_expiracao=dados.data_expiracao,
            lido=False,
        )

    def list_lembretes(self, usuario_id: Optional[str], limit: int, offset: int) -> List[LembreteResponse]:
        _, items = self.repo.list_lembretes(usuario_id, limit, offset)
        return [LembreteResponse(**{**i, "id": str(i["id"])}) for i in items]

    def create_calendario_ead(
        self, dados: CalendarioEadCreateRequest, actor_id: Optional[str], ip: Optional[str]
    ) -> CalendarioEadResponse:
        cal_id = self.repo.create_calendario_ead(
            {
                "materia_id": dados.materia_id,
                "data_liberacao": dados.data_liberacao,
                "semestre": dados.semestre,
                "ano": dados.ano,
                "criado_por": actor_id,
            }
        )
        self.repo.record_audit_log(
            usuario_id=actor_id, acao="calendario_ead_criado", entidade="calendario_ead", entidade_id=cal_id, ip=ip
        )
        return CalendarioEadResponse(
            id=cal_id,
            materia_id=dados.materia_id,
            data_liberacao=dados.data_liberacao,
            semestre=dados.semestre,
            ano=dados.ano,
            criado_por=actor_id,
        )

    def list_calendario_ead(self, limit: int, offset: int) -> List[CalendarioEadResponse]:
        _, items = self.repo.list_calendario_ead(limit, offset)
        return [CalendarioEadResponse(**{**i, "id": str(i["id"])}) for i in items]

    # ------------------------------------------------------------------
    # 11. Treinamentos
    # ------------------------------------------------------------------

    def list_treinamentos(self, limit: int, offset: int) -> List[TreinamentoResponse]:
        _, items = self.repo.list_treinamentos(limit, offset)
        return [TreinamentoResponse(**{**i, "id": str(i["id"])}) for i in items]

    def inscrever_treinamento(self, treinamento_id: str, professor_id: str) -> TreinamentoInscricaoResponse:
        if not self.repo.get_professor(professor_id):
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Professor não encontrado")
        insc_id = self.repo.inscrever_treinamento(treinamento_id, professor_id)
        return TreinamentoInscricaoResponse(
            id=insc_id, treinamento_id=treinamento_id, professor_id=professor_id, status="inscrito"
        )

    def list_treinamentos_professor(self, professor_id: str) -> List[TreinamentoInscricaoResponse]:
        items = self.repo.list_treinamentos_professor(professor_id)
        return [TreinamentoInscricaoResponse(**{**i, "id": str(i["id"])}) for i in items]

    # ------------------------------------------------------------------
    # 12. Perfil
    # ------------------------------------------------------------------

    def get_perfil(self, usuario_id: str) -> PerfilUsuarioResponse:
        u = self.repo.get_usuario_by_id(usuario_id)
        if not u:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Usuário não encontrado")
        return PerfilUsuarioResponse(
            id=str(u["id"]),
            nome=u.get("nome", ""),
            sobrenome=u.get("sobrenome", ""),
            email=u.get("email"),
            telefone=u.get("telefone"),
            celular=u.get("celular"),
            foto_url=u.get("foto_url"),
            perfil_nome=u.get("perfil_nome"),
            polo_id=str(u["polo_id"]) if u.get("polo_id") else None,
            escola_id=str(u["escola_id"]) if u.get("escola_id") else None,
        )

    def update_perfil(self, usuario_id: str, dados: PerfilUpdateRequest, ip: Optional[str]) -> PerfilUsuarioResponse:
        update_dict = {k: v for k, v in dados.model_dump(exclude_unset=True).items() if v is not None}
        if update_dict:
            self.repo.update_usuario(usuario_id, update_dict)
        self.repo.record_audit_log(
            usuario_id=usuario_id, acao="perfil_atualizado", entidade="usuarios", entidade_id=usuario_id, ip=ip
        )
        return self.get_perfil(usuario_id)

    def update_senha(self, usuario_id: str, dados: PerfilSenhaUpdateRequest, ip: Optional[str]) -> MessageResponse:
        u = self.repo.get_usuario_by_id(usuario_id)
        if not u:
            raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Usuário não encontrado")
        valido, _ = verify_password(dados.senha_atual, u.get("senha_hash", ""), u.get("senha_algoritmo", "argon2id"))
        if not valido:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Senha atual incorreta")
        self.repo.update_usuario(usuario_id, {"senha_hash": hash_password(dados.nova_senha), "senha_algoritmo": "argon2id"})
        self.repo.record_audit_log(
            usuario_id=usuario_id, acao="perfil_senha_atualizada", entidade="usuarios", entidade_id=usuario_id, ip=ip
        )
        return MessageResponse(message="Senha atualizada com sucesso")


def _dias_desde(referencia: datetime) -> int:
    if referencia.tzinfo is None:
        referencia = referencia.replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - referencia).days


def uuid_token() -> str:
    import secrets

    return secrets.token_urlsafe(16)


INVITE_TOKEN_EXPIRE_HOURS = 72