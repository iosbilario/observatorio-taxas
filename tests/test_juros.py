"""Páginas de taxas de juros por banco (/taxas-de-juros/).

Sem rede: as páginas geradas são conferidas contra o retrato commitado em
data/taxas_juros.json (a mesma fonte do gerador), e as regras editoriais da
seção são testadas no HTML: janela em destaque, aviso de que a ordem é só
numérica e de que taxa média não é oferta, nota da taxa zero, tabela
completa e ordenada, e nada de linguagem promocional.

    python -m unittest tests.test_juros -v
"""

from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_juros as bj  # noqa: E402

DOCS = ROOT / "docs"
SECAO = DOCS / "taxas-de-juros"
RETRATO = json.loads((ROOT / "data" / "taxas_juros.json").read_text(encoding="utf-8"))


class TestFuncoes(unittest.TestCase):
    def test_resumo(self):
        r = bj.resumo([{"taxa_mes": 3.0}, {"taxa_mes": 1.0}, {"taxa_mes": 2.0}, {"taxa_mes": 9.0}])
        self.assertEqual(r, {"n": 4, "menor": 1.0, "mediana": 2.5, "maior": 9.0})

    def test_titulo_curto(self):
        self.assertEqual(bj.titulo_curto("Cheque especial - Prefixado"), "Cheque especial prefixado")
        self.assertEqual(
            bj.titulo_curto("Financiamento imobiliário com taxas de mercado - Pós-fixado referenciado em TR"),
            "Financiamento imobiliário com taxas de mercado pós-fixado (TR)")

    def test_curtos_cobrem_todas_e_titulo_cabe(self):
        self.assertEqual(set(bj.CURTOS), {m["slug"] for m in RETRATO["modalidades"]})
        for m in RETRATO["modalidades"]:
            r = bj.resumo(m["instituicoes"])
            titulo = f"{bj.CURTOS[m['slug']]} por banco: menor de {bj.fmt_pct(r['menor'])} ao mês"
            self.assertLessEqual(len(titulo), 70, m["slug"])

    def test_datas(self):
        self.assertEqual(bj.data_extensa("2026-12-04"), "4 de dezembro de 2026")
        self.assertEqual(bj.mes_extenso("2026-11"), "novembro de 2026")
        self.assertEqual(bj.janela_curta({"tipo": "mensal", "ano_mes": "2026-11"}), "novembro de 2026")


class TestPaginasGeradas(unittest.TestCase):
    def test_indice_e_29_paginas_existem(self):
        self.assertTrue((SECAO / "index.html").exists())
        for m in RETRATO["modalidades"]:
            self.assertTrue((SECAO / m["slug"] / "index.html").exists(), m["slug"])

    def test_indice_lista_todas_com_resumo(self):
        html = (SECAO / "index.html").read_text(encoding="utf-8")
        for m in RETRATO["modalidades"]:
            self.assertIn(f'/taxas-de-juros/{m["slug"]}/', html, m["slug"])
            r = bj.resumo(m["instituicoes"])
            self.assertIn(bj.fmt_pct(r["mediana"]), html, m["slug"])

    def test_pagina_tem_janela_aviso_e_nota_zero(self):
        for m in RETRATO["modalidades"]:
            html = (SECAO / m["slug"] / "index.html").read_text(encoding="utf-8")
            self.assertIn("Janela de apuração", html, m["slug"])
            self.assertIn(bj.janela_texto(m), html, m["slug"])
            self.assertIn("A ordem é só numérica", html, m["slug"])
            self.assertIn("não é oferta", html, m["slug"])
            self.assertIn("Custo Efetivo Total", html, m["slug"])
            self.assertIn("0,00%", html, m["slug"])
            self.assertIn("não recomenda instituição", html, m["slug"])

    def test_tabela_completa_e_ordenada(self):
        for m in RETRATO["modalidades"]:
            html = (SECAO / m["slug"] / "index.html").read_text(encoding="utf-8")
            corpo = html.split("<tbody>", 1)[1].split("</tbody>", 1)[0]
            linhas = re.findall(r"<tr>", corpo)
            self.assertEqual(len(linhas), len(m["instituicoes"]), m["slug"])
            taxas = [float(x.replace(".", "").replace(",", "."))
                     for x in re.findall(r'<td class="num">([\d.,]+)%</td><td class="num">', corpo)]
            self.assertEqual(len(taxas), len(m["instituicoes"]), m["slug"])
            self.assertEqual(taxas, sorted(taxas), m["slug"])
            for i in m["instituicoes"]:
                self.assertIn(i["nome"], html, m["slug"])

    def test_sem_linguagem_promocional(self):
        proibido = ["melhor banco", "melhor taxa", "contrate", "simule seu empréstimo",
                    "peça já", "aproveite"]
        paginas = [(SECAO / "index.html")] + [SECAO / m["slug"] / "index.html"
                                              for m in RETRATO["modalidades"]]
        for caminho in paginas:
            html = caminho.read_text(encoding="utf-8").lower()
            for termo in proibido:
                self.assertNotIn(termo, html, f"{termo} em {caminho}")

    def test_media_sgs_so_no_imobiliario_de_mercado(self):
        for m in RETRATO["modalidades"]:
            html = (SECAO / m["slug"] / "index.html").read_text(encoding="utf-8")
            if m["slug"].startswith("financiamento-imobiliario-taxas-de-mercado"):
                self.assertIn("série 20772 do SGS", html, m["slug"])
            else:
                self.assertNotIn("série 20772 do SGS", html, m["slug"])


class TestDadosAbertosESitemap(unittest.TestCase):
    def test_arquivos_de_dados(self):
        js = json.loads((DOCS / "data" / "taxas-juros.json").read_text(encoding="utf-8"))
        self.assertEqual(len(js["modalidades"]), 29)
        csv_txt = (DOCS / "data" / "taxas-juros.csv").read_text(encoding="utf-8-sig")
        linhas = [l for l in csv_txt.splitlines() if l]
        total = sum(len(m["instituicoes"]) for m in RETRATO["modalidades"])
        self.assertEqual(len(linhas) - 1, total)

    def test_pagina_dados_tem_a_secao(self):
        html = (DOCS / "dados" / "index.html").read_text(encoding="utf-8")
        self.assertIn("Taxas de juros de crédito por instituição", html)
        self.assertIn("/data/taxas-juros.csv", html)
        self.assertIn("/data/taxas-juros.json", html)

    def test_sitemap_tem_a_secao_inteira(self):
        sitemap = (DOCS / "sitemap.xml").read_text(encoding="utf-8")
        self.assertIn("https://observatoriodetaxas.tec.br/taxas-de-juros/", sitemap)
        for m in RETRATO["modalidades"]:
            self.assertIn(f"https://observatoriodetaxas.tec.br/taxas-de-juros/{m['slug']}/",
                          sitemap, m["slug"])


if __name__ == "__main__":
    unittest.main()
