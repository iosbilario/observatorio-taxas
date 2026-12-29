"""Dados abertos em CSV e a página /dados/, gerados por scripts/build_dados.py.

    python -m unittest tests.test_dados -v
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

import build_dados as bd  # noqa: E402
from servidor_mcp import catalogo as cat  # noqa: E402

CFG = yaml.safe_load((ROOT / "config.yml").read_text(encoding="utf-8"))["series"]


class TestCsv(unittest.TestCase):
    def test_toda_serie_tem_csv_no_formato_excel_brasileiro(self):
        for s in CFG:
            cod = s["codigo"]
            arq = DOCS / "data" / f"{cod}_history.csv"
            self.assertTrue(arq.is_file(), cod)
            texto = arq.read_bytes().decode("utf-8")
            self.assertTrue(texto.startswith("﻿data;valor\r\n"), cod)
            linhas = texto.strip().split("\r\n")
            bruto = json.loads((ROOT / "data" / f"{cod}_history.json").read_text(encoding="utf-8"))
            self.assertEqual(len(linhas) - 1, len(bruto), cod)
            ultima = max(bruto, key=lambda p: bd.bi.parse_date(p["data"]))
            self.assertEqual(linhas[-1], f"{ultima['data']};{str(ultima['valor']).replace('.', ',')}", cod)
            self.assertNotIn(".", linhas[-1].split(";")[1], cod)

    def test_pagina_dados_lista_todas_as_series_com_licenca(self):
        html = (DOCS / "dados" / "index.html").read_text(encoding="utf-8")
        for s in CFG:
            cod = s["codigo"]
            self.assertIn(f"/data/{cod}_history.csv", html, cod)
            self.assertIn(f"/data/{cod}_history.json", html, cod)
            self.assertIn(cat.SERIES[cod]["produtor"]["nome"], html, cod)
        self.assertIn("ODbL 1.0", html)
        self.assertIn("Como citar", html)

    def test_pagina_dados_tem_secao_dataset_das_series(self):
        html = (DOCS / "dados" / "index.html").read_text(encoding="utf-8")
        self.assertIn("Dataset das séries", html)
        self.assertIn("https://www.kaggle.com/datasets/iosbilario/observatorio-de-taxas", html)
        self.assertIn("https://huggingface.co/datasets/iosbilario/observatorio-de-taxas", html)
        self.assertIn(
            "https://www.kaggle.com/code/iosbilario/brazilian-indicators-explorando-o-dataset",
            html)
        self.assertIn(
            "https://www.kaggle.com/writeups/iosbilario/observatrio-de-taxas-an-open-dataset-of-brazilia",
            html)
        self.assertIn("https://zenodo.org/records/25758474", html)
        self.assertIn("10.5281/zenodo.25758473", html)
        self.assertIn("10.6084/m9.figshare.35510752", html)
        self.assertIn("10.6084/m9.figshare.35510770", html)
        self.assertIn("10.6084/m9.figshare.c.8945494", html)
        # Mendeley segue em moderação, sem DOI ativo: não pode ser listado.
        self.assertNotIn("10.17632", html)
        self.assertIn("105 arquivos de dados", html)
        self.assertIn("Decreto nº 8.777/2016", html)
        self.assertIn("10.5281/zenodo.24151062", html)

    def test_pagina_dados_en_tem_secao_dataset(self):
        html = (DOCS / "en" / "dados" / "index.html").read_text(encoding="utf-8")
        self.assertIn("The series as a dataset", html)
        self.assertIn("https://www.kaggle.com/datasets/iosbilario/observatorio-de-taxas", html)
        self.assertIn("https://huggingface.co/datasets/iosbilario/observatorio-de-taxas", html)
        self.assertIn(
            "https://www.kaggle.com/code/iosbilario/brazilian-indicators-explorando-o-dataset",
            html)
        self.assertIn(
            "https://www.kaggle.com/writeups/iosbilario/observatrio-de-taxas-an-open-dataset-of-brazilia",
            html)
        self.assertIn("Writeup on Kaggle", html)
        self.assertIn("https://zenodo.org/records/25758474", html)
        self.assertIn("10.5281/zenodo.25758473", html)
        self.assertIn("10.6084/m9.figshare.35510752", html)
        self.assertIn("10.6084/m9.figshare.35510770", html)
        self.assertIn("10.6084/m9.figshare.c.8945494", html)
        # Mendeley is still in moderation, with no active DOI: not listed.
        self.assertNotIn("10.17632", html)

    def test_pagina_do_indicador_liga_o_csv(self):
        html = (DOCS / "indicadores" / "meta-selic" / "index.html").read_text(encoding="utf-8")
        self.assertIn("/data/432_history.csv", html)
        self.assertIn("/dados/", html)


if __name__ == "__main__":
    unittest.main()
