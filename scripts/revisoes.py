#!/usr/bin/env python3
"""Revisão mais recente de cada série, a partir de data/mudancas.json.

A detecção é a mesma da página /mudancas/: o fetch.py registra, a cada
coleta que publica dados, os valores que já estavam no site e voltaram da
fonte com outro número. Aqui só lemos esse registro para mostrar o
"revisado em" ao lado do número na página do indicador.

Revisão só de formatação, como 1621 virando 1621.00, não é revisão do
valor e fica de fora. Sem revisão registrada nas coletas guardadas, a
página não ganha nota nenhuma.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FONTE = ROOT / "data" / "mudancas.json"


def _numero(v) -> float | None:
    try:
        return float(str(v).replace(",", "."))
    except (TypeError, ValueError):
        return None


def revisao_recente(codigo: int, coletas: list[dict] | None = None) -> dict | None:
    """A revisão mais recente da série, ou None.

    Devolve dict com gerado_em (quando a coleta registrou a revisão),
    data (referência revisada, dd/mm/aaaa), antes e depois (float).
    """
    if coletas is None:
        try:
            coletas = json.loads(FONTE.read_text(encoding="utf-8")).get("coletas", [])
        except (OSError, ValueError):
            return None
    for c in coletas:
        for r in c.get("revisoes", []):
            if int(r.get("codigo", 0)) != codigo:
                continue
            antes, depois = _numero(r.get("antes")), _numero(r.get("depois"))
            if antes is None or depois is None or antes == depois:
                continue
            return {"gerado_em": c["gerado_em"], "data": r["data"],
                    "antes": antes, "depois": depois}
    return None
