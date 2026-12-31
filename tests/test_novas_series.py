"""Séries novas (salário mínimo, taxa legal) e página do Tesouro Direto.

    python -m unittest tests.test_novas_series -v
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

import build_indicadores as bi  # noqa: E402
import build_tesouro as bt  # noqa: E402


class TestNovasSeries(unittest.TestCase):
    def test_paginas_das_series_novas(self):
        for cod in (1619, 29543):
            html = (DOCS / "indicadores" / bi.PAGINAS[cod]["slug"] / "index.html").read_text(
                encoding="utf-8")
            pts = bi.load_history(cod)
            self.assertIn(bi.valor(cod, pts[-1]["valor"]), html, cod)
            self.assertIn(f"série {cod}", html, cod)

    def test_salario_minimo_de_2026(self):
        valores = {p["dt"].strftime("%Y-%m"): p["valor"] for p in bi.load_history(1619)}
        self.assertEqual(valores["2026-12"], 1621)

    def test_tesouro_pagina_e_recorte(self):
        dados = json.loads((ROOT / "data" / "tesouro.json").read_text(encoding="utf-8"))
        html = (DOCS / "tesouro-direto" / "index.html").read_text(encoding="utf-8")
        self.assertIn(dados["data_base"], html)
        self.assertIn("Tesouro Selic", html)
        self.assertIn("ODbL 1.0", html)
        self.assertGreater(len(dados["titulos"]), 20)
        sitemap = (DOCS / "sitemap.xml").read_text(encoding="utf-8")
        self.assertIn(bt.TESOURO_URL, sitemap)


if __name__ == "__main__":
    unittest.main()
