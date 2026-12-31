"""IPCA-E (/ipca-e/): o IPCA-15 acumulado no trimestre, derivado da 7478.

A derivação é conferida contra a divulgação do IBGE: 3º trimestre de 2026
em 0,36% (release do IBGE de setembro de 2026) e 4º trimestre de 2026 em
1,21%. Trimestre incompleto não entra. Os números do IBGE são conferidos com
os meses congelados em IPCA15_2026, e a página é conferida contra a conta
sobre os dados do dia, então o teste não quebra quando sai um trimestre novo.

    python -m unittest tests.test_ipcae -v
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_ipcae as ipcae  # noqa: E402


# IPCA-15 de 2026 (SGS 7478), como estava em 31/12/2026.
IPCA15_2026 = {"2026-01": 0.20, "2026-02": 0.84, "2026-03": 0.44, "2026-04": 0.89,
               "2026-05": 0.62, "2026-06": 0.41, "2026-07": 0.06, "2026-08": -0.40,
               "2026-09": 0.70, "2026-10": 0.32, "2026-11": 0.22, "2026-12": 0.67}


class TestDerivacao(unittest.TestCase):
    def test_compor(self):
        self.assertAlmostEqual(ipcae.compor([0.06, -0.40, 0.70]), 0.3574, places=3)

    def test_trimestre_incompleto_fora(self):
        meses = {"2026-01": 0.5, "2026-02": 0.5}  # falta março
        self.assertEqual(ipcae.trimestres(meses), [])

    def test_valores_do_ibge(self):
        tris = {(t["ano"], t["tri"]): t for t in ipcae.trimestres(IPCA15_2026)}
        self.assertAlmostEqual(tris[(2026, 3)]["valor"], 0.36, places=2)  # IBGE, set/2026
        self.assertAlmostEqual(tris[(2026, 4)]["valor"], 1.21, places=2)  # IBGE, dez/2026
        # O ano de 2026 composto pelos quatro trimestres é o IPCA-15 do ano.
        self.assertAlmostEqual(tris[(2026, 4)]["ano_acum"], 5.08, places=2)


class TestPagina(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (ROOT / "docs" / "ipca-e" / "index.html").read_text(encoding="utf-8")

    def test_pagina_mostra_ultimo_trimestre_e_metodo(self):
        ult = ipcae.trimestres(ipcae.mensal())[-1]
        self.assertIn(f"{ipcae.TRIMESTRES[ult['tri']]} de {ult['ano']}", self.html)
        self.assertIn(ipcae.fmt_pct(ult["valor"]), self.html)
        self.assertIn("7478", self.html)
        self.assertIn("0,36%", self.html)   # exemplo fixo do 3º trimestre de 2026


if __name__ == "__main__":
    unittest.main()
