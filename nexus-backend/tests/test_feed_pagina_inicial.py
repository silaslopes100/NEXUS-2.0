"""Posts do feed na página inicial pública: só o Admin escolhe o destino; o visitante só lê."""
from datetime import datetime, timezone

import pytest
from fastapi import HTTPException
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.modules.auth.schemas import PerfilResponse, UserResponse
from app.modules.comunicacao.repository import set_comunicacao_repository
from app.modules.comunicacao.schemas import PostIn
from app.modules.comunicacao.service import ComunicacaoService


def _user(perfil: str) -> UserResponse:
    return UserResponse(id="u1", nome="U", perfil=PerfilResponse(id=f"p-{perfil}", nome=perfil), permissoes=[])


def test_so_o_admin_escolhe_o_destino_e_a_edicao_de_outro_perfil_mantem_o_atual():
    s = ComunicacaoService(repo=None)  # _dados_post não usa o repositório
    pedido = PostIn(conteudo_html="<p>Oi</p>", destino="pagina_inicial")
    assert s._dados_post(_user("admin"), pedido)["destino"] == "pagina_inicial"
    assert s._dados_post(_user("professor"), pedido)["destino"] == "feed"
    assert s._dados_post(_user("professor"), PostIn(conteudo_html="<p>x</p>"), "ambos")["destino"] == "ambos"


class _RepoPublico:
    def __init__(self, n: int):
        base = datetime(2026, 12, 1, tzinfo=timezone.utc)
        self.rows = [{"id": f"00000000-0000-0000-0000-00000000000{i}", "conteudo_html": f"<p>Post {i}</p>",
                      "fixado": False, "criado_em": base.replace(day=9 - i), "autor_nome": "Secretaria",
                      "autor_perfil": "Admin"}
                     for i in range(n)]

    def listar_posts_publicos(self, cursor, limite):
        rows = self.rows
        if cursor:
            rows = [r for r in rows if (int(r["fixado"]), r["criado_em"], r["id"]) < cursor]
        return rows[:limite]

    def foto_autor_publico(self, post_id):
        return "a" * 32 + ".jpg" if post_id == self.rows[0]["id"] else None

    def midias_e_links(self, ids):
        return ({i: [{"tipo": "imagem", "url": "https://x.public.blob.vercel-storage.com/feed/a.jpg"}] for i in ids},
                {i: [] for i in ids})


@pytest.mark.asyncio
async def test_feed_publico_sem_login_pagina_e_traz_midias():
    set_comunicacao_repository(_RepoPublico(3))
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
            p1 = (await c.get("/comunicacao/feed/publico", params={"limite": 2})).json()
            assert [i["conteudo_html"] for i in p1["itens"]] == ["<p>Post 0</p>", "<p>Post 1</p>"]
            assert p1["itens"][0]["midias"][0]["tipo"] == "imagem" and "curtido_por_mim" not in p1["itens"][0]
            assert p1["itens"][0]["autor_perfil"] == "Admin"
            p2 = (await c.get("/comunicacao/feed/publico", params={"limite": 2, "cursor": p1["proximo_cursor"]})).json()
            assert [i["conteudo_html"] for i in p2["itens"]] == ["<p>Post 2</p>"] and p2["proximo_cursor"] is None
    finally:
        set_comunicacao_repository(None)


@pytest.mark.asyncio
async def test_foto_do_autor_so_sai_para_post_da_pagina_inicial(monkeypatch):
    from app.modules.alunos import perfil as perfil_aluno

    async def _ler(arquivo):
        if not arquivo:
            raise HTTPException(status_code=404)
        return b"jpg"

    monkeypatch.setattr(perfil_aluno, "_read_photo", _ler)
    repo = _RepoPublico(2)
    set_comunicacao_repository(repo)
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://t") as c:
            ok = await c.get(f"/comunicacao/feed/publico/{repo.rows[0]['id']}/foto-autor")
            assert ok.status_code == 200 and ok.content == b"jpg" and ok.headers["content-type"] == "image/jpeg"
            fora = await c.get(f"/comunicacao/feed/publico/{repo.rows[1]['id']}/foto-autor")
            assert fora.status_code == 404
    finally:
        set_comunicacao_repository(None)
