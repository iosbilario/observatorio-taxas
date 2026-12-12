"""Resumo do mês compartilhável, gerado por scripts/build_resumo.py.

    python -m unittest tests.test_resumo -v
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

import build_indicadores as bi  # noqa: E402
import build_resumo as br  # noqa: E402


class TestResumo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ano, cls.mes, cls.itens = br.numeros()
        cls.html = (DOCS / "resumo-do-mes" / "index.html").read_text(encoding="utf-8")

    def test_pagina_traz_numeros_fontes_e_texto_pronto(self):
        self.assertIn(f"fechamento de {bi.MESES[self.mes - 1]} de {self.ano}", self.html)
        for rotulo, valor, fonte in self.itens:
            self.assertIn(valor, self.html, rotulo)
            self.assertIn(fonte, self.html, rotulo)
        self.assertIn("<textarea readonly", self.html)
        self.assertIn(br.RESUMO_URL, self.html)

    def test_imagem_na_identidade_e_no_og(self):
        img = Image.open(DOCS / "resumo-do-mes" / "resumo.png")
        self.assertEqual(img.size, (1200, 630))
        self.assertIn(f'og:image" content="{br.RESUMO_URL}resumo.png"', self.html)

    def test_resumo_no_sitemap(self):
        sitemap = (DOCS / "sitemap.xml").read_text(encoding="utf-8")
        self.assertIn(br.RESUMO_URL, sitemap)


if __name__ == "__main__":
    unittest.main()
