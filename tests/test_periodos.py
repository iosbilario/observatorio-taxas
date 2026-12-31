"""Páginas por mês e por ano, geradas por scripts/build_periodos.py.

    python -m unittest tests.test_periodos -v
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

import build_indicadores as bi  # noqa: E402
import build_periodos as bp  # noqa: E402
from build_pages import acumulado, fmt_num  # noqa: E402


class TestPeriodos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.hist = {cod: bi.load_history(cod) for cod in set(bp.SERIES_MES)}
        cls.meses = bp.meses_fechados(cls.hist)
        cls.ano, cls.mes = cls.meses[-1]

    def ler_mes(self, ano=None, mes=None):
        return (DOCS / "indicadores" / bp.slug_mes(ano or self.ano, mes or self.mes)
                / "index.html").read_text(encoding="utf-8")

    def test_pagina_do_ultimo_mes_fechado_com_numeros_e_fontes(self):
        html = self.ler_mes()
        ipca = bp.por_mes(self.hist[433])[(self.ano, self.mes)]
        self.assertIn(f"Índices de {bi.MESES[self.mes - 1]} de {self.ano}", html)
        self.assertIn(bi.valor(433, ipca["valor"]), html)
        self.assertIn("IBGE · SGS 433", html)
        self.assertIn("BCB · SGS 432", html)
        janela = [q for q in self.hist[433] if q["dt"] <= ipca["dt"]][-12:]
        self.assertIn(f"{fmt_num(acumulado(janela), 2)}%", html)

    def test_navegacao_entre_meses_e_ano(self):
        html = self.ler_mes()
        a, m = self.meses[-2]
        self.assertIn(bp.url_mes(a, m), html)
        self.assertIn(bp.url_ano(self.ano), html)

    def test_pagina_do_ano_com_acumulados(self):
        html = (DOCS / "indicadores" / str(self.ano) / "index.html").read_text(encoding="utf-8")
        pts = [p for p in self.hist[433] if p["dt"].year == self.ano]
        self.assertIn(f"Índices do ano de {self.ano}", html)
        self.assertIn(f"{fmt_num(acumulado(pts), 2)}%", html)
        self.assertIn(bp.url_mes(self.ano, self.mes), html)

    def test_todos_os_meses_e_anos_no_sitemap(self):
        # "março" sai escapado no <loc>.
        sitemap = unquote((DOCS / "sitemap.xml").read_text(encoding="utf-8"))
        self.assertIn(bp.url_mes(self.ano, self.mes), sitemap)
        self.assertIn(bp.url_ano(self.ano), sitemap)
        self.assertIn(bp.url_mes(*self.meses[0]), sitemap)


if __name__ == "__main__":
    unittest.main()
