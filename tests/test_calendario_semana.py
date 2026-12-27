"""A agenda da semana (/calendario/semana/).

A semana é segunda a domingo e sai da data dos dados, como o resto do
calendário. A página gerada tem os sete dias e o evento da semana dos
dados atuais (o IPCA-15 de dezembro de 2026, divulgado em 23/12/2026).

    python -m unittest tests.test_calendario_semana -v
"""

from __future__ import annotations

import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_calendario as cal  # noqa: E402


class TestSemanaDe(unittest.TestCase):
    def test_limites(self):
        # 27/12/2026 é domingo: a semana dele começa na segunda 21/12.
        self.assertEqual(cal.semana_de(date(2026, 12, 27)), (date(2026, 12, 21), date(2026, 12, 27)))
        # Numa segunda, a semana começa nela mesma.
        self.assertEqual(cal.semana_de(date(2026, 12, 21)), (date(2026, 12, 21), date(2026, 12, 27)))
        # No meio da semana, idem.
        self.assertEqual(cal.semana_de(date(2026, 12, 24)), (date(2026, 12, 21), date(2026, 12, 27)))


class TestPaginaSemana(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (ROOT / "docs" / "calendario" / "semana" / "index.html").read_text(encoding="utf-8")

    def test_sete_dias_e_evento_da_semana(self):
        for dia in ("segunda-feira", "quarta-feira", "domingo"):
            self.assertIn(dia, self.html)
        # IPCA-15 de dezembro de 2026, divulgado em 23/12/2026 (quarta da semana dos dados).
        self.assertIn("IPCA-15 de dezembro de 2026", self.html)
        self.assertIn('href="../ipca15-2026-12/"', self.html)

    def test_depois_da_semana_tem_o_proximo_ipca(self):
        self.assertIn("Depois desta semana", self.html)
        self.assertIn("IPCA de dezembro de 2026", self.html)


if __name__ == "__main__":
    unittest.main()
