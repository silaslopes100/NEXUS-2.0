"""Configurações da aplicação NEXUS 2.0."""
from __future__ import annotations

import os
import secrets
from pathlib import Path
from dotenv import load_dotenv

# Carrega .env do nexus-backend ou do diretório atual
_PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(_PROJECT_ROOT / ".env", override=False)
load_dotenv(Path.cwd() / ".env", override=False)


class Settings:
    # --- Ambiente ---
    ENVIRONMENT: str = os.getenv("ENVIRONMENT", "development")
    if (
        os.getenv("VERCEL") == "1"
        and os.getenv("VERCEL_ENV") != "development"
        and ENVIRONMENT.lower() != "production"
    ):
        raise RuntimeError("Configure ENVIRONMENT=production for Vercel deployments.")

    # --- Segurança e JWT ---
    _secret_key: str = os.getenv("JWT_SECRET") or os.getenv("SECRET_KEY", "")
    if ENVIRONMENT.lower() == "production" and not _secret_key:
        raise RuntimeError("JWT_SECRET or SECRET_KEY must be configured in production.")
    # Sem segredo configurado (só fora de produção): chave aleatória por processo, nunca um valor público.
    # Efeito: os tokens de acesso deixam de valer a cada reinício; defina JWT_SECRET para fixar.
    SECRET_KEY: str = _secret_key or secrets.token_urlsafe(48)
    ALGORITHM: str = os.getenv("JWT_ALGORITHM", "HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "15"))
    REFRESH_TOKEN_EXPIRE_DAYS: int = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))
    PASSWORD_RESET_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("PASSWORD_RESET_TOKEN_EXPIRE_MINUTES", "60"))

    # --- Bloqueio de Login por Tentativas ---
    MAX_LOGIN_ATTEMPTS: int = int(os.getenv("MAX_LOGIN_ATTEMPTS", "5"))
    LOGIN_ATTEMPTS_WINDOW_MINUTES: int = int(os.getenv("LOGIN_ATTEMPTS_WINDOW_MINUTES", "15"))

    # X-Forwarded-For só é confiável atrás de um proxy que o reescreve (a Vercel faz isso).
    # Fora dela qualquer cliente forja o header; ative com TRUST_FORWARDED_FOR=1 só atrás de proxy próprio.
    TRUST_FORWARDED_FOR: bool = (
        os.getenv("VERCEL") == "1"
        or os.getenv("TRUST_FORWARDED_FOR", "").strip().lower() in ("1", "true", "sim")
    )

    # --- Banco de dados ---
    PG_DSN: str = os.getenv("PG_DSN", os.getenv("DATABASE_URL", ""))
    if ENVIRONMENT.lower() == "production" and not PG_DSN:
        raise RuntimeError("PG_DSN or DATABASE_URL must be configured in production.")

    # --- CORS ---
    _cors_origins: str = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:3000,http://localhost:5173",
    )
    CORS_ORIGINS: list[str] = [
        origin.strip() for origin in _cors_origins.split(",") if origin.strip()
    ]
    if ENVIRONMENT.lower() == "production" and not CORS_ORIGINS:
        raise RuntimeError("CORS_ORIGINS must be configured in production.")
    if ENVIRONMENT.lower() == "production" and "*" in CORS_ORIGINS:
        raise RuntimeError("CORS_ORIGINS must list explicit production origins.")

    # --- E-mail / SMTP ---
    SMTP_HOST: str = os.getenv("SMTP_HOST", "")
    SMTP_PORT: int = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USER: str = os.getenv("SMTP_USER", "")
    SMTP_PASSWORD: str = os.getenv("SMTP_PASSWORD", "")
    SMTP_FROM_EMAIL: str = os.getenv("SMTP_FROM_EMAIL", "noreply@nexus2.com.br")
    # Vazio = nome da plataforma configurado pelo Console.
    SMTP_FROM_NAME: str = os.getenv("SMTP_FROM_NAME", "")

    # --- Pagamentos (Financeiro & Logistica) ---
    # Ambiente dos gateways usado nas novas cobrancas: sandbox | producao.
    PAYMENT_ENV: str = os.getenv("PAYMENT_ENV", "sandbox").strip().lower()
    if PAYMENT_ENV not in ("sandbox", "producao"):
        raise RuntimeError("PAYMENT_ENV deve ser 'sandbox' ou 'producao'.")
    # Chave Fernet que criptografa as credenciais em gateways_config. Nao e
    # exigida no import para nao derrubar o deploy; a falha ocorre no uso.
    PAYMENT_SECRETS_KEY: str = os.getenv("PAYMENT_SECRETS_KEY", "")
    # URL publica da API (base das URLs de webhook dos gateways).
    PUBLIC_API_URL: str = os.getenv("PUBLIC_API_URL", "").rstrip("/")
    # Segredo exigido pelos endpoints de cron (Vercel Cron).
    CRON_SECRET: str = os.getenv("CRON_SECRET", "")

    # --- Chat ---
    # Token read-write de um Blob store PÚBLICO separado, só para anexos do chat
    # (URLs com caminho aleatório, entregues apenas aos membros da conversa).
    # Sem token, os anexos ficam em disco local (desenvolvimento).
    CHAT_BLOB_READ_WRITE_TOKEN: str = os.getenv("CHAT_BLOB_READ_WRITE_TOKEN", "")

    # --- Aulas ao vivo ---
    # Segredo compartilhado com o nexus-relay (assina o token curto da transmissão).
    # Sem ele, o estúdio funciona mas não transmite.
    RELAY_SECRET: str = os.getenv("RELAY_SECRET", "")
    # URL pública do WebSocket do relay (ex.: wss://relay.exemplo.com/ingest).
    RELAY_PUBLIC_URL: str = os.getenv("RELAY_PUBLIC_URL", "").strip()
    # Agendamento no YouTube (canal da escola, conectado pelo admin via OAuth do Google).
    # Credenciais de um cliente OAuth "Aplicativo da Web" com a YouTube Data API v3 ativada.
    YOUTUBE_CLIENT_ID: str = os.getenv("YOUTUBE_CLIENT_ID", "").strip()
    YOUTUBE_CLIENT_SECRET: str = os.getenv("YOUTUBE_CLIENT_SECRET", "").strip()
    # URI de redirecionamento cadastrada no Google; padrão: {PUBLIC_API_URL}/ao-vivo/youtube/callback.
    YOUTUBE_REDIRECT_URI: str = os.getenv("YOUTUBE_REDIRECT_URI", "").strip()
    # Chave Fernet que cifra o refresh token do canal no banco.
    YOUTUBE_TOKEN_KEY: str = os.getenv("YOUTUBE_TOKEN_KEY", "").strip()

    # --- Instalação (white-label gerenciado pelo Console) ---
    # Identificador desta instalação no Console; entra na mensagem assinada, então uma
    # requisição assinada para um cliente não vale para outro.
    INSTALACAO_ID: str = os.getenv("INSTALACAO_ID", "").strip()
    # Chave pública Ed25519 do Console (base64 dos 32 bytes ou PEM). Sem ela, a instalação
    # não aceita alterações de configuração (usa a config gravada ou o padrão embutido).
    CONSOLE_PUBLIC_KEY: str = os.getenv("CONSOLE_PUBLIC_KEY", "").strip()
    # Licença de uso emitida pelo Console. Com "1", a plataforma avisa perto do vencimento e
    # suspende o acesso depois da carência. Sem a variável (instalação original), nunca bloqueia.
    LICENCA_OBRIGATORIA: bool = os.getenv("LICENCA_OBRIGATORIA", "").strip().lower() in ("1", "true", "sim")
    # Versão do código publicada (o Console mostra e compara entre clientes).
    APP_VERSION: str = os.getenv("APP_VERSION", os.getenv("VERCEL_GIT_COMMIT_SHA", "dev"))[:40]

settings = Settings()
