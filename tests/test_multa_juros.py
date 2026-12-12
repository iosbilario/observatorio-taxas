"""Conta da correção com multa e juros de mora, conferida à mão."""

import sys
import unittest
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import build_multa_juros as mj


def pts(pares):
    return [{"dt": datetime(a, m, 1), "valor": v} for a, m, v in pares]


class TestConta(unittest.TestCase):
    def test_caso_conhecido(self):
        # R$ 1.000, fator 1,10, multa 2%, juros 1% a.m. por 45 dias.
        r = mj.conta(1000.0, 1.10, 2.0, 1.0, 45, "corrigido")
        self.assertAlmostEqual(r["corrigido"], 1100.0)
        self.assertAlmostEqual(r["multa"], 22.0)
        self.assertAlmostEqual(r["juros"], 16.50)  # 1100 * 1% / 30 * 45
        self.assertAlmostEqual(r["total"], 1138.50)

    def test_juros_sobre_original(self):
        r = mj.conta(1000.0, 1.10, 2.0, 1.0, 45, "original")
        self.assertAlmostEqual(r["juros"], 15.0)
        self.assertAlmostEqual(r["total"], 1137.0)

    def test_multa_e_juros_zero(self):
        r = mj.conta(500.0, 1.05, 0.0, 0.0, 90, "corrigido")
        self.assertAlmostEqual(r["total"], 525.0)

    def test_pro_rata_um_dia(self):
        r = mj.conta(3000.0, 1.0, 0.0, 1.0, 1, "original")
        self.assertAlmostEqual(r["juros"], 1.0)  # 3000 * 1% / 30


class TestFator(unittest.TestCase):
    def setUp(self):
        self.serie = pts([(2026, 1, 0.5), (2026, 2, 1.0), (2026, 3, 2.0), (2026, 4, 0.0)])

    def test_meses_posteriores_ao_vencimento(self):
        # Vence em janeiro, paga em março: aplica fevereiro e março.
        f = mj.fator_entre(self.serie, date(2026, 1, 15), date(2026, 3, 20))
        self.assertAlmostEqual(f, 1.01 * 1.02)

    def test_mesmo_mes_sem_correcao(self):
        f = mj.fator_entre(self.serie, date(2026, 2, 1), date(2026, 2, 28))
        self.assertAlmostEqual(f, 1.0)

    def test_borda_de_ano(self):
        serie = pts([(2025, 12, 1.0), (2026, 1, 1.0), (2026, 2, 1.0)])
        f = mj.fator_entre(serie, date(2025, 12, 31), date(2026, 2, 1))
        self.assertAlmostEqual(f, 1.01 * 1.01)

    def test_mes_faltando_recusa(self):
        serie = pts([(2026, 1, 0.5), (2026, 3, 2.0)])
        self.assertIsNone(mj.fator_entre(serie, date(2026, 1, 10), date(2026, 3, 10)))


class TestPagina(unittest.TestCase):
    def test_pagina_gerada(self):
        pagina = Path(__file__).resolve().parent.parent / "docs" / mj.SLUG / "index.html"
        self.assertTrue(pagina.is_file())
        html = pagina.read_text(encoding="utf-8")
        self.assertIn("multa e juros de mora", html.lower())
        self.assertIn("FAQPage", html)
        self.assertIn("WebApplication", html)
        self.assertIn("Exemplo de condomínio", html)


if __name__ == "__main__":
    unittest.main()
