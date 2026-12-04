"""Cópia dos arquivos da carga inicial: da base atual do NEXUS para a instalação do cliente.

A carga (``console.carga``) copia os registros; os arquivos ficam nos stores do Vercel Blob da origem:

- **Materiais** (``disciplina_conteudos.arquivo_storage_key``, ``academic_materials/...``): store PRIVADO.
  Vão para o store privado do destino com a MESMA chave; o registro não muda.
- **Anexos do AVA** (``ava_aula_itens``: ``arquivo_pathname`` ``ava/...`` + ``url``) e **capas**
  (``ava_disciplina_config.capa_url``, ``ava_aulas.capa_url``): store PÚBLICO. Vão para o store público do
  destino no mesmo caminho, e a URL gravada passa a ser a do destino.

A fila é montada uma vez a partir do banco do destino e processada em lotes por tempo (cabe no limite de
uma função); um arquivo com problema vira aviso e não impede os outros. Repetir é seguro: anexos e capas
já no destino não entram na fila, e materiais que já existem no destino são pulados.
"""
from __future__ import annotations

import time
from contextlib import closing
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional

import psycopg2

from console import blob

# (tabela, coluna-chave, coluna da URL) das capas no store público.
_CAPAS = [("ava_disciplina_config", "disciplina_id", "capa_url"), ("ava_aulas", "id", "capa_url")]


@dataclass
class Tokens:
    origem_privado: Optional[str]
    destino_privado: Optional[str]
    destino_publico: Optional[str]


def montar_fila(origem_dsn: str, destino_dsn: str, destino_publico_host: Optional[str]) -> List[Dict[str, Any]]:
    """Arquivos a copiar: materiais vindos da origem e anexos/capas que ainda apontam para outro store."""
    fila: List[Dict[str, Any]] = []
    with closing(psycopg2.connect(destino_dsn)) as d, d.cursor() as cur:
        cur.execute("SELECT id::text, arquivo_storage_key, arquivo_mime_type FROM disciplina_conteudos "
                    "WHERE arquivo_storage_key IS NOT NULL ORDER BY criado_em, id")
        materiais = cur.fetchall()
        fora = f"https://{destino_publico_host}/%" if destino_publico_host else "-"
        cur.execute("SELECT id::text, arquivo_pathname, url, arquivo_mime FROM ava_aula_itens "
                    "WHERE arquivo_pathname IS NOT NULL AND url LIKE 'https://%%' AND url NOT LIKE %s ORDER BY id",
                    (fora,))
        anexos = cur.fetchall()
        capas = []
        for tabela, chave, coluna in _CAPAS:
            cur.execute(f"SELECT {chave}::text, {coluna} FROM {tabela} "  # noqa: S608 - nomes fixos
                        f"WHERE {coluna} LIKE 'https://%%.public.blob.vercel-storage.com/%%' AND {coluna} NOT LIKE %s",
                        (fora,))
            capas += [(tabela, chave, coluna, r[0], r[1]) for r in cur.fetchall()]

    # Materiais: só os que vieram da origem (não os enviados direto na instalação nova).
    if materiais:
        with closing(psycopg2.connect(origem_dsn)) as o, o.cursor() as cur:
            cur.execute("SELECT arquivo_storage_key FROM disciplina_conteudos WHERE arquivo_storage_key = ANY(%s)",
                        ([m[1] for m in materiais],))
            da_origem = {r[0] for r in cur.fetchall()}
        fila += [{"tipo": "material", "id": i, "pathname": k, "mime": mime} for i, k, mime in materiais if k in da_origem]
    fila += [{"tipo": "anexo", "id": i, "pathname": p, "url": u, "mime": mime} for i, p, u, mime in anexos]
    fila += [{"tipo": "capa", "tabela": t, "chave": ch, "coluna": col, "id": i, "pathname": blob.pathname_da_url(u), "url": u}
             for t, ch, col, i, u in capas]
    return fila


def precisa(fila: List[Dict[str, Any]]) -> Dict[str, bool]:
    return {"privado": any(f["tipo"] == "material" for f in fila),
            "publico": any(f["tipo"] != "material" for f in fila)}


async def copiar_um(item: Dict[str, Any], tokens: Tokens, destino_dsn: str) -> None:
    if item["tipo"] == "material":
        if await blob.existe(tokens.destino_privado, item["pathname"], "private"):
            return
        origem = blob.url_de(tokens.origem_privado, item["pathname"], "private")
        conteudo = await blob.baixar(origem, tokens.origem_privado)
        await blob.enviar(tokens.destino_privado, item["pathname"], conteudo, "private", item.get("mime"))
        return

    conteudo = await blob.baixar(item["url"])
    nova = await blob.enviar(tokens.destino_publico, item["pathname"], conteudo, "public", item.get("mime"))
    with closing(psycopg2.connect(destino_dsn)) as d, d.cursor() as cur:
        if item["tipo"] == "anexo":
            cur.execute("UPDATE ava_aula_itens SET url = %s, atualizado_em = now() WHERE id = %s", (nova, item["id"]))
        else:
            cur.execute(f"UPDATE {item['tabela']} SET {item['coluna']} = %s WHERE {item['chave']} = %s",  # noqa: S608
                        (nova, item["id"]))
        d.commit()


async def processar(fila: List[Dict[str, Any]], tokens: Tokens, destino_dsn: str, orcamento_s: float,
                    log: Callable[..., None]) -> Dict[str, int]:
    """Copia da fila (removendo o que processou) até acabar ou passar do orçamento de tempo."""
    inicio, feitos, falhas = time.monotonic(), 0, 0
    while fila and time.monotonic() - inicio < orcamento_s:
        item = fila.pop(0)
        try:
            await copiar_um(item, tokens, destino_dsn)
            feitos += 1
        except (blob.ErroBlob, psycopg2.Error) as exc:
            falhas += 1
            log(f"Arquivo {item['pathname']} ({item['tipo']}) não copiado: {exc}", "aviso")
    return {"feitos": feitos, "falhas": falhas}
