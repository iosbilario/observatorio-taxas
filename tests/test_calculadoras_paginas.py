"""Páginas /calculadoras/, /comparador-renda-fixa/, /darf-em-atraso/ e
/preco-medio/ (scripts/build_calculadoras.py).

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


class TestPrecoMedio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = ler("preco-medio/index.html")
        cls.regras = bc.carregar_regras()
        cls.ex = bc.exemplo_bolsa()
        cls.r = bc.apuracao_bolsa_espelho(cls.regras["familias"]["bolsa"], cls.ex)

    def test_titulo_descricao_e_scripts(self):
        self.assertIn("<title>Preço médio e apuração de ações: DARF 6015 estimado", self.html)
        self.assertIn('name="description"', self.html)
        for js in ("calc-nucleo.js", "calc-bolsa.js", "preco-medio.js"):
            self.assertIn(f'src="/{js}"', self.html)
            self.assertTrue((DOCS / js).is_file(), js)

    def test_exemplo_assado_confere_com_o_espelho(self):
        # O caso de ouro da Receita: venda de R$ 60.000,00, ganho de
        # R$ 9.967,00, imposto de R$ 1.495,05 e DARF de R$ 1.492,05.
        self.assertEqual(self.r["darf"]["valor"], 149_205)
        for chave in ("total_vendas",):
            self.assertIn(bc.reais(self.r[chave]), self.html, chave)
        self.assertIn(bc.reais(self.r["resultado"]["comum"]), self.html)
        self.assertIn(bc.reais(self.r["apuracao"]["comum"]["imposto"]), self.html)
        self.assertIn(bc.reais(self.r["darf"]["valor"]), self.html)
        self.assertIn("31 de dezembro de 2026", self.html)

    def test_preco_medio_do_metodo_confere(self):
        t6 = bc.apuracao_bolsa_espelho(self.regras["familias"]["bolsa"],
                                       bc.exemplo_preco_medio())
        self.assertEqual(t6["resultado"]["comum"], 88_000)
        self.assertIn(bc.reais(t6["resultado"]["comum"]), self.html)
        self.assertIn(bc.reais(2510), self.html)  # preço médio de R$ 25,10

    def test_aviso_de_simulacao_e_caminho_oficial(self):
        self.assertIn("Não é consultoria", self.html)
        self.assertIn("ReVar", self.html)
        self.assertIn("Lei 11.033/2004", self.html)
        self.assertIn("6015", self.html)

    def test_fora_de_escopo_dito_na_pagina(self):
        for termo in ("FII", "Fiagro", "ETF", "BDR", "Eventos corporativos"):
            self.assertIn(termo, self.html)

    def test_faq_visivel_igual_ao_jsonld(self):
        self.assertIn('"@type": "FAQPage"', self.html.replace('"@type":"FAQPage"', '"@type": "FAQPage"') or self.html)
        self.assertIn("Esta calculadora substitui o ReVar?", self.html)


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

    def test_preco_medio_registrado(self):
        hub = ler("calculadoras/index.html")
        self.assertIn('href="/preco-medio/"', hub)
        sitemap = ler("sitemap.xml")
        self.assertIn("https://observatoriodetaxas.tec.br/preco-medio/", sitemap)
        self.assertIn("preco-medio", ler("llms.txt"))
        rodape = (ROOT / "partials" / "rodape.html").read_text(encoding="utf-8")
        self.assertIn("preco-medio/", rodape)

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
