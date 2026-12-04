"""Configuração do Console (variáveis de ambiente)."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=False)


class Config:
    def __init__(self) -> None:
        self.ambiente = os.getenv("CONSOLE_AMBIENTE", "desenvolvimento").strip().lower()
        self.producao = self.ambiente == "producao"
        self.database_url = os.getenv("CONSOLE_DATABASE_URL", "").strip()
        # Segredo das sessões (JWT no cookie). Obrigatório em produção.
        self.jwt_segredo = os.getenv("CONSOLE_JWT_SECRET", "").strip()
        # Chave Fernet para segredos guardados no banco (TOTP dos operadores, deploy hooks).
        self.segredos_chave = os.getenv("CONSOLE_SECRETS_KEY", "").strip()
        # Chave PRIVADA Ed25519 (base64 dos 32 bytes): assina as requisições às instalações.
        self.chave_privada = os.getenv("CONSOLE_PRIVATE_KEY", "").strip()
        self.sessao_horas = int(os.getenv("CONSOLE_SESSAO_HORAS", "8"))
        self.max_tentativas_login = int(os.getenv("CONSOLE_MAX_TENTATIVAS_LOGIN", "5"))
        self.janela_tentativas_min = int(os.getenv("CONSOLE_JANELA_TENTATIVAS_MIN", "15"))

        # --- Provisionamento e atualização dos clientes (Fase 4) ---
        self.neon_token = os.getenv("CONSOLE_NEON_API_KEY", "").strip()
        self.neon_org_id = os.getenv("CONSOLE_NEON_ORG_ID", "").strip() or None
        self.neon_regiao = os.getenv("CONSOLE_NEON_REGIAO", "aws-sa-east-1").strip()
        self.neon_pg_versao = int(os.getenv("CONSOLE_NEON_PG_VERSAO", "18"))
        self.vercel_token = os.getenv("CONSOLE_VERCEL_TOKEN", "").strip()
        self.vercel_team_id = os.getenv("CONSOLE_VERCEL_TEAM_ID", "").strip() or None
        # Repositório do NEXUS no GitHub ("dono/repositorio") ligado aos projetos dos clientes.
        self.git_repositorio = os.getenv("CONSOLE_GIT_REPO", "").strip()
        self.git_ref = os.getenv("CONSOLE_GIT_REF", "main").strip()
        # Commit publicado do próprio Console: os clientes recebem exatamente esta versão do NEXUS
        # (mesmo código e mesmas migrações que o Console carrega em console/nexus_db).
        self.versao = os.getenv("CONSOLE_VERSAO", os.getenv("VERCEL_GIT_COMMIT_SHA", "")).strip()
        self.framework_api = os.getenv("CONSOLE_VERCEL_FRAMEWORK_API", "fastapi").strip() or None
        self.framework_front = os.getenv("CONSOLE_VERCEL_FRAMEWORK_FRONT", "vite").strip() or None
        # Segredo do cron que avança tarefas em andamento (Vercel Cron: Authorization: Bearer <segredo>).
        # A Vercel Cron envia "Authorization: Bearer <CRON_SECRET>" (nome fixo da variável).
        self.cron_segredo = os.getenv("CRON_SECRET", "").strip()

        # --- Carga inicial (rollout por polo) ---
        # Base atual do NEXUS (PostgreSQL), lida só para copiar polo/escolas/usuários e cursos/disciplinas
        # para o banco novo do cliente na implantação. Use, de preferência, um usuário só de leitura.
        self.nexus_origem_dsn = os.getenv("CONSOLE_NEXUS_ORIGEM_DSN", "").strip()
        # Token do Blob PRIVADO da base atual (BLOB_READ_WRITE_TOKEN do projeto da API atual): lê os arquivos dos
        # materiais para copiá-los à instalação do cliente. Os anexos do AVA (store público) são lidos pela URL.
        self.nexus_origem_blob_token = os.getenv("CONSOLE_NEXUS_ORIGEM_BLOB_TOKEN", "").strip()

        # --- Licença de uso e cobrança das escolas (conta Asaas da equipe do NEXUS) ---
        self.asaas_token = os.getenv("CONSOLE_ASAAS_API_KEY", "").strip()
        self.asaas_ambiente = os.getenv("CONSOLE_ASAAS_AMBIENTE", "sandbox").strip().lower()
        # Token que o Asaas envia no cabeçalho asaas-access-token (definido ao cadastrar o webhook).
        self.asaas_webhook_token = os.getenv("CONSOLE_ASAAS_WEBHOOK_TOKEN", "").strip()

        if self.producao:
            faltando = [
                nome for nome, valor in (
                    ("CONSOLE_DATABASE_URL", self.database_url),
                    ("CONSOLE_JWT_SECRET", self.jwt_segredo),
                    ("CONSOLE_SECRETS_KEY", self.segredos_chave),
                    ("CONSOLE_PRIVATE_KEY", self.chave_privada),
                ) if not valor
            ]
            if faltando:
                raise RuntimeError(f"Configure em produção: {', '.join(faltando)}")
            if len(self.jwt_segredo) < 32:
                raise RuntimeError("CONSOLE_JWT_SECRET deve ter pelo menos 32 caracteres.")


config = Config()
