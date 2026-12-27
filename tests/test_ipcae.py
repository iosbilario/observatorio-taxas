"""IPCA-E (/ipca-e/): o IPCA-15 acumulado no trimestre, derivado da 7478.

A derivação é conferida contra a divulgação do IBGE: 3º trimestre de 2026
em 0,36% (release do IBGE de setembro de 2026) e 4º trimestre de 2026 em
1,21%. Trimestre incompleto não entra.

    python -m unittest tests.test_ipcae -v
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_ipcae as ipcae  # noqa: E402


class TestDerivacao(unittest.TestCase):
    def test_compor(self):
        self.assertAlmostEqual(ipcae.compor([0.06, -0.40, 0.70]), 0.3574, places=3)

    def test_trimestre_incompleto_fora(self):
        meses = {"2026-01": 0.5, "2026-02": 0.5}  # falta março
        self.assertEqual(ipcae.trimestres(meses), [])

    def test_valores_do_ibge(self):
        tris = {(t["ano"], t["tri"]): t for t in ipcae.trimestres(ipcae.mensal())}
        self.assertAlmostEqual(tris[(2026, 3)]["valor"], 0.36, places=2)  # IBGE, set/2026
        self.assertAlmostEqual(tris[(2026, 4)]["valor"], 1.21, places=2)  # IBGE, dez/2026
        # O ano de 2026 composto pelos quatro trimestres é o IPCA-15 do ano.
        self.assertAlmostEqual(tris[(2026, 4)]["ano_acum"], 5.08, places=2)


class TestPagina(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (ROOT / "docs" / "ipca-e" / "index.html").read_text(encoding="utf-8")

    def test_pagina_mostra_ultimo_trimestre_e_metodo(self):
        self.assertIn("4º trimestre de 2026", self.html)
        self.assertIn("1,21%", self.html)
        self.assertIn("7478", self.html)
        self.assertIn("0,36%", self.html)


if __name__ == "__main__":
    unittest.main()
