"""A entrada dos combustíveis na página de dados abertos (/dados/).

A seção da ANP é a segunda fonte fora do SGS e a primeira fora do Banco
Central: a entrada dela na /dados/ precisa existir, ficar separada dos
arquivos do SGS, trazer a ANP como produtora e a licença aberta do
Decreto nº 8.777/2016, e o rodapé de base do site não pode mais dizer que
os dados vêm só do SGS.

    python -m unittest tests.test_combustiveis_dados -v
"""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DADOS = (ROOT / "docs" / "dados" / "index.html").read_text(encoding="utf-8")
RODAPE = (ROOT / "partials" / "rodape.html").read_text(encoding="utf-8")


class TestBlocoCombustiveis(unittest.TestCase):
    def test_bloco_presente_e_separado(self):
        self.assertIn('id="comb-t"', DADOS)
        self.assertIn("Levantamento de Preços de Combustíveis da ANP", DADOS)
        self.assertIn("/data/combustiveis.csv", DADOS)
        self.assertIn("/data/combustiveis.json", DADOS)

    def test_dataset_da_anp_no_catalogo(self):
        blocos = re.findall(r'<script type="application/ld\+json">(.*?)</script>', DADOS, re.S)
        catalogo = next(json.loads(b) for b in blocos if '"DataCatalog"' in b)
        ds = next(d for d in catalogo["dataset"] if "ANP" in d["name"])
        self.assertIn("Agência Nacional do Petróleo", ds["creator"]["name"])
        self.assertIn("d8777", ds["license"])
        self.assertTrue(ds["temporalCoverage"].startswith("2001-07"),
                        ds["temporalCoverage"])

    def test_descricao_e_citacao_mencionam_a_anp(self):
        self.assertIn("combustíveis do Levantamento de Preços de Combustíveis da ANP", DADOS)
        citar = DADOS.split('id="citar-t"')[1]
        self.assertIn("Agência Nacional do Petróleo", citar)

    def test_rodape_nao_afirma_origem_unica(self):
        self.assertNotIn("Dados via SGS do Banco Central", RODAPE)
        self.assertIn("Banco Central e ANP", RODAPE)


if __name__ == "__main__":
    unittest.main()
