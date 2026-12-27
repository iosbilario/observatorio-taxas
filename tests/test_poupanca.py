"""Poupança mês a mês (/poupanca-mes-a-mes/).

A tabela tem 24 meses e cada valor bate, em forma parseada, com a última
observação do mês nas séries 195, 226 e 4391, extraída aqui direto dos
históricos.

    python -m unittest tests.test_poupanca -v
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_poupanca as poup  # noqa: E402
from build_indicadores import load_history  # noqa: E402
from build_periodos import por_mes  # noqa: E402


class TestTabela(unittest.TestCase):
    def test_24_meses_e_valores_da_fonte(self):
        tab = poup.tabela_meses()
        self.assertEqual(len(tab), 24)
        refs = {cod: por_mes(load_history(cod)) for cod in (195, 226, 4391)}
        for r in tab:
            chave = (r["ano"], r["mes"])
            self.assertAlmostEqual(r["poupanca"], refs[195][chave]["valor"])
            self.assertAlmostEqual(r["tr"], refs[226][chave]["valor"])
            self.assertAlmostEqual(r["cdi"], refs[4391][chave]["valor"])
        chaves = [(r["ano"], r["mes"]) for r in tab]
        self.assertEqual(chaves, sorted(chaves))


class TestPagina(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (ROOT / "docs" / "poupanca-mes-a-mes" / "index.html").read_text(encoding="utf-8")

    def test_pagina_tem_a_tabela(self):
        self.assertEqual(self.html.count("<tr><td>"), 24)
        self.assertIn("Os últimos 24 meses", self.html)


if __name__ == "__main__":
    unittest.main()
