"""Coleta das taxas de juros por instituição (Olinda taxaJuros v2 do BCB).

Sem rede: a tabela de modalidades é conferida contra o ParametrosConsulta
real da fonte, gravado em tests/fixtures/parametros_juros.json em 27/12/2026
(29 combinações), e as funções de janela e ordenação rodam sobre linhas de
exemplo no formato da fonte.

    python -m unittest tests.test_juros_coleta -v
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import fetch_juros as fj  # noqa: E402
import juros_modalidades as jm  # noqa: E402

PARAMETROS = json.loads(
    (ROOT / "tests" / "fixtures" / "parametros_juros.json").read_text(encoding="utf-8"))["value"]


class TestTabelaModalidades(unittest.TestCase):
    def test_29_combinacoes(self):
        self.assertEqual(len(jm.MODALIDADES), 29)
        self.assertEqual(len(jm.POR_CHAVE), 29)

    def test_slugs_unicos_e_validos(self):
        slugs = [m["slug"] for m in jm.MODALIDADES]
        self.assertEqual(len(set(slugs)), 29)
        for s in slugs:
            self.assertRegex(s, r"^[a-z0-9]+(-[a-z0-9]+)*$")

    def test_tipos(self):
        tipos = [m["tipo"] for m in jm.MODALIDADES]
        self.assertEqual(tipos.count("diaria"), 23)
        self.assertEqual(tipos.count("mensal"), 6)

    def test_tabela_confere_com_a_fonte(self):
        fonte = fj.conferir_parametros(PARAMETROS)
        self.assertEqual(len(fonte), 29)
        for chave, m in jm.POR_CHAVE.items():
            self.assertEqual(fonte[chave]["segmento"], m["segmento"])

    def test_fonte_com_combinacao_nova_aborta(self):
        adulterado = PARAMETROS + [{
            "codigoSegmento": "1", "segmento": "Pessoa Física",
            "codigoModalidade": "999999", "modalidade": "Modalidade inventada",
            "tipoModalidade": "D"}]
        with self.assertRaises(SystemExit):
            fj.conferir_parametros(adulterado)

    def test_serie_media_so_no_imobiliario_de_mercado(self):
        com_media = {m["slug"] for m in jm.MODALIDADES if m["serie_media"]}
        self.assertEqual(com_media, {
            "financiamento-imobiliario-taxas-de-mercado-prefixado",
            "financiamento-imobiliario-taxas-de-mercado-tr",
            "financiamento-imobiliario-taxas-de-mercado-ipca"})
        for m in jm.MODALIDADES:
            if m["serie_media"]:
                self.assertEqual(m["serie_media"], 20772)


def _linha(inicio, posicao, nome, taxa_mes, taxa_ano=10.0):
    return {"InicioPeriodo": inicio, "FimPeriodo": "2026-12-10",
            "InstituicaoFinanceira": nome, "cnpj8": "00000000",
            "Posicao": posicao, "TaxaJurosAoMes": taxa_mes, "TaxaJurosAoAno": taxa_ano}


class TestJanelaEOrdenacao(unittest.TestCase):
    def test_instituicoes_ordenadas_por_taxa_com_desempate_da_fonte(self):
        linhas = [_linha("2026-12-04", 2, "BANCO B", 3.5),
                  _linha("2026-12-04", 1, "BANCO A", 3.5),
                  _linha("2026-12-04", 3, "BANCO C", 0.0)]
        saida = fj._instituicoes(linhas)
        self.assertEqual([i["nome"] for i in saida], ["BANCO C", "BANCO A", "BANCO B"])

    def test_taxa_zero_fica(self):
        saida = fj._instituicoes([_linha("2026-12-04", 1, "BANCO Z", 0.0, 0.0)])
        self.assertEqual(saida[0]["taxa_mes"], 0.0)
        self.assertEqual(saida[0]["taxa_ano"], 0.0)


class TestRetrato(unittest.TestCase):
    """O retrato commitado em data/ é o que as páginas leem: íntegro e atual."""

    @classmethod
    def setUpClass(cls):
        caminho = ROOT / "data" / "taxas_juros.json"
        if not caminho.exists():
            raise unittest.SkipTest("data/taxas_juros.json ainda não coletado")
        cls.retrato = json.loads(caminho.read_text(encoding="utf-8"))

    def test_retrato_tem_as_29_modalidades(self):
        slugs = {m["slug"] for m in self.retrato["modalidades"]}
        self.assertEqual(slugs, set(jm.POR_SLUG))

    def test_toda_modalidade_tem_instituicao_e_janela(self):
        for m in self.retrato["modalidades"]:
            self.assertGreater(len(m["instituicoes"]), 0, m["slug"])
            if m["tipo"] == "diaria":
                self.assertRegex(m["inicio"], r"^\d{4}-\d{2}-\d{2}$")
                self.assertRegex(m["fim"], r"^\d{4}-\d{2}-\d{2}$")
            else:
                self.assertRegex(m["ano_mes"], r"^\d{4}-\d{2}$")

    def test_instituicoes_ordenadas_no_retrato(self):
        for m in self.retrato["modalidades"]:
            taxas = [i["taxa_mes"] for i in m["instituicoes"]]
            self.assertEqual(taxas, sorted(taxas), m["slug"])


if __name__ == "__main__":
    unittest.main()
