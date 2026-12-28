"""Coleta dos preços de combustíveis da ANP (Levantamento de Preços, LPC).

Sem rede: o leitor de .xlsx e os parsers rodam sobre planilhas de exemplo
em tests/fixtures/, no mesmo layout das agregadas da ANP (folhas BRASIL e
ESTADOS na semanal; cabeçalho MÊS na mensal, com e sem acento em PREÇO), e
o retrato commitado em data/combustiveis.json é conferido contra o
catálogo de preços.

    python -m unittest tests.test_combustiveis_coleta -v
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import combustiveis_catalogo as cc  # noqa: E402
import fetch_combustiveis as fc  # noqa: E402

FIX = ROOT / "tests" / "fixtures"


class TestCatalogo(unittest.TestCase):
    def test_cinco_produtos(self):
        self.assertEqual([p["chave"] for p in cc.PRODUTOS],
                         ["gasolina-comum", "etanol", "diesel", "gnv", "glp"])
        self.assertEqual(len(cc.POR_NOME_FONTE), 5)

    def test_fora_do_recorte_nao_entra(self):
        # A fonte publica os dois, mas o recorte aprovado tem cinco produtos.
        self.assertNotIn("GASOLINA ADITIVADA", cc.POR_NOME_FONTE)
        self.assertNotIn("OLEO DIESEL S10", cc.POR_NOME_FONTE)

    def test_27_estados(self):
        self.assertEqual(len(cc.ESTADOS), 27)
        self.assertEqual(len(cc.POR_UF), 27)
        self.assertEqual(len(cc.POR_NOME_FONTE_ESTADO), 27)
        for e in cc.ESTADOS:
            self.assertRegex(e["uf"], r"^[A-Z]{2}$")
            self.assertEqual(cc.slug_estado(e["uf"]), e["uf"].lower())

    def test_produtos_de_estado_sao_dois(self):
        self.assertEqual(cc.PRODUTOS_ESTADO, ["gasolina-comum", "glp"])


class TestLinksSemanas(unittest.TestCase):
    def test_ordem_da_pagina_e_sem_repetir(self):
        base = "https://www.gov.br/anp/pt-br/assuntos/precos/arquivos-lpc/2026/"
        html = (f'<a href="{base}resumo_semanal_lpc_2026-12-13_2026-12-19.xlsx">a</a>'
                f'<a href="{base}revendas_lpc_2026-12-13_2026-12-19.xlsx">b</a>'
                f'<a href="{base}resumo_semanal_lpc_2026-12-06_2026-12-12.xlsx">c</a>'
                f'<a href="{base}resumo_semanal_lpc_2026-12-13_2026-12-19.xlsx">d</a>')
        self.assertEqual(fc.links_semanas(html), [
            f"{base}resumo_semanal_lpc_2026-12-13_2026-12-19.xlsx",
            f"{base}resumo_semanal_lpc_2026-12-06_2026-12-12.xlsx"])


class TestPlanilhaSemanal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.semana = fc.semana_do_arquivo((FIX / "lpc_semanal_exemplo.xlsx").read_bytes())

    def test_semana_e_produtos(self):
        self.assertEqual(self.semana["inicio"], "2026-12-13")
        self.assertEqual(self.semana["fim"], "2026-12-19")
        self.assertEqual(set(self.semana["brasil"]),
                         {"gasolina-comum", "etanol", "diesel", "gnv", "glp"})
        gasolina = self.semana["brasil"]["gasolina-comum"]
        self.assertEqual(gasolina["medio"], 6.45)
        self.assertEqual(gasolina["postos"], 4289)
        self.assertEqual(gasolina["unidade"], "R$/l")
        self.assertEqual(self.semana["brasil"]["glp"]["medio"], 116.06)
        self.assertEqual(self.semana["brasil"]["gnv"]["unidade"], "R$/m³")

    def test_estados_so_gasolina_e_botijao(self):
        sp = self.semana["estados"]["SP"]
        self.assertEqual(set(sp) - {"regiao"}, {"gasolina-comum", "glp"})
        self.assertEqual(sp["gasolina-comum"]["medio"], 6.37)
        self.assertEqual(sp["regiao"], "Sudeste")
        self.assertEqual(self.semana["estados"]["AC"]["glp"]["medio"], 127.65)


class TestPlanilhaMensal(unittest.TestCase):
    def test_brasil(self):
        mensal = fc.mensal_brasil((FIX / "lpc_mensal_brasil_exemplo.xlsx").read_bytes())
        self.assertEqual(mensal["gasolina-comum"][0], {"mes": "2001-07", "medio": 1.6814, "postos": 18708})
        self.assertEqual(len(mensal["gasolina-comum"]), 2)
        self.assertEqual(mensal["glp"][0]["medio"], 17.1949)

    def test_estados(self):
        mensal = fc.mensal_estados((FIX / "lpc_mensal_estados_exemplo.xlsx").read_bytes())
        self.assertEqual(mensal["SP"]["gasolina-comum"][-1], {"mes": "2026-11", "medio": 6.36})
        self.assertEqual(mensal["SP"]["glp"][0]["medio"], 115.0)
        self.assertNotIn("etanol", mensal["SP"])

    def test_juntar_sem_repetir_mes(self):
        junto = fc._juntar_mensal([
            {"gasolina-comum": [{"mes": "2026-10", "medio": 6.30, "postos": 1}]},
            {"gasolina-comum": [{"mes": "2026-10", "medio": 6.31, "postos": 1},
                                {"mes": "2026-11", "medio": 6.36, "postos": 1}]},
        ])
        self.assertEqual([p["medio"] for p in junto["gasolina-comum"]], [6.31, 6.36])


def _retrato_completo() -> dict:
    semana = {"inicio": "2026-12-13", "fim": "2026-12-19",
              "brasil": {p["chave"]: {"medio": 5.0} for p in cc.PRODUTOS},
              "estados": {e["uf"]: {"regiao": e["regiao"], "gasolina-comum": {"medio": 6.0},
                                    "glp": {"medio": 110.0}} for e in cc.ESTADOS}}
    mensal_br = {p["chave"]: [{"mes": "2026-11", "medio": 5.0, "postos": 10}] * 61
                 for p in cc.PRODUTOS}
    mensal_uf = {e["uf"]: {"gasolina-comum": [{"mes": "2026-11", "medio": 6.0}],
                           "glp": [{"mes": "2026-11", "medio": 110.0}]} for e in cc.ESTADOS}
    return {"semanas": {"2026-12-13": semana},
            "mensal": {"brasil": mensal_br, "estados": mensal_uf}}


class TestValidacao(unittest.TestCase):
    def test_retrato_completo_passa(self):
        fc.validar(_retrato_completo())

    def test_semana_sem_produto_aborta(self):
        r = _retrato_completo()
        del r["semanas"]["2026-12-13"]["brasil"]["gnv"]
        with self.assertRaises(SystemExit):
            fc.validar(r)

    def test_estado_sem_botijao_aborta(self):
        r = _retrato_completo()
        del r["semanas"]["2026-12-13"]["estados"]["SP"]["glp"]
        with self.assertRaises(SystemExit):
            fc.validar(r)


class TestRetrato(unittest.TestCase):
    """O retrato commitado em data/ é o que as páginas leem: íntegro e atual."""

    @classmethod
    def setUpClass(cls):
        caminho = ROOT / "data" / "combustiveis.json"
        if not caminho.exists():
            raise unittest.SkipTest("data/combustiveis.json ainda não coletado")
        cls.retrato = json.loads(caminho.read_text(encoding="utf-8"))

    def test_retrato_valido_contra_o_catalogo(self):
        fc.validar(self.retrato)

    def test_semana_atual_e_a_mais_recente(self):
        semanas = self.retrato["semanas"]
        atual = semanas[max(semanas)]
        self.assertEqual(atual["inicio"], max(semanas))
        self.assertLess(atual["inicio"], atual["fim"])

    def test_historico_mensal_comeca_em_2001(self):
        for p in cc.PRODUTOS:
            pontos = self.retrato["mensal"]["brasil"][p["chave"]]
            self.assertEqual(pontos[0]["mes"], "2001-07", p["chave"])
            self.assertGreater(len(pontos), 250, p["chave"])


if __name__ == "__main__":
    unittest.main()
