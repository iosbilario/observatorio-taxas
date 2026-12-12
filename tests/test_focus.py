"""Página do Boletim Focus, gerada por scripts/build_focus.py.

    python -m unittest tests.test_focus -v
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

import build_focus as bf  # noqa: E402
from build_pages import fmt_num  # noqa: E402


class TestFocus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dados = json.loads((ROOT / "data" / "focus.json").read_text(encoding="utf-8"))
        cls.html = (DOCS / "focus" / "index.html").read_text(encoding="utf-8")

    def test_retrato_guardado_tem_os_indicadores_da_pagina(self):
        nomes = {r["Indicador"] for r in self.dados["registros"]}
        for nome, *_ in bf.INDICADORES:
            self.assertIn(nome, nomes)

    def test_pagina_traz_mediana_e_data_da_estatistica(self):
        self.assertIn(bf.data_br(self.dados["data_estatistica"]), self.html)
        ipca = next(r for r in self.dados["registros"]
                    if r["Indicador"] == "IPCA"
                    and r["DataReferencia"] == self.dados["data_estatistica"][:4])
        self.assertIn(f"{fmt_num(ipca['Mediana'], 2)}%", self.html)
        self.assertIn("API Olinda", self.html)
        self.assertIn("/data/focus.json", self.html)

    def test_focus_no_sitemap(self):
        sitemap = (DOCS / "sitemap.xml").read_text(encoding="utf-8")
        self.assertIn(bf.FOCUS_URL, sitemap)


if __name__ == "__main__":
    unittest.main()
