"""Cópia dos arquivos da carga inicial (Vercel Blob simulado com httpx.MockTransport)."""
from __future__ import annotations

import httpx
import pytest

from console import arquivos_carga, blob, provedores
from console.provedores import ErroProvedor, VercelApi

ORIGEM = "vercel_blob_rw_OrigemStore1_segredo"
DESTINO = "vercel_blob_rw_DestinoStore2_segredo"
DESTINO_PUB = "vercel_blob_rw_PublicoStore3_segredo"


class BlobFalso:
    """Stores em memória: {host: {pathname: bytes}}; confere o token de cada store."""

    def __init__(self):
        self.stores = {blob.host(ORIGEM, "private"): {}, blob.host(DESTINO, "private"): {},
                       blob.host(DESTINO_PUB, "public"): {}, "antigo.public.blob.vercel-storage.com": {}}
        self.tokens = {blob.store_id(t): t for t in (ORIGEM, DESTINO, DESTINO_PUB)}
        self.envios = []

    def __call__(self, req: httpx.Request) -> httpx.Response:
        if req.url.host == "vercel.com":
            token = req.headers["authorization"].removeprefix("Bearer ")
            loja = blob.store_id(token)
            if req.method == "PUT":
                acesso = req.headers["x-vercel-blob-access"]
                host = f"{loja}.{acesso}{blob.DOMINIO}"
                caminho = req.url.params["pathname"]
                self.stores[host][caminho] = req.content
                self.envios.append((host, caminho, req.headers.get("x-content-type")))
                return httpx.Response(200, json={"url": f"https://{host}/{caminho}"})
            alvo = httpx.URL(req.url.params["url"])
            return httpx.Response(200 if alvo.path.lstrip("/") in self.stores[alvo.host] else 404, json={})
        store = self.stores.get(req.url.host)
        if store is None:
            return httpx.Response(404)
        if ".private." in req.url.host:
            esperado = self.tokens[req.url.host.split(".")[0]]
            if req.headers.get("authorization") != f"Bearer {esperado}":
                return httpx.Response(403)
        caminho = req.url.path.lstrip("/")
        return httpx.Response(200, content=store[caminho]) if caminho in store else httpx.Response(404)


@pytest.fixture
def falso(monkeypatch):
    f = BlobFalso()
    monkeypatch.setattr(provedores, "transporte_para_testes", httpx.MockTransport(f))
    return f


TOKENS = arquivos_carga.Tokens(ORIGEM, DESTINO, DESTINO_PUB)


def test_store_id_e_urls():
    assert blob.store_id(ORIGEM) == "origemstore1"
    assert blob.url_de(ORIGEM, "academic_materials/a b.pdf", "private") == \
        "https://origemstore1.private.blob.vercel-storage.com/academic_materials/a%20b.pdf"
    with pytest.raises(blob.ErroBlob):
        blob.store_id("token-qualquer")


@pytest.mark.asyncio
async def test_material_vai_para_o_store_privado_do_destino_com_a_mesma_chave(falso):
    chave = "academic_materials/" + "a" * 32 + ".pdf"
    falso.stores[blob.host(ORIGEM, "private")][chave] = b"%PDF apostila"
    await arquivos_carga.copiar_um({"tipo": "material", "id": "1", "pathname": chave, "mime": "application/pdf"},
                                   TOKENS, "dsn-nao-usado")
    assert falso.stores[blob.host(DESTINO, "private")][chave] == b"%PDF apostila"
    assert falso.envios == [(blob.host(DESTINO, "private"), chave, "application/pdf")]


@pytest.mark.asyncio
async def test_material_que_ja_existe_no_destino_nao_e_copiado_de_novo(falso):
    chave = "academic_materials/" + "b" * 32 + ".pdf"
    falso.stores[blob.host(DESTINO, "private")][chave] = b"ja estava"
    await arquivos_carga.copiar_um({"tipo": "material", "id": "1", "pathname": chave}, TOKENS, "dsn-nao-usado")
    assert falso.envios == []


@pytest.mark.asyncio
async def test_arquivo_com_problema_vira_aviso_e_nao_para_os_outros(falso):
    boa = "academic_materials/" + "c" * 32 + ".pdf"
    falso.stores[blob.host(ORIGEM, "private")][boa] = b"ok"
    fila = [{"tipo": "material", "id": "1", "pathname": "academic_materials/" + "d" * 32 + ".pdf"},
            {"tipo": "material", "id": "2", "pathname": boa}]
    avisos = []
    r = await arquivos_carga.processar(fila, TOKENS, "dsn-nao-usado", 30,
                                       lambda m, nivel="info": avisos.append((nivel, m)))
    assert r == {"feitos": 1, "falhas": 1} and fila == []
    assert avisos[0][0] == "aviso" and "não encontrado na origem" in avisos[0][1]
    assert boa in falso.stores[blob.host(DESTINO, "private")]


@pytest.mark.asyncio
async def test_processa_em_lotes_por_tempo(falso):
    fila = [{"tipo": "material", "id": str(i), "pathname": f"academic_materials/{i:032x}.pdf"} for i in range(3)]
    for f in fila:
        falso.stores[blob.host(ORIGEM, "private")][f["pathname"]] = b"x"
    r = await arquivos_carga.processar(fila, TOKENS, "dsn-nao-usado", 0, lambda *_: None)
    assert r["feitos"] == 0 and len(fila) == 3  # sem orçamento, não processa nada e a fila fica para a próxima


def test_precisa():
    assert arquivos_carga.precisa([{"tipo": "material"}]) == {"privado": True, "publico": False}
    assert arquivos_carga.precisa([{"tipo": "anexo"}, {"tipo": "capa"}]) == {"privado": False, "publico": True}


# ------------------------------------------------------------------ tokens do destino na Vercel


def _vercel(envs, valores):
    def responder(req: httpx.Request) -> httpx.Response:
        if req.url.path.endswith("/env"):
            return httpx.Response(200, json={"envs": envs})
        return httpx.Response(200, json={"value": valores[req.url.path.rsplit("/", 1)[-1]]})
    return httpx.MockTransport(responder)


@pytest.mark.asyncio
async def test_le_variavel_de_producao_decifrada(monkeypatch):
    monkeypatch.setattr(provedores, "transporte_para_testes", _vercel(
        [{"id": "e1", "key": "BLOB_READ_WRITE_TOKEN", "type": "encrypted", "target": ["preview"]},
         {"id": "e2", "key": "BLOB_READ_WRITE_TOKEN", "type": "encrypted", "target": ["production", "preview"]}],
        {"e1": "preview", "e2": DESTINO}))
    api = VercelApi("tok")
    assert await api.ler_env("prj", "BLOB_READ_WRITE_TOKEN") == DESTINO
    assert await api.ler_env("prj", "OUTRA") is None


@pytest.mark.asyncio
async def test_variavel_sensitive_explica_o_que_fazer(monkeypatch):
    monkeypatch.setattr(provedores, "transporte_para_testes", _vercel(
        [{"id": "e1", "key": "CHAT_BLOB_READ_WRITE_TOKEN", "type": "sensitive", "target": ["production"]}], {}))
    with pytest.raises(ErroProvedor, match="Sensitive"):
        await VercelApi("tok").ler_env("prj", "CHAT_BLOB_READ_WRITE_TOKEN")
