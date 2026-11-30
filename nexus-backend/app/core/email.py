"""Serviço de envio de e-mails da plataforma."""
from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage
from typing import List, NamedTuple

from app.core.config import settings
from app.core.marca import nome_plataforma

logger = logging.getLogger(__name__)


class SentEmail(NamedTuple):
    to: str
    subject: str
    body: str


# Fila em memória para testes e auditoria local
sent_emails_history: List[SentEmail] = []


def send_email(to_email: str, subject: str, body: str) -> bool:
    """Envia um e-mail em texto puro via SMTP se configurado, ou registra em log/memória."""
    sent_emails_history.append(SentEmail(to=to_email, subject=subject, body=body))

    if not settings.SMTP_HOST or settings.ENVIRONMENT == "test":
        logger.info("[E-MAIL MOCK] Para: %s | Assunto: %s\nCorpo:\n%s", to_email, subject, body)
        return True

    try:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = f"{settings.SMTP_FROM_NAME or nome_plataforma()} <{settings.SMTP_FROM_EMAIL}>"
        msg["To"] = to_email
        msg.set_content(body)

        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as server:
            if settings.SMTP_PORT == 587:
                server.starttls()
            if settings.SMTP_USER and settings.SMTP_PASSWORD:
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.send_message(msg)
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
