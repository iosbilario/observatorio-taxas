"""Backup das contagens de reações e de plays da narração.

    python scripts/backup_reacoes.py

As contagens vivem só no KV ``observatorio-reacoes`` da Cloudflare,
lido pelo Worker público em reacoes.observatoriodetaxas.tec.br e pela
admin privada. Sem cópia fora do KV, perder o namespace perde o
histórico inteiro. Este script grava um retrato versionado em
``data/reacoes-backup.json``.

Rotas de leitura, da menos privilegiada que cobre tudo para a de
recurso:

1. API de KV da Cloudflare, com ``CLOUDFLARE_API_TOKEN`` e
   ``CLOUDFLARE_ACCOUNT_ID`` do ambiente (os mesmos secrets que o
   repositório já usa no deploy da admin). É a única rota que lista
   as chaves, então é a única que enxerga ``audio:<slug>``: os plays
   não têm endpoint público de leitura, de propósito.
2. Leitura pública do próprio Worker (``GET /?slug=...`` com o
   cabeçalho ``Origin`` do site), uma chamada por notícia presente
   em ``site/noticias/``. Não usa segredo nenhum, mas só devolve as
   reações com emoji: o retrato sai marcado ``parcial`` e sem plays.

Chaves ``limite:`` são o contador de abuso (hash de IP, validade de
um minuto) e nunca entram no retrato. Se as duas rotas falharem, o
script sai com erro e não toca no arquivo anterior.
"""

from __future__ import annotations

import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

import requests

ROOT = Path(__file__).resolve().parent.parent
SAIDA = ROOT / "data" / "reacoes-backup.json"
WRANGLER = ROOT / "reacoes" / "wrangler.toml"
NOTICIAS = ROOT / "site" / "noticias"
WORKER = "https://reacoes.observatoriodetaxas.tec.br"
ORIGEM = "https://observatoriodetaxas.tec.br"
EMOJIS = ["📈", "📉", "😮", "🤔", "👏"]
API = "https://api.cloudflare.com/client/v4"


def namespace_id(texto: str | None = None) -> str:
    """Id do namespace KV lido do wrangler.toml das reações."""
    if texto is None:
        texto = WRANGLER.read_text(encoding="utf-8")
    bloco = re.search(r'binding\s*=\s*"REACOES_KV"\s*\nid\s*=\s*"([^"]+)"', texto)
    if not bloco:
        raise ValueError("namespace REACOES_KV não encontrado no wrangler.toml")
    return bloco.group(1)


def _inteiro(valor) -> int:
    try:
        return max(0, int(str(valor).strip() or 0))
    except (TypeError, ValueError):
        return 0


def montar_retrato(chaves: dict[str, object], fonte: str,
                   gerado_em: str | None = None, parcial: bool = False,
                   aviso: str | None = None,
                   inclui_reproducoes: bool = True) -> dict:
    """Monta o retrato a partir de um mapa chave do KV -> valor.

    Aceita as chaves cruas do KV (``reacao:<slug>:<emoji>`` e
    ``audio:<slug>``) e ignora qualquer outra, em especial ``limite:``.
    """
    por_slug: dict[str, dict] = {}

    def garantir(slug: str) -> dict:
        if slug not in por_slug:
            por_slug[slug] = {
                "slug": slug,
                "contagens": {emoji: 0 for emoji in EMOJIS},
                "reproducoes": 0,
            }
        return por_slug[slug]

    for chave in sorted(chaves):
        valor = _inteiro(chaves[chave])
        if chave.startswith("reacao:"):
            resto = chave[len("reacao:"):]
            slug, _, emoji = resto.rpartition(":")
            if slug and emoji in EMOJIS:
                garantir(slug)["contagens"][emoji] = valor
        elif chave.startswith("audio:"):
            slug = chave[len("audio:"):]
            if slug:
                garantir(slug)["reproducoes"] = valor

    noticias = [por_slug[slug] for slug in sorted(por_slug)]
    if not inclui_reproducoes:
        # Sem a rota que enxerga audio:, play desconhecido é null,
        # nunca zero: zero afirmaria que ninguém ouviu.
        for noticia in noticias:
            noticia["reproducoes"] = None
    retrato = {
        "gerado_em": gerado_em or datetime.now(timezone.utc).isoformat(),
        "fonte": fonte,
        "parcial": parcial,
        "total_interacoes": sum(
            sum(n["contagens"].values()) for n in noticias),
        "total_reproducoes": (
            sum(n["reproducoes"] for n in noticias)
            if inclui_reproducoes else None),
        "noticias": noticias,
    }
    if aviso:
        retrato["aviso"] = aviso
    return retrato


