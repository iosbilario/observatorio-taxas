"""admin_privado.py — destino privado dos JSONs da admin (Cloudflare KV).

Migração concluída em 17/12/2026: a admin roda em
admin.observatoriodetaxas.tec.br (Worker + KV + login do GitHub) e os
coletores gravam só no KV, sem commitar stats/backlinks no repositório
público. Modo privado é o padrão; ADMIN_MODO_PRIVADO=0 volta ao público
(só para emergência local).

Sem token do Cloudflare e sem editar workflow: o coletor apresenta ao
Worker a credencial que já tem no step (token do GoatCounter para stats,
chave do Bing para backlinks) e o Worker valida na fonte antes de gravar
no KV. O valor nunca é impresso nem gravado. Se a gravação falhar, falha
segura: avisa e não grava público.
"""

from __future__ import annotations

import json
import os
import sys

import requests

BASE = os.environ.get(
    "ADMIN_COLETA_URL", "https://admin.observatoriodetaxas.tec.br").rstrip("/")
TIMEOUT = 30


def modo_privado() -> bool:
    return os.environ.get("ADMIN_MODO_PRIVADO", "1").strip() != "0"


def _cabecalhos(chave: str) -> dict | None:
    goat = os.environ.get("GOATCOUNTER_TOKEN", "").strip()
    bing = os.environ.get("BING_WEBMASTER_API_KEY", "").strip()
    # Escrita: stats só com GoatCounter, backlinks só com Bing.
    # Leitura (anterior/cruzamento): qualquer uma das duas serve.
    if chave == "stats" and goat:
        return {"X-Coleta-Fonte": "goatcounter", "X-Coleta-Token": goat}
    if chave == "backlinks" and bing:
        return {"X-Coleta-Fonte": "bing", "X-Coleta-Token": bing}
    if goat:
        return {"X-Coleta-Fonte": "goatcounter", "X-Coleta-Token": goat}
    if bing:
        return {"X-Coleta-Fonte": "bing", "X-Coleta-Token": bing}
    return None


def gravar(chave: str, payload) -> bool:
    """POST do JSON para o Worker gravar no KV. True se gravou."""
    cab = _cabecalhos(chave)
    if cab is None:
        print("[aviso] sem credencial de coleta para a admin privada: "
              "nada gravado, nem no KV nem no repositório público.",
              file=sys.stderr)
        return False
    try:
        resp = requests.post(
            f"{BASE}/api/coleta/{chave}",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={**cab, "Content-Type": "application/json"},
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
    """GET do JSON anterior no KV, ou None se ausente/ilegível."""
    cab = _cabecalhos(chave)
    if cab is None:
        return None
    try:
        resp = requests.get(f"{BASE}/api/coleta/{chave}", headers=cab,
                            timeout=TIMEOUT)
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        return resp.json()
    except Exception:  # noqa: BLE001 — anterior ilegível vira "nada"
        return None
