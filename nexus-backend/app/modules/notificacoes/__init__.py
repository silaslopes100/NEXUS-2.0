"""Notificações internas (sino do topo).

Destino: um usuário, ou toda a equipe de um Polo / de uma Escola. A notificação de unidade é
compartilhada: quando alguém da unidade marca como lida, ela fica lida para a unidade.
Uso pelos outros módulos: ``notificar(titulo=..., destino_polo_id=..., link=..., evento=...)``.
Falha ao notificar nunca derruba a operação principal.

Com ``evento`` (código de ``EVENTOS``), o Admin escolhe em Configurações → E-mail e notificações
se ele vai para o sino e/ou por e-mail. Sem configuração salva: sino ligado, e-mail desligado.
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Protocol

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.core.database import get_db_cursor
from app.core.email import send_email
from app.modules.auth.dependencies import get_current_user, require_role
from app.modules.auth.roles import nomes_equivalentes, perfil_do_usuario
from app.modules.auth.schemas import UserResponse

logger = logging.getLogger(__name__)

# Tipos de notificação que o Admin liga/desliga (sino e e-mail). Código -> rótulo da tela.
EVENTOS: Dict[str, str] = {
    "chat": "Chat: nova conversa ou adicionado a grupo",
    "feed_comentario": "Feed: comentários e moderação",
    "estagio": "Estágios: envio e avaliação",
    "solicitacao": "Solicitações de material e repasses",
    "troca": "Trocas de pedido",
    "transferencia_solicitada": "Transferência solicitada",
    "transferencia_resolvida": "Transferência aprovada ou rejeitada",
    "pagamento_confirmado": "Pagamento de pedido confirmado",
    "pedido_status": "Pedido enviado, entregue ou cancelado",
    "nota_lancada": "Nota lançada ou corrigida",
    "licencas_movimentadas": "Licenças distribuídas, vendidas ou devolvidas",
    "turma_matricula": "Aluno matriculado ou removido de turma",
    "turma_situacao": "Turma cancelada ou reaberta",
    "professor_vinculo": "Professor vinculado a turma ou lotado em unidade",
    "avaliacao_ativada": "Avaliação liberada para os alunos",
    "aula_ao_vivo": "Aula ao vivo agendada ou começando",
    "ead_matricula": "EAD: matrícula cancelada/reativada, disciplina liberada ou revogada",
    "ead_inscricao": "EAD: nova inscrição pela vitrine",
    "webhook_erro": "Erro ao processar confirmação de pagamento",
}
CHAVE_NOTIFICACOES = "notificacoes.eventos"
_PADRAO = {"sino": True, "email": False}


class NotificacaoOut(BaseModel):
    id: str
    titulo: str
    mensagem: Optional[str] = None
    link: Optional[str] = None
    lida: bool = False
    criado_em: Optional[datetime] = None


class ResumoOut(BaseModel):
    nao_lidas: int


def _escopo(user: UserResponse) -> Dict[str, Optional[str]]:
    """Usuário vê as próprias e as da sua unidade (Polo para coordenação, Escola para secretaria)."""
    perfil = perfil_do_usuario(user)
    return {
        "usuario_id": str(user.id),
        "polo_id": str(user.polo_id) if perfil == "polo" and user.polo_id else None,
        "escola_id": str(user.escola_id) if perfil == "escola" and user.escola_id else None,
    }


class NotificacoesRepositoryInterface(Protocol):
    def criar(self, dados: Dict[str, Any]) -> str: ...
    def listar(self, escopo: Dict[str, Optional[str]], limite: int) -> List[Dict[str, Any]]: ...
    def contar_nao_lidas(self, escopo: Dict[str, Optional[str]]) -> int: ...
    def marcar_lida(self, notificacao_id: str, escopo: Dict[str, Optional[str]]) -> bool: ...
    def marcar_todas(self, escopo: Dict[str, Optional[str]]) -> int: ...
    def usuarios_do_perfil(self, perfil: str) -> List[str]: ...
    def preferencias(self) -> Dict[str, Any]: ...
    def emails_destino(self, dados: Dict[str, Any]) -> List[str]: ...
    def criar_lote(self, dados: Dict[str, Any], usuario_ids: List[str]) -> int: ...
    def emails_dos_usuarios(self, usuario_ids: List[str]) -> List[str]: ...
    def usuarios_dos_alunos(self, aluno_ids: List[str]) -> List[str]: ...
    def usuarios_da_turma(self, turma_id: str, com_professores: bool) -> List[str]: ...
    def usuarios_com_licenca(self, disciplina_id: str) -> List[str]: ...


_FILTRO = ("(usuario_id = %s OR (%s::uuid IS NOT NULL AND destino_polo_id = %s::uuid) "
           "OR (%s::uuid IS NOT NULL AND destino_escola_id = %s::uuid))")


def _params(e: Dict[str, Optional[str]]) -> tuple:
    return (e["usuario_id"], e["polo_id"], e["polo_id"], e["escola_id"], e["escola_id"])


class PostgresNotificacoesRepository:
    def criar(self, dados: Dict[str, Any]) -> str:
        with get_db_cursor() as cur:
            cur.execute(
                """INSERT INTO notificacoes (usuario_id, destino_polo_id, destino_escola_id, titulo, mensagem, link)
                   VALUES (%s, %s, %s, %s, %s, %s) RETURNING id""",
                (dados.get("destino_usuario_id"), dados.get("destino_polo_id"), dados.get("destino_escola_id"),
                 dados["titulo"], dados.get("mensagem"), dados.get("link")),
            )
            return str(cur.fetchone()["id"])

    def listar(self, escopo, limite):
        with get_db_cursor() as cur:
            cur.execute(f"""SELECT id, titulo, mensagem, link, lida_em IS NOT NULL AS lida, criado_em
                              FROM notificacoes WHERE {_FILTRO} ORDER BY criado_em DESC LIMIT %s""",
                        (*_params(escopo), limite))
            return [{**dict(r), "id": str(r["id"])} for r in cur.fetchall()]

    def contar_nao_lidas(self, escopo):
        with get_db_cursor() as cur:
            cur.execute(f"SELECT COUNT(*) AS n FROM notificacoes WHERE lida_em IS NULL AND {_FILTRO}", _params(escopo))
            return int(cur.fetchone()["n"])

    def marcar_lida(self, notificacao_id, escopo):
        try:
            uuid.UUID(str(notificacao_id))
        except ValueError:
            return False
        with get_db_cursor() as cur:
            cur.execute(f"""UPDATE notificacoes SET lida_em = COALESCE(lida_em, now()), lida = true
                             WHERE id = %s AND {_FILTRO}""", (str(notificacao_id), *_params(escopo)))
            return cur.rowcount > 0

    def marcar_todas(self, escopo):
        with get_db_cursor() as cur:
            cur.execute(f"UPDATE notificacoes SET lida_em = now(), lida = true WHERE lida_em IS NULL AND {_FILTRO}", _params(escopo))
            return cur.rowcount

    def criar_lote(self, dados, usuario_ids):
        """Um INSERT só para o grupo todo (turma, licenciados de uma disciplina...)."""
        with get_db_cursor() as cur:
            cur.execute(
                """INSERT INTO notificacoes (usuario_id, titulo, mensagem, link)
                   SELECT unnest(%s::uuid[]), %s, %s, %s""",
                (usuario_ids, dados["titulo"], dados.get("mensagem"), dados.get("link")),
            )
            return cur.rowcount

    def emails_dos_usuarios(self, usuario_ids):
        with get_db_cursor() as cur:
            cur.execute("""SELECT DISTINCT email FROM usuarios WHERE id = ANY(%s::uuid[])
                             AND COALESCE(status, 'ativo') = 'ativo' AND COALESCE(email, '') <> ''""", (usuario_ids,))
            return [r["email"] for r in cur.fetchall()]

    def _ids(self, sql: str, params: tuple) -> List[str]:
        with get_db_cursor() as cur:
            cur.execute(sql, params)
            return [str(r["id"]) for r in cur.fetchall() if r["id"]]

    def usuarios_dos_alunos(self, aluno_ids):
        return self._ids("SELECT usuario_id AS id FROM alunos WHERE id::text = ANY(%s)", ([str(i) for i in aluno_ids],))

    def usuarios_da_turma(self, turma_id, com_professores):
        alunos = """SELECT a.usuario_id AS id FROM turma_alunos ta JOIN alunos a ON a.id = ta.aluno_id
                     WHERE ta.turma_id = %s AND COALESCE(ta.status, 'ativo') = 'ativo'"""
        professores = """ UNION SELECT p.usuario_id FROM professor_disciplinas pd JOIN professores p ON p.id = pd.professor_id
                           WHERE pd.turma_id = %s AND pd.ativo"""
        if com_professores:
            return self._ids(alunos + professores, (str(turma_id), str(turma_id)))
        return self._ids(alunos, (str(turma_id),))

    def usuarios_com_licenca(self, disciplina_id):
        return self._ids("""SELECT DISTINCT a.usuario_id AS id FROM licencas_alunos l JOIN alunos a ON a.id = l.aluno_id
                             WHERE l.materia_id = %s AND l.status = 'ativa'""", (str(disciplina_id),))

    def usuarios_do_perfil(self, perfil):
        from app.core.config import settings

        if not settings.PG_DSN:
            return []
        with get_db_cursor() as cur:
            cur.execute(
                """SELECT u.id FROM usuarios u JOIN perfis p ON p.id = u.perfil_id
                    WHERE lower(p.nome) = ANY(%s) AND COALESCE(u.status, 'ativo') = 'ativo'""",
                (list(nomes_equivalentes(perfil)),),
            )
            return [str(r["id"]) for r in cur.fetchall()]

    def preferencias(self):
        with get_db_cursor() as cur:
            cur.execute("SELECT valor FROM configuracoes WHERE chave = %s LIMIT 1", (CHAVE_NOTIFICACOES,))
            row = cur.fetchone()
            return (row["valor"] if row else None) or {}

    def emails_destino(self, dados):
        """E-mails de quem recebe: o usuário, ou a equipe ativa do Polo / da Escola."""
        if dados.get("destino_usuario_id"):
            where, params = "u.id = %s", [dados["destino_usuario_id"]]
        elif dados.get("destino_polo_id"):
            where, params = "u.polo_id = %s AND lower(p.nome) = ANY(%s)", [dados["destino_polo_id"], list(nomes_equivalentes("polo"))]
        else:
            where, params = "u.escola_id = %s AND lower(p.nome) = ANY(%s)", [dados["destino_escola_id"], list(nomes_equivalentes("escola"))]
        with get_db_cursor() as cur:
            cur.execute(f"""SELECT DISTINCT u.email FROM usuarios u LEFT JOIN perfis p ON p.id = u.perfil_id
                             WHERE {where} AND COALESCE(u.status, 'ativo') = 'ativo'
                               AND COALESCE(u.email, '') <> ''""", params)
            return [r["email"] for r in cur.fetchall()]


class InMemoryNotificacoesRepository:
    def __init__(self) -> None:
        self.itens: List[Dict[str, Any]] = []
        self.prefs: Dict[str, Any] = {}
        self.emails: Dict[str, List[str]] = {}  # id do usuário/polo/escola -> e-mails
        self.perfis: Dict[str, List[str]] = {}  # perfil -> ids de usuário
        self.grupos: Dict[str, List[str]] = {}  # "aluno:<id>", "turma:<id>", "turma+prof:<id>", "licenca:<id>" -> ids

    def usuarios_do_perfil(self, perfil):
        return list(self.perfis.get(perfil, []))

    def criar_lote(self, dados, usuario_ids):
        for uid in usuario_ids:
            self.criar({**dados, "destino_usuario_id": uid})
        return len(usuario_ids)

    def emails_dos_usuarios(self, usuario_ids):
        return [e for uid in usuario_ids for e in self.emails.get(uid, [])]

    def usuarios_dos_alunos(self, aluno_ids):
        return [u for a in aluno_ids for u in self.grupos.get(f"aluno:{a}", [])]

    def usuarios_da_turma(self, turma_id, com_professores):
        return list(self.grupos.get(f"{'turma+prof' if com_professores else 'turma'}:{turma_id}", []))

    def usuarios_com_licenca(self, disciplina_id):
        return list(self.grupos.get(f"licenca:{disciplina_id}", []))

    def preferencias(self):
        return self.prefs

    def emails_destino(self, dados):
        alvo = dados.get("destino_usuario_id") or dados.get("destino_polo_id") or dados.get("destino_escola_id")
        return list(self.emails.get(str(alvo), []))

    def _visivel(self, n: Dict[str, Any], e: Dict[str, Optional[str]]) -> bool:
        return (n.get("destino_usuario_id") == e["usuario_id"]
                or (e["polo_id"] is not None and n.get("destino_polo_id") == e["polo_id"])
                or (e["escola_id"] is not None and n.get("destino_escola_id") == e["escola_id"]))

    def criar(self, dados):
        item = {**dados, "id": str(uuid.uuid4()), "lida_em": None, "criado_em": datetime.now(timezone.utc)}
        self.itens.append(item)
        return item["id"]

    def listar(self, escopo, limite):
        visiveis = [n for n in reversed(self.itens) if self._visivel(n, escopo)][:limite]
        return [{**n, "lida": n["lida_em"] is not None} for n in visiveis]

    def contar_nao_lidas(self, escopo):
        return sum(1 for n in self.itens if n["lida_em"] is None and self._visivel(n, escopo))

    def marcar_lida(self, notificacao_id, escopo):
        for n in self.itens:
            if n["id"] == notificacao_id and self._visivel(n, escopo):
                n["lida_em"] = n["lida_em"] or datetime.now(timezone.utc)
                return True
        return False

    def marcar_todas(self, escopo):
        total = 0
        for n in self.itens:
            if n["lida_em"] is None and self._visivel(n, escopo):
                n["lida_em"] = datetime.now(timezone.utc)
                total += 1
        return total


_repo: Optional[NotificacoesRepositoryInterface] = None


def get_notificacoes_repository() -> NotificacoesRepositoryInterface:
    global _repo
    if _repo is None:
        _repo = PostgresNotificacoesRepository()
    return _repo


def set_notificacoes_repository(repo: Optional[NotificacoesRepositoryInterface]) -> None:
    global _repo
    _repo = repo


def preferencias_eventos(repo: NotificacoesRepositoryInterface) -> Dict[str, Dict[str, bool]]:
    """Sino/e-mail de cada evento do catálogo; o que não foi salvo (ou não deu para ler) usa o padrão."""
    try:
        salvo = repo.preferencias() or {}
    except Exception:  # noqa: BLE001 — sem a config, vale o padrão (só sino)
        logger.exception("Não foi possível ler as preferências de notificação")
        salvo = {}
    return {ev: {canal: bool((salvo.get(ev) or {}).get(canal, padrao)) for canal, padrao in _PADRAO.items()}
            for ev in EVENTOS}


def _enviar_emails(emails: List[str], dados: Dict[str, Any]) -> None:
    from app.core.marca import nome_plataforma

    corpo = "\n\n".join(p for p in (dados["titulo"], dados.get("mensagem"), "Acesse a plataforma para ver os detalhes.") if p)
    # shortcut: envio síncrono soma a latência do SMTP à requisição; mover para fila + cron frequente se ficar lento.
    for email in emails:
        send_email(email, f"{nome_plataforma()} - {dados['titulo']}", corpo)


def notificar(*, titulo: str, mensagem: Optional[str] = None, link: Optional[str] = None,
              destino_usuario_id: Optional[str] = None, destino_polo_id: Optional[str] = None,
              destino_escola_id: Optional[str] = None, evento: Optional[str] = None) -> Optional[str]:
    if not (destino_usuario_id or destino_polo_id or destino_escola_id):
        return None
    repo = get_notificacoes_repository()
    pref = preferencias_eventos(repo).get(evento, _PADRAO) if evento else _PADRAO
    dados = {
        "titulo": titulo[:255], "mensagem": mensagem, "link": link,
        "destino_usuario_id": destino_usuario_id, "destino_polo_id": destino_polo_id,
        "destino_escola_id": destino_escola_id,
    }
    criada = None
    if pref["sino"]:
        try:
            criada = repo.criar(dados)
        except Exception:  # noqa: BLE001 — notificação é acessória
            logger.exception("Falha ao registrar notificação '%s'", titulo)
    if pref["email"]:
        try:
            _enviar_emails(repo.emails_destino(dados), dados)
        except Exception:  # noqa: BLE001 — notificação é acessória
            logger.exception("Falha ao enviar e-mail da notificação '%s'", titulo)
    return criada


def notificar_usuarios(usuario_ids: Optional[List[str]] = None, *, titulo: str, mensagem: Optional[str] = None,
                       link: Optional[str] = None, evento: Optional[str] = None,
                       aluno_ids: Optional[List[str]] = None, turma_id: Optional[str] = None,
                       com_professores: bool = False, licenca_disciplina_id: Optional[str] = None) -> int:
    """Uma notificação para cada usuário do público (cada um marca a sua como lida), num INSERT só.

    O público é a união do que vier: ``usuario_ids``, os usuários de ``aluno_ids``, os alunos da ``turma_id``
    (e professores, com ``com_professores``) e os alunos com licença ativa de ``licenca_disciplina_id``.
    Devolve quantas foram para o sino.
    """
    repo = get_notificacoes_repository()
    try:
        ids = list(usuario_ids or [])
        if aluno_ids:
            ids += repo.usuarios_dos_alunos(aluno_ids)
        if turma_id:
            ids += repo.usuarios_da_turma(turma_id, com_professores)
        if licenca_disciplina_id:
            ids += repo.usuarios_com_licenca(licenca_disciplina_id)
    except Exception:  # noqa: BLE001 — notificação é acessória
        logger.exception("Falha ao montar o público da notificação '%s'", titulo)
        return 0
    ids = list(dict.fromkeys(str(i) for i in ids if i))
    if not ids:
        return 0
    pref = preferencias_eventos(repo).get(evento, _PADRAO) if evento else _PADRAO
    dados = {"titulo": titulo[:255], "mensagem": mensagem, "link": link}
    criadas = 0
    if pref["sino"]:
        try:
            criadas = repo.criar_lote(dados, ids)
        except Exception:  # noqa: BLE001 — notificação é acessória
            logger.exception("Falha ao registrar notificação '%s'", titulo)
    if pref["email"]:
        try:
            _enviar_emails(repo.emails_dos_usuarios(ids), dados)
        except Exception:  # noqa: BLE001 — notificação é acessória
            logger.exception("Falha ao enviar e-mail da notificação '%s'", titulo)
    return criadas


def notificar_perfil(perfil: str, *, titulo: str, mensagem: Optional[str] = None,
                     link: Optional[str] = None, evento: Optional[str] = None) -> int:
    """Uma notificação para cada usuário ativo do perfil (cada um marca a sua como lida)."""
    try:
        ids = get_notificacoes_repository().usuarios_do_perfil(perfil)
    except Exception:  # noqa: BLE001 — notificação é acessória
        logger.exception("Falha ao listar usuários do perfil %s para notificar", perfil)
        return 0
    return notificar_usuarios(ids, titulo=titulo, mensagem=mensagem, link=link, evento=evento)


router = APIRouter(prefix="/notificacoes", tags=["Notificações"])


class EventoConfigOut(BaseModel):
    evento: str
    rotulo: str
    sino: bool
    email: bool


@router.get("/eventos", response_model=List[EventoConfigOut], dependencies=[Depends(require_role(["admin"]))])
async def eventos(repo: NotificacoesRepositoryInterface = Depends(get_notificacoes_repository)):
    """Catálogo com o sino/e-mail em vigor. Salvar: PUT /admin/configuracoes/notificacoes.eventos."""
    prefs = preferencias_eventos(repo)
    return [EventoConfigOut(evento=ev, rotulo=rotulo, **prefs[ev]) for ev, rotulo in EVENTOS.items()]


@router.get("", response_model=List[NotificacaoOut])
async def listar(limite: int = 30, user: UserResponse = Depends(get_current_user),
                 repo: NotificacoesRepositoryInterface = Depends(get_notificacoes_repository)):
    return repo.listar(_escopo(user), max(1, min(limite, 100)))


@router.get("/resumo", response_model=ResumoOut)
async def resumo(user: UserResponse = Depends(get_current_user),
                 repo: NotificacoesRepositoryInterface = Depends(get_notificacoes_repository)):
    return ResumoOut(nao_lidas=repo.contar_nao_lidas(_escopo(user)))


@router.post("/lidas", response_model=ResumoOut)
async def marcar_todas(user: UserResponse = Depends(get_current_user),
                       repo: NotificacoesRepositoryInterface = Depends(get_notificacoes_repository)):
    repo.marcar_todas(_escopo(user))
    return ResumoOut(nao_lidas=0)


@router.post("/{notificacao_id}/lida", response_model=ResumoOut)
async def marcar_lida(notificacao_id: str, user: UserResponse = Depends(get_current_user),
                      repo: NotificacoesRepositoryInterface = Depends(get_notificacoes_repository)):
    escopo = _escopo(user)
    if not repo.marcar_lida(notificacao_id, escopo):
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Notificação não encontrada")
    return ResumoOut(nao_lidas=repo.contar_nao_lidas(escopo))
