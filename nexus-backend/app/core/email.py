"""Serviço de envio de e-mails da plataforma."""
from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage
from typing import Any, Dict, List, NamedTuple

from app.core.config import settings
from app.core.marca import nome_plataforma

logger = logging.getLogger(__name__)


class SentEmail(NamedTuple):
    to: str
    subject: str
    body: str


# Fila em memória para testes e auditoria local
sent_emails_history: List[SentEmail] = []


# Configuração de SMTP salva em Parâmetros & Configurações (tabela configuracoes); senha cifrada.
CHAVE_EMAIL = "email.smtp"


def config_smtp() -> Dict[str, Any]:
    """SMTP em uso: o salvo pelo Admin tem prioridade; sem ele, as variáveis de ambiente (SMTP_*)."""
    from app.core.crypto import SecretCryptoError, decrypt_secret
    from app.modules.admin.repository import get_admin_repository

    try:
        salvo = (get_admin_repository().get_configuracao(CHAVE_EMAIL) or {}).get("valor") or {}
    except Exception:  # noqa: BLE001 — sem banco, o e-mail ainda sai pelas variáveis de ambiente
        logger.exception("Não foi possível ler a configuração de e-mail do banco")
        salvo = {}
    if salvo.get("host"):
        try:
            senha = decrypt_secret(salvo["senha_cifrada"]) if salvo.get("senha_cifrada") else ""
        except SecretCryptoError:  # chave trocada: tenta sem senha em vez de derrubar quem chamou
            logger.error("Senha do SMTP não pôde ser decifrada (PAYMENT_SECRETS_KEY mudou?)")
            senha = ""
        return {"host": salvo["host"], "porta": int(salvo.get("porta") or 587), "usuario": salvo.get("usuario") or "",
                "senha": senha, "remetente_email": salvo.get("remetente_email") or settings.SMTP_FROM_EMAIL,
                "remetente_nome": salvo.get("remetente_nome") or "", "origem": "banco"}
    return {"host": settings.SMTP_HOST, "porta": settings.SMTP_PORT, "usuario": settings.SMTP_USER,
            "senha": settings.SMTP_PASSWORD, "remetente_email": settings.SMTP_FROM_EMAIL,
            "remetente_nome": settings.SMTP_FROM_NAME, "origem": "ambiente"}


def enviar_smtp(cfg: Dict[str, Any], to_email: str, subject: str, body: str) -> None:
    """Envia de fato; levanta a exceção do servidor (o e-mail de teste mostra o motivo ao Admin)."""
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = f"{cfg['remetente_nome'] or nome_plataforma()} <{cfg['remetente_email']}>"
    msg["To"] = to_email
    msg.set_content(body)

    # 465 = SSL direto; 587 = STARTTLS.
    cls = smtplib.SMTP_SSL if cfg["porta"] == 465 else smtplib.SMTP
    with cls(cfg["host"], cfg["porta"], timeout=20) as server:
        if cfg["porta"] == 587:
            server.starttls()
        if cfg["usuario"] and cfg["senha"]:
            server.login(cfg["usuario"], cfg["senha"])
        server.send_message(msg)


def send_email(to_email: str, subject: str, body: str) -> bool:
    """Envia um e-mail em texto puro via SMTP se configurado, ou registra em log/memória."""
    sent_emails_history.append(SentEmail(to=to_email, subject=subject, body=body))

    cfg = config_smtp() if settings.ENVIRONMENT != "test" else {}
    if not cfg.get("host"):
        logger.info("[E-MAIL MOCK] Para: %s | Assunto: %s\nCorpo:\n%s", to_email, subject, body)
        return True

    try:
        enviar_smtp(cfg, to_email, subject, body)
        return True
    except Exception as exc:
        logger.error("Erro ao enviar e-mail para %s: %s", to_email, exc)
        return False


def send_password_reset_email(to_email: str, nome: str, reset_token: str) -> bool:
    """Envia o e-mail de recuperação de senha em português (PT-BR)."""
    nome_exibicao = nome.strip() if nome else "Usuário"
    plataforma = nome_plataforma()
    subject = f"{plataforma} - Recuperação de Senha"
    body = (
        f"Olá, {nome_exibicao}!\n\n"
        f"Recebemos uma solicitação para redefinir a sua senha no {plataforma}.\n"
        "Para prosseguir com a redefinição da sua senha, utilize o código de validação (token) abaixo:\n\n"
        f"Token: {reset_token}\n\n"
        f"Este token é válido por {settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES} minutos. "
        "Se você não solicitou a alteração de senha, ignore esta mensagem e sua senha permanecerá inalterada.\n\n"
        "Atenciosamente,\n"
        f"Equipe {plataforma}"
    )
    return send_email(to_email, subject, body)


def send_student_invite_email(to_email: str, nome: str, numero_matricula: str, token: str, validade_horas: int) -> bool:
    """Convite de primeiro acesso: o aluno define a própria senha usando o token."""
    nome_exibicao = nome.strip() if nome else "Aluno"
    plataforma = nome_plataforma()
    subject = f"{plataforma} - Bem-vindo! Defina sua senha"
    body = (
        f"Olá, {nome_exibicao}!\n\n"
        f"Seu cadastro no {plataforma} foi realizado.\n"
        f"Sua matrícula: {numero_matricula}\n\n"
        "Para definir sua senha de acesso, utilize o código (token) abaixo na tela de redefinição de senha:\n\n"
        f"Token: {token}\n\n"
        f"Este token é válido por {validade_horas} horas.\n\n"
        "Atenciosamente,\n"
        f"Equipe {plataforma}"
    )
    return send_email(to_email, subject, body)
