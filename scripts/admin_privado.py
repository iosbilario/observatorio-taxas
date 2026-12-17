"""admin_privado.py — destino privado dos JSONs da admin (Cloudflare KV).

Transição do caminho B (17/12/2026): a admin sai do GitHub Pages para
admin.observatoriodetaxas.tec.br, atrás do Cloudflare Access, e os coletores
deixam de commitar stats/backlinks no repositório público.

Sem ADMIN_MODO_PRIVADO=1, nada muda: os coletores gravam data/ e docs/data/
como sempre. Com o modo ligado, o JSON vai para o KV do Cloudflare e nenhum
arquivo público é gravado. Se faltar credencial, falha segura: avisa e não
grava público, para o modo privado nunca vazar por engano de configuração.

Credenciais só por variável de ambiente (secrets do GitHub Actions):
  CLOUDFLARE_ACCOUNT_ID, CLOUDFLARE_KV_NAMESPACE_ID, CLOUDFLARE_API_TOKEN
O token precisa só de permissão de escrita/leitura no namespace KV da admin.
Nunca é impresso nem gravado.
"""

from __future__ import annotations

import json
import os
import sys

import requests

API = "https://api.cloudflare.com/client/v4"
TIMEOUT = 30


def modo_privado() -> bool:
    return os.environ.get("ADMIN_MODO_PRIVADO", "").strip() == "1"


def _credenciais() -> tuple[str, str, str] | None:
    conta = os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip()
    ns = os.environ.get("CLOUDFLARE_KV_NAMESPACE_ID", "").strip()
    token = os.environ.get("CLOUDFLARE_API_TOKEN", "").strip()
    if conta and ns and token:
        return conta, ns, token
    return None


def _url(chave: str) -> str | None:
    cred = _credenciais()
    if not cred:
        return None
    conta, ns, _ = cred
    return f"{API}/accounts/{conta}/storage/kv/namespaces/{ns}/values/{chave}"


def gravar(chave: str, payload) -> bool:
    """PUT do JSON no KV. True se gravou; False com aviso se não deu."""
    url = _url(chave)
    if url is None:
        print("[aviso] ADMIN_MODO_PRIVADO=1 sem credenciais do Cloudflare "
              "(CLOUDFLARE_ACCOUNT_ID, CLOUDFLARE_KV_NAMESPACE_ID, "
              "CLOUDFLARE_API_TOKEN): nada gravado, nem no KV nem no "
              "repositório público.", file=sys.stderr)
        return False
    _, _, token = _credenciais()
    try:
        resp = requests.put(
            url,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Authorization": f"Bearer {token}",
                     "Content-Type": "application/json"},
            timeout=TIMEOUT,
        )
        resp.raise_for_status()
    except Exception as exc:  # noqa: BLE001 — sem a exceção crua com headers
        print(f"[aviso] falha ao gravar '{chave}' no KV privado "
              f"({type(exc).__name__}): nada gravado no público.",
              file=sys.stderr)
        return False
    print(f"[info] '{chave}' gravado no KV privado da admin.")
    return True


def ler(chave: str):
    """GET do JSON do KV, ou None se ausente/ilegível/sem credencial."""
    url = _url(chave)
    if url is None:
        return None
    _, _, token = _credenciais()
    try:
        resp = requests.get(
            url, headers={"Authorization": f"Bearer {token}"}, timeout=TIMEOUT)
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        return resp.json()
    except Exception:  # noqa: BLE001 — anterior ilegível vira "nada"
        return None
