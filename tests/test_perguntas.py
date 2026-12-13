"""Páginas-pergunta de rendimento, geradas por scripts/build_perguntas.py.

    python -m unittest tests.test_perguntas -v
"""

from __future__ import annotations

import json
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

import build_perguntas as bq  # noqa: E402
from build_pages import fmt_num  # noqa: E402

SLUGS = ["quanto-rende-a-poupanca", "quanto-rende-o-cdi",
         "em-quanto-tempo-o-dinheiro-dobra", "juro-real-hoje",
         "quanto-rende-o-tesouro-selic", "qual-a-selic-hoje",
         "qual-o-ipca-acumulado", "quanto-vale-o-dolar-hoje",
         "qual-o-salario-minimo-hoje", "copom"]


class TestPerguntas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = bq.taxas()
        cls.html = {s: (DOCS / s / "index.html").read_text(encoding="utf-8") for s in SLUGS}

    def test_paginas_existem_e_estao_no_sitemap(self):
        sitemap = (DOCS / "sitemap.xml").read_text(encoding="utf-8")
        for slug in SLUGS:
            self.assertIn(f"https://observatoriodetaxas.tec.br/{slug}/", sitemap)

    def test_contas_batem_com_as_taxas_das_series(self):
        t = self.t
        self.assertIn(f"{fmt_num(t['poup_mes'], 4)}% no mês", self.html["quanto-rende-a-poupanca"])
        self.assertIn(bq.reais(1000 * (1 + t["cdi"] / 100)), self.html["quanto-rende-o-cdi"])
        dobra = math.log(2) / math.log(1 + t["cdi"] / 100)
        self.assertIn(f"{fmt_num(dobra, 2)} anos", self.html["em-quanto-tempo-o-dinheiro-dobra"])
        real = ((1 + t["selic"] / 100) / (1 + t["ipca12"] / 100) - 1) * 100
        self.assertIn(f"{fmt_num(real, 2)}% ao ano", self.html["juro-real-hoje"])

    def test_novas_paginas_batem_com_as_fontes(self):
        t = self.t
        tes = json.loads((ROOT / "data" / "tesouro.json").read_text(encoding="utf-8"))
        curto = [x for x in tes["titulos"] if x["titulo"] == "Tesouro Selic"][0]
        self.assertIn(curto["vencimento"], self.html["quanto-rende-o-tesouro-selic"])
        self.assertIn("custódia", self.html["quanto-rende-o-tesouro-selic"])
        self.assertIn(f"{fmt_num(t['selic'], 2)}% ao ano", self.html["qual-a-selic-hoje"])
        self.assertIn(f"{fmt_num(t['ipca12'], 2)}% em 12 meses", self.html["qual-o-ipca-acumulado"])
        venda = bq.serie(1)[-1]
        self.assertIn(f"R$ {fmt_num(venda['valor'], 4)}", self.html["quanto-vale-o-dolar-hoje"])
        self.assertIn("não a cotação", self.html["quanto-vale-o-dolar-hoje"])
        sal = bq.serie(1619)[-1]
        self.assertIn(bq.reais(sal["valor"]), self.html["qual-o-salario-minimo-hoje"])
        cop = bq.copom_dados()
        self.assertIn(bq.dia_txt(cop["proxima"]["dias"][-1]), self.html["copom"])
        self.assertIn(cop["decisoes"][-1]["titulo"].split(" - ", 1)[-1], self.html["copom"])

    def test_resposta_rapida_e_titulos_curtos(self):
        import re
        for slug, html in self.html.items():
            self.assertIn('class="resposta-rapida"', html, slug)
            titulo = re.search(r"<title>([^<]+)</title>", html).group(1)
            self.assertLessEqual(len(titulo), 70, slug)

    def test_simulacao_e_fontes_declaradas(self):
        for slug, html in self.html.items():
            self.assertIn("SGS", html, slug)
        self.assertIn("Simulação", self.html["quanto-rende-a-poupanca"])
        self.assertIn("antes do Imposto de Renda", self.html["quanto-rende-o-cdi"])


if __name__ == "__main__":
    unittest.main()
