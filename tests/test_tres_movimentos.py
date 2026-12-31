"""Três movimentos de 13/12/2026: bloco de próximos passos nos indicadores,
página do custo do crédito e portas históricas do Rebobinar por ano.

    python -m unittest tests.test_tres_movimentos -v
"""

from __future__ import annotations

import math
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

import build_en  # noqa: E402
import build_indicadores as bi  # noqa: E402
import build_perguntas as bq  # noqa: E402
from build_pages import fmt_num  # noqa: E402

PREFIXOS = ["quanto-era-a-selic-em", "quanto-valia-o-dolar-em",
            "qual-foi-o-ipca-em", "quanto-era-o-salario-minimo-em"]


class TestBlocoProximos(unittest.TestCase):
    def test_todas_as_series_tem_proximo_passo(self):
        self.assertEqual(set(bi.PAGINAS), set(bi.PROXIMOS))
        for codigo, itens in bi.PROXIMOS.items():
            self.assertGreaterEqual(len(itens), 2, codigo)
            for _rotulo, caminho, _desc in itens:
                alvo = DOCS / caminho.strip("/") / "index.html"
                if caminho.endswith(".html"):
                    alvo = DOCS / caminho.strip("/")
                self.assertTrue(alvo.is_file(), f"{codigo} -> {caminho}")

    def test_bloco_na_pagina_do_indicador(self):
        for codigo, pagina in bi.PAGINAS.items():
            html = (DOCS / "indicadores" / pagina["slug"] / "index.html").read_text(
                encoding="utf-8")
            self.assertIn("O que fazer com este número", html, pagina["slug"])
            for _rotulo, caminho, _desc in bi.PROXIMOS[codigo]:
                self.assertIn(f'href="{bi.BASE_URL}{caminho}"', html, pagina["slug"])

    def test_bloco_em_ingles(self):
        self.assertEqual(set(bi.PAGINAS), set(build_en.NEXT_EN))
        for codigo, itens in build_en.NEXT_EN.items():
            slug = bi.PAGINAS[codigo]["slug"]
            html = (DOCS / "en" / "indicadores" / slug / "index.html").read_text(
                encoding="utf-8")
            self.assertIn("What to do with this number", html, slug)
            for _rotulo, caminho, _desc in itens:
                self.assertIn(f'href="{build_en.BASE}{caminho}"', html, slug)
                alvo = DOCS / caminho.strip("/") / "index.html"
                self.assertTrue(alvo.is_file(), f"{codigo} -> {caminho}")


class TestCustoDoCredito(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (DOCS / "quanto-custa-o-credito" / "index.html").read_text(
            encoding="utf-8")
        cls.juros = bq.serie(20714)[-1]

    def test_numero_e_conta_batem_com_a_serie(self):
        taxa = self.juros["valor"]
        self.assertIn(f"{fmt_num(taxa, 2)}% ao ano", self.html)
        self.assertIn(bq.reais(1000 * (1 + taxa / 100)), self.html)
        mensal = ((1 + taxa / 100) ** (1 / 12) - 1) * 100
        self.assertIn(f"{fmt_num(mensal, 2)}% ao mês", self.html)

    def test_limite_da_media_declarado(self):
        # A série 20714 não separa cartão nem empréstimo pessoal: a página
        # declara isso em vez de inventar recorte.
        self.assertIn("não separa cartão de crédito de empréstimo pessoal", self.html)
        self.assertIn("não uma oferta", self.html)
        self.assertIn("sem recomendar produto ou instituição", self.html)

    def test_no_sitemap_e_linkada_do_indicador(self):
        sitemap = (DOCS / "sitemap.xml").read_text(encoding="utf-8")
        self.assertIn("https://observatoriodetaxas.tec.br/quanto-custa-o-credito/",
                      sitemap)
        indicador = (DOCS / "indicadores" / "juros-do-credito" / "index.html").read_text(
            encoding="utf-8")
        self.assertIn("/quanto-custa-o-credito/", indicador)


class TestPortasHistoricas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Cada série tem página dos anos em que já há dado: em janeiro a Selic
        # e o dólar têm o ano novo, e o IPCA e o salário mínimo ainda não.
        cls.anos = {prefixo: sorted({p["dt"].year for p in bq.serie(codigo)})
                    for prefixo, codigo in zip(PREFIXOS, (432, 1, 433, 1619))}
        cls.sitemap = (DOCS / "sitemap.xml").read_text(encoding="utf-8")

    def test_uma_pagina_por_ano_e_serie_no_sitemap(self):
        for prefixo in PREFIXOS:
            for ano in self.anos[prefixo]:
                slug = f"{prefixo}-{ano}"
                self.assertTrue((DOCS / slug / "index.html").is_file(), slug)
                self.assertIn(f"https://observatoriodetaxas.tec.br/{slug}/",
                              self.sitemap, slug)

    def test_titulos_curtos_e_link_para_o_rebobinar(self):
        for prefixo in PREFIXOS:
            for ano in self.anos[prefixo]:
                html = (DOCS / f"{prefixo}-{ano}" / "index.html").read_text(
                    encoding="utf-8")
                titulo = re.search(r"<title>([^<]+)</title>", html).group(1)
                self.assertLessEqual(len(titulo), 70, f"{prefixo}-{ano}")
                self.assertIn('class="resposta-rapida"', html)
                self.assertIn("/rebobinar.html", html)
                self.assertIn("<caption>", html)

    def test_numeros_batem_com_as_series(self):
        selic_2020 = [p for p in bq.serie(432) if p["dt"].year == 2020]
        html = (DOCS / "quanto-era-a-selic-em-2020" / "index.html").read_text(
            encoding="utf-8")
        self.assertIn(f"{fmt_num(selic_2020[-1]['valor'], 2)}% ao ano", html)
        self.assertIn(f"{fmt_num(min(p['valor'] for p in selic_2020), 2)}%", html)

        dolar_2015 = [p for p in bq.serie(1) if p["dt"].year == 2015]
        html = (DOCS / "quanto-valia-o-dolar-em-2015" / "index.html").read_text(
            encoding="utf-8")
        self.assertIn(f"R$ {fmt_num(dolar_2015[-1]['valor'], 4)}", html)
        self.assertIn(f"R$ {fmt_num(max(p['valor'] for p in dolar_2015), 4)}", html)

        ipca_2021 = [p for p in bq.serie(433) if p["dt"].year == 2021]
        acumulado = (math.prod(1 + p["valor"] / 100 for p in ipca_2021) - 1) * 100
        html = (DOCS / "qual-foi-o-ipca-em-2021" / "index.html").read_text(
            encoding="utf-8")
        self.assertIn(f"{fmt_num(acumulado, 2)}%", html)

        salario_2015 = [p for p in bq.serie(1619) if p["dt"].year == 2015]
        html = (DOCS / "quanto-era-o-salario-minimo-em-2015" / "index.html").read_text(
            encoding="utf-8")
        self.assertIn(bq.reais(salario_2015[-1]["valor"]), html)


if __name__ == "__main__":
    unittest.main()
