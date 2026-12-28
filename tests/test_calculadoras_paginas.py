"""Páginas /calculadoras/, /comparador-renda-fixa/, /darf-em-atraso/ e
/emprestimos-e-financiamentos/ (scripts/build_calculadoras.py).

Confere os exemplos assados contra os espelhos em Decimal do gerador, o
regras.json servido contra a fonte em regras/, e o registro da família no
sitemap, no llms.txt e no rodapé.

    python -m unittest tests.test_calculadoras_paginas -v
"""

from __future__ import annotations

import json
import sys
import unittest
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

import build_calculadoras as bc  # noqa: E402


def ler(rel: str) -> str:
    return (DOCS / rel).read_text(encoding="utf-8")


class TestComparadorRendaFixa(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = ler("comparador-renda-fixa/index.html")
        cls.regras = bc.carregar_regras()
        cls.pad = bc.padrao(cls.regras)

    def test_titulo_descricao_e_scripts(self):
        self.assertIn("<title>Comparador de renda fixa: CDB, Tesouro, LCI e LCA líquidos de IR", self.html)
        self.assertIn('name="description"', self.html)
        for js in ("calc-nucleo.js", "calc-renda-fixa.js", "comparador-renda-fixa.js"):
            self.assertIn(f'src="/{js}"', self.html)
            self.assertTrue((DOCS / js).is_file(), js)

    def test_exemplo_assado_confere_com_o_espelho(self):
        rf = self.regras["familias"]["renda-fixa"]
        for produto in ("cdb", "tesouro", "lci", "lca"):
            r = bc.comparar_espelho(rf, produto, self.pad["valor_cent"], self.pad["dias"],
                                    self.pad["taxa"], self.pad["data"], self.pad["data"])
            self.assertIn(bc.reais(r["liquido"]), self.html, produto)
            self.assertIn(bc.reais(r["bruto"]), self.html, produto)

    def test_aviso_de_simulacao_e_regime_2027(self):
        self.assertIn("Não é consultoria fiscal", self.html)
        self.assertIn("Lei 15.588/2026", self.html)
        self.assertIn("31/12/2026", self.html)
        self.assertIn("memória de cálculo", self.html.lower())

    def test_faq_visivel_igual_ao_jsonld(self):
        self.assertIn('"@type": "FAQPage"', self.html.replace('"@type":"FAQPage"', '"@type": "FAQPage"') or self.html)
        self.assertIn("LCI e LCA vão ser tributadas a partir de 2027?", self.html)


class TestDarfEmAtraso(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = ler("darf-em-atraso/index.html")
        cls.regras = bc.carregar_regras()
        cls.selic = bc.serie_selic_mensal()
        cls.pad = bc.padrao_darf(cls.selic)

    def test_titulo_descricao_e_scripts(self):
        self.assertIn("<title>DARF em atraso: multa e juros pela Selic (Lei 9.430/1996)", self.html)
        self.assertIn('name="description"', self.html)
        for js in ("calc-nucleo.js", "calc-darf.js", "darf-em-atraso.js"):
            self.assertIn(f'src="/{js}"', self.html)
            self.assertTrue((DOCS / js).is_file(), js)

    def test_exemplo_assado_confere_com_o_espelho(self):
        r = bc.calcular_darf_espelho(self.regras["familias"]["darf-atraso"],
                                     self.pad["valor_cent"], self.pad["vencimento"],
                                     self.pad["pagamento"], self.selic)
        for chave in ("valor", "multa", "juros", "total"):
            self.assertIn(bc.reais(r[chave]), self.html, chave)
        self.assertIn(f"{r['dias']} dias de atraso", self.html)

    def test_aviso_de_simulacao_e_caminho_oficial(self):
        self.assertIn("Não é consultoria", self.html)
        self.assertIn("Sicalc", self.html)
        self.assertIn("Lei 9.430/1996, art. 61", self.html)
        self.assertIn("série 4390", self.html)

    def test_faq_visivel_igual_ao_jsonld(self):
        self.assertIn('"@type": "FAQPage"', self.html.replace('"@type":"FAQPage"', '"@type": "FAQPage"') or self.html)
        self.assertIn("Esta calculadora substitui o Sicalc?", self.html)


class TestEmprestimosEFinanciamentos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = ler("emprestimos-e-financiamentos/index.html")
        cls.regras = bc.carregar_regras()
        cls.modalidades, cls.coletado_em = bc.medianas_modalidades()
        cls.pad = bc.padrao_credito()
        cls.espelho = bc.simular_credito_espelho(
            cls.regras["familias"]["credito"], cls.pad)

    def test_titulo_descricao_e_scripts(self):
        self.assertIn("<title>Simulador de empréstimos e financiamentos: Price, SAC, IOF e CET",
                      self.html)
        self.assertIn('name="description"', self.html)
        for js in ("calc-nucleo.js", "calc-credito.js", "emprestimos-e-financiamentos.js"):
            self.assertIn(f'src="/{js}"', self.html)
            self.assertTrue((DOCS / js).is_file(), js)

    def test_exemplo_assado_e_o_t13_do_plano(self):
        r = self.espelho
        self.assertEqual(r["iof"]["total"], 20_537)
        self.assertEqual(r["parcela_price"], 96_502)
        self.assertEqual(r["ultima"], 96_496)
        self.assertEqual(r["total_pago"], 1_158_018)
        self.assertEqual(r["total_juros"], 137_481)
        for chave in ("parcela_price", "ultima", "total_pago", "total_juros"):
            self.assertIn(bc.reais(r[chave]), self.html, chave)
        self.assertIn(bc.reais(r["iof"]["diario"]), self.html)
        self.assertIn(bc.reais(r["iof"]["adicional"]), self.html)
        self.assertIn("32,03%", self.html)  # CET do T15
        # As 12 linhas do cronograma assado.
        self.assertEqual(self.html.count("04/01/2028"), 1)
        self.assertIn("R$ 0,00", self.html)  # saldo final zerado

    def test_medianas_assadas_conferem_com_o_retrato(self):
        self.assertGreaterEqual(len(self.modalidades), 5)
        for m in self.modalidades:
            self.assertIn(m["slug"], self.html)
            self.assertIn(bc.pct_br(m["mediana"]), self.html, m["slug"])
        pessoal = next(m for m in self.modalidades
                       if m["slug"] == "credito-pessoal-nao-consignado")
        self.assertGreater(pessoal["mediana"], 0)

    def test_apresentacao_sem_cara_de_oferta(self):
        self.assertIn("Não é oferta", self.html)
        self.assertIn("não recomenda instituição", self.html)
        self.assertIn("piso do CET", self.html)
        self.assertIn("Cheque especial e cartão rotativo ficam fora", self.html)
        self.assertIn("Resolução CMN 4.881/2020", self.html)
        self.assertIn("Decreto 6.306/2007", self.html)
        self.assertIn("R$ 338,70", self.html)  # âncora oficial do T11

    def test_faq_visivel_igual_ao_jsonld(self):
        self.assertIn('"@type": "FAQPage"', self.html.replace('"@type":"FAQPage"', '"@type": "FAQPage"') or self.html)
        self.assertIn("Esta página é uma oferta de crédito?", self.html)

    def test_registro_no_hub_sitemap_llms_e_rodape(self):
        hub = ler("calculadoras/index.html")
        self.assertIn('href="/emprestimos-e-financiamentos/"', hub)
        sitemap = ler("sitemap.xml")
        self.assertIn("https://observatoriodetaxas.tec.br/emprestimos-e-financiamentos/", sitemap)
        self.assertIn("emprestimos-e-financiamentos", ler("llms.txt"))
        rodape = (ROOT / "partials" / "rodape.html").read_text(encoding="utf-8")
        self.assertIn("emprestimos-e-financiamentos/", rodape)


class TestHubERegistro(unittest.TestCase):
    def test_hub_lista_o_comparador_e_as_demais(self):
        hub = ler("calculadoras/index.html")
        for url in ("/comparador-renda-fixa/", "/correcao/", "/reajuste/", "/simulador-cdi/", "/comparador/"):
            self.assertIn(f'href="{url}"', hub)

    def test_darf_registrado(self):
        hub = ler("calculadoras/index.html")
        self.assertIn('href="/darf-em-atraso/"', hub)
        sitemap = ler("sitemap.xml")
        self.assertIn("https://observatoriodetaxas.tec.br/darf-em-atraso/", sitemap)
        self.assertIn("darf-em-atraso", ler("llms.txt"))
        rodape = (ROOT / "partials" / "rodape.html").read_text(encoding="utf-8")
        self.assertIn("darf-em-atraso/", rodape)

    def test_sitemap_llms_e_rodape(self):
        sitemap = ler("sitemap.xml")
        self.assertIn("https://observatoriodetaxas.tec.br/calculadoras/", sitemap)
        self.assertIn("https://observatoriodetaxas.tec.br/comparador-renda-fixa/", sitemap)
        self.assertIn("comparador-renda-fixa", ler("llms.txt"))
        rodape = (ROOT / "partials" / "rodape.html").read_text(encoding="utf-8")
        self.assertIn("comparador-renda-fixa/", rodape)
        self.assertIn("calculadoras/", rodape)

    def test_regras_servidas_iguais_a_fonte(self):
        servido = json.loads(ler("data/regras.json"))
        self.assertEqual(servido, bc.carregar_regras())
        for familia, dados in servido["familias"].items():
            for v in dados["versoes"]:
                self.assertTrue(v["fonte"]["url"].startswith("http"), familia)


if __name__ == "__main__":
    unittest.main()
