#!/usr/bin/env python3
"""
backfill_ptax.py — Carga profunda da PTAX para a consulta por data.

Os históricos de data/<codigo>_history.json começam em 2015 (janela do
backfill geral). A consulta da PTAX por data (/ptax-por-data/) promete o
boletim de qualquer dia desde o Plano Real, então este script busca no SGS,
uma única vez, o trecho de 01/07/1994 a 31/12/2014 das três séries de câmbio
que o site já coleta (dólar venda 1, dólar compra 10813 e euro venda 21619)
e grava data/ptax_historico.json. Quem monta o arquivo servido à ferramenta
é o build_ptax.py, que junta este trecho com os históricos vivos de data/.

Decisões registradas:
  - Começo em 01/07/1994, e não em 03/01/1994 (primeiro ponto da série 1 no
    SGS): antes do Real, o SGS expressa a PTAX em cruzeiros reais (30/06/1994
    vale 2750,0000; 01/07/1994 vale 1,0000). Misturar as duas moedas na mesma
    consulta daria um número errado sem aviso. A página da ferramenta diz
    isso com todas as letras.
  - O euro (21619) só tem boletim a partir de 31/12/1998 no SGS, véspera do
    lançamento da moeda; a ferramenta trata a ausência sem inventar valor.
  - Nenhuma moeda nova entra no catálogo: só as três séries já coletadas.

Uso (manual, quando quiser reforçar o trecho profundo):
    python scripts/backfill_ptax.py
"""

from __future__ import annotations

import json
import sys
import time
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import fetch as F  # noqa: E402

CODIGOS = (1, 10813, 21619)
INICIO = date(1994, 7, 1)
FIM = date(2014, 12, 31)
JANELA_DIAS = 1800
SAIDA = ROOT / "data" / "ptax_historico.json"


def iso(data_br: str) -> str:
    d, m, a = data_br.split("/")
    return f"{a}-{m}-{d}"


def busca(base_url: str, codigo: int) -> list[list[str]]:
    por_data: dict[str, str] = {}
    ini = INICIO
    while ini <= FIM:
        df = min(ini + timedelta(days=JANELA_DIAS), FIM)
        for tent in range(1, 4):
            try:
                pts = F.fetch_pontos(base_url, codigo,
                                     data_inicial=ini.strftime("%d/%m/%Y"),
                                     data_final=df.strftime("%d/%m/%Y"))
                break
            except Exception:
                if tent == 3:
                    raise
                time.sleep(2 * tent)
        for p in pts:
            por_data[p["data"]] = p["valor"]
        ini = df + timedelta(days=1)
    return [[iso(d), por_data[d]] for d in sorted(por_data, key=F._chave_data)]


def main() -> None:
    cfg = F.load_config()
    base_url = cfg["base_url"]
    series = {}
    for cod in CODIGOS:
        pts = busca(base_url, cod)
        series[str(cod)] = pts
        print(f"série {cod}: {len(pts)} pontos, de {pts[0][0]} a {pts[-1][0]}")
    payload = {
        "fonte": "SGS do Banco Central (api.bcb.gov.br), séries 1, 10813 e 21619",
        "desde": INICIO.isoformat(),
        "ate": FIM.isoformat(),
        "nota": ("Trecho profundo da PTAX (01/07/1994 a 31/12/2014). Antes do "
                 "Real a série é expressa em cruzeiros reais e fica fora. "
                 "De 2015 em diante valem os históricos vivos de data/."),
        "series": series,
    }
    SAIDA.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
                     encoding="utf-8")
    print(f"Gravado {SAIDA} ({SAIDA.stat().st_size // 1024} KB).")


if __name__ == "__main__":
    main()