def ler_via_kv(conta: str, token: str, sessao=requests) -> dict[str, str]:
    """Lista e lê as chaves de reação e de áudio pela API de KV."""
    base = (f"{API}/accounts/{conta}/storage/kv/namespaces/"
            f"{namespace_id()}")
    cab = {"Authorization": f"Bearer {token}"}
    chaves: dict[str, str] = {}
    for prefixo in ("reacao:", "audio:"):
        cursor = None
        while True:
            params = {"prefix": prefixo, "limit": 1000}
            if cursor:
                params["cursor"] = cursor
            resp = sessao.get(f"{base}/keys", headers=cab, params=params,
                              timeout=30)
            resp.raise_for_status()
            corpo = resp.json()
            if not corpo.get("success", True):
                raise RuntimeError(f"API de KV recusou a listagem: {corpo.get('errors')}")
            for item in corpo.get("result") or []:
                nome = item.get("name")
                if not nome:
                    continue
                valor = sessao.get(f"{base}/values/{quote(nome, safe='')}",
                                   headers=cab, timeout=30)
                valor.raise_for_status()
                chaves[nome] = valor.text
            info = (corpo.get("result_info") or {}).get("cursor")
            cursor = info or None
            if not cursor:
                break
    return chaves


def slugs_do_repositorio() -> list[str]:
    if not NOTICIAS.is_dir():
        return []
    return sorted(p.name for p in NOTICIAS.iterdir() if p.is_dir())


def ler_via_worker(slugs: list[str], sessao=requests) -> dict[str, str]:
    """Fallback sem segredo: leitura pública, só reações."""
    chaves: dict[str, str] = {}
    for slug in slugs:
        resp = sessao.get(f"{WORKER}/", params={"slug": slug},
                          headers={"Origin": ORIGEM}, timeout=30)
        resp.raise_for_status()
        contagens = (resp.json() or {}).get("contagens") or {}
        for emoji, valor in contagens.items():
            chaves[f"reacao:{slug}:{emoji}"] = str(_inteiro(valor))
    return chaves


def main() -> int:
    conta = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
    token = os.environ.get("CLOUDFLARE_API_TOKEN", "").strip()
    retrato = None
    erro_kv = None
    if conta and token:
        try:
            retrato = montar_retrato(ler_via_kv(conta, token), fonte="api-kv")
        except Exception as exc:  # permissão, rede ou API fora do ar
            erro_kv = f"{type(exc).__name__}: {exc}"
            print(f"::warning::Leitura pela API de KV falhou ({erro_kv}); "
                  "tentando a leitura pública do Worker.", file=sys.stderr)
    else:
        erro_kv = "CLOUDFLARE_API_TOKEN/CLOUDFLARE_ACCOUNT_ID ausentes"
    if retrato is None:
        slugs = slugs_do_repositorio()
        if not slugs:
            print("Sem slugs de notícias e sem leitura de KV: nada a gravar.",
                  file=sys.stderr)
            return 1
        try:
            chaves = ler_via_worker(slugs)
        except Exception as exc:
            print(f"Backup falhou nas duas rotas. KV: {erro_kv}. "
                  f"Worker: {type(exc).__name__}: {exc}", file=sys.stderr)
            return 1
        retrato = montar_retrato(
            chaves, fonte="worker-publico", parcial=True,
            inclui_reproducoes=False,
            aviso=("Retrato parcial: a leitura pública do Worker não "
                   "expõe os plays da narração (chaves audio:), então "
                   "reproducoes e total_reproducoes ficam null. Motivo "
                   f"da queda para esta rota: {erro_kv}."))
    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    SAIDA.write_text(json.dumps(retrato, ensure_ascii=False, indent=2,
                                sort_keys=False) + "\n", encoding="utf-8")
    print(f"Backup gravado em {SAIDA.relative_to(ROOT)}: "
          f"{len(retrato['noticias'])} notícias, "
          f"{retrato['total_interacoes']} interações, "
          f"{retrato['total_reproducoes']} reproduções, "
          f"fonte={retrato['fonte']}, parcial={retrato['parcial']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
