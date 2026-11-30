import pytest

from console.seguranca import (
    cifrar, codigo_totp, conferir_senha, conferir_totp, decifrar, emitir_sessao, hash_senha, ler_sessao,
    novo_segredo_totp, uri_totp,
)

# RFC 6238, apêndice B (SHA-1, segredo "12345678901234567890"): T=59 -> 94287082 (8 dígitos).
SEGREDO_RFC = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"


def test_totp_segue_a_rfc_6238():
    assert codigo_totp(SEGREDO_RFC, 59) == "287082"
    assert codigo_totp(SEGREDO_RFC, 1111111109) == "081804"


def test_totp_aceita_um_passo_de_diferenca_e_recusa_reuso():
    segredo = novo_segredo_totp()
    agora = 1_800_000_000
    passo = conferir_totp(segredo, codigo_totp(segredo, agora), 0, instante=agora)
    assert passo == agora // 30
    # O mesmo código (mesmo passo) não serve de novo.
    assert conferir_totp(segredo, codigo_totp(segredo, agora), passo, instante=agora) is None
    # Relógio 30 s atrasado ainda vale; 90 s não.
    assert conferir_totp(segredo, codigo_totp(segredo, agora - 30), 0, instante=agora) is not None
    assert conferir_totp(segredo, codigo_totp(segredo, agora - 90), 0, instante=agora) is None
    assert conferir_totp(segredo, "12a456", 0, instante=agora) is None


def test_uri_totp_para_app_autenticador():
    uri = uri_totp("ABCDEF", "ana@exemplo.com")
    assert uri.startswith("otpauth://totp/NEXUS%20Console:ana%40exemplo.com?secret=ABCDEF")


def test_senhas():
    with pytest.raises(ValueError):
        hash_senha("curta")
    h = hash_senha("uma senha bem longa")
    assert conferir_senha("uma senha bem longa", h)
    assert not conferir_senha("outra senha qualquer", h)
    assert not conferir_senha("qualquer", None)


def test_sessao_assinada_e_segredos_cifrados():
    token, _ = emitir_sessao("op-1", 3)
    assert ler_sessao(token) == ("op-1", 3)
    assert ler_sessao(token[:-2] + "xx") is None
    assert ler_sessao(None) is None
    cifrado = cifrar("https://api.vercel.com/v1/integrations/deploy/abc")
    assert "vercel" not in cifrado
    assert decifrar(cifrado).endswith("/abc")
