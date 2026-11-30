"""scripts/migrar.py é autocontido (o Console usa uma cópia), mas o que ele grava tem de ser aceito
pelo NEXUS: hash da senha do admin e hash do token de convite."""
import hashlib
import importlib
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
migrar = importlib.import_module("scripts.migrar")


def test_hash_de_senha_do_migrar_e_aceito_pelo_login():
    from app.core.security import _hasher, verify_password

    hash_ = migrar._HASHER.hash("Senha#Inicial2026")
    assert verify_password("Senha#Inicial2026", hash_, "argon2id")[0]
    for campo in ("time_cost", "memory_cost", "parallelism", "hash_len", "type"):
        assert getattr(migrar._HASHER, campo) == getattr(_hasher, campo), campo


def test_token_de_convite_usa_o_mesmo_hash_do_nexus():
    from app.core.security import hash_token

    assert hash_token("abc") == hashlib.sha256(b"abc").hexdigest()


def test_permissoes_do_admin_iguais_as_do_create_admin():
    from scripts import create_admin

    assert create_admin.PERMISSOES_ADMIN == migrar.PERMISSOES_ADMIN
    assert create_admin.criar_admin_convidado is migrar.criar_admin_convidado
