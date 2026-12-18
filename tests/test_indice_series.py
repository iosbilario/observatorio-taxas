"""Índices e contagens de navegação conferem com o catálogo de séries.

Regressão de 18/12/2026: o site foi de 27 para 48 séries, as páginas novas
entraram no ar, mas textos de navegação seguiram dizendo 27 (a lateral da
home dizia "Todos os 27 indicadores" e o núcleo EN falava em "23 more" e
"24 more", que somavam 27). A página /indicadores/ em si já derivava do
config, mas nada na suíte comparava o HTML gerado com o total do catálogo.

Aqui a fonte da verdade é config.yml (a mesma da coleta e do hub PT),
cruzada com o catálogo do MCP (servidor_mcp/catalogo.py), com PAGINAS
(build_indicadores) e com SERIES_EN (build_en). Se uma série entrar no
config e faltar em qualquer lista, ou se algum índice/contagem publicado
divergir do total, este teste falha nomeando a superfície.

    python -m unittest tests.test_indice_series -v
"""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

import build_en  # noqa: E402
import build_indicadores as bi  # noqa: E402
from servidor_mcp import catalogo as cat  # noqa: E402

CFG = yaml.safe_load((ROOT / "config.yml").read_text(encoding="utf-8"))["series"]
CODIGOS = {s["codigo"] for s in CFG}
TOTAL = len(CODIGOS)
SLUGS = {bi.PAGINAS[c]["slug"] for c in CODIGOS}
TEMAS = {s["grupo"] for s in CFG}


def ler(*partes: str) -> str:
    return DOCS.joinpath(*partes).read_text(encoding="utf-8")


class TestFontesUnicas(unittest.TestCase):
    def test_listas_de_series_sao_as_mesmas(self):
        self.assertEqual(CODIGOS, set(cat.SERIES), "config.yml x servidor_mcp/catalogo.py")
        self.assertEqual(CODIGOS, set(bi.PAGINAS), "config.yml x build_indicadores.PAGINAS")
        self.assertEqual(CODIGOS, set(build_en.SERIES_EN), "config.yml x build_en.SERIES_EN")


class TestHubPT(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.hub = ler("indicadores", "index.html")

    def test_hub_lista_todas_as_series(self):
        linhas = re.findall(r'<tr><td><a href="[^"]+">', self.hub)
        self.assertEqual(TOTAL, len(linhas))
        for slug in SLUGS:
            self.assertIn(f"/indicadores/{slug}/", self.hub, slug)

    def test_hub_diz_o_total_certo(self):
        self.assertIn(f"Os {TOTAL} indicadores acompanhados", self.hub)
        self.assertNotIn("27 indicadores", self.hub)

    def test_hub_e_uma_tabela_so_com_grupos_dentro(self):
        # Regressão de layout de 18/12/2026: uma tabela por grupo fazia as
        # colunas nascerem tortas de um grupo para o outro. O hub tem que ser
        # uma tabela única, com uma linha de cabeçalho por tema.
        self.assertEqual(1, self.hub.count('class="tabela-hub tabela-indicadores"'))
        self.assertEqual(len(TEMAS), self.hub.count('class="grupo-linha"'))


class TestHubEN(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.hub = ler("en", "indicadores", "index.html")

    def test_hub_en_lista_todas_as_series(self):
        linhas = re.findall(r'<tr><td><a href="[^"]+">', self.hub)
        self.assertEqual(TOTAL, len(linhas))
        for slug in SLUGS:
            self.assertIn(f'href="{slug}/"', self.hub, slug)

    def test_hub_en_sem_contagem_velha(self):
        self.assertNotIn("23 more", self.hub)
        self.assertIn(f"and {TOTAL - 4} more official Brazilian series", self.hub)

    def test_hub_en_agrupado_como_o_pt(self):
        self.assertEqual(len(TEMAS), self.hub.count('class="grupo-linha"'))


class TestHomeEContagens(unittest.TestCase):
    def test_home_pt(self):
        home = ler("index.html")
        self.assertIn(f"Todos os {TOTAL} indicadores", home)
        self.assertIn(f"{TOTAL} séries em {len(TEMAS)} temas", home)
        por_tema = {}
        for s in CFG:
            por_tema[s["grupo"]] = por_tema.get(s["grupo"], 0) + 1
        bloco = re.search(r"<!-- mais:inicio -->(.*?)<!-- mais:fim -->", home, re.S).group(1)
        for grupo, n in por_tema.items():
            self.assertIn(f"{n} séries", bloco, grupo)

    def test_home_en(self):
        home = ler("en", "index.html")
        self.assertIn(f"All {TOTAL} series", home)
        self.assertNotIn("23 more", home)
        self.assertNotIn("24 more", home)

    def test_dados_pt_e_en_listam_todas(self):
        dados = ler("dados", "index.html")
        slugs_dados = {m for m in re.findall(r"indicadores/([a-z0-9-]+)/", dados)} & SLUGS
        self.assertEqual(SLUGS, slugs_dados)
        dados_en = ler("en", "dados", "index.html")
        slugs_en = {m for m in re.findall(r"indicadores/([a-z0-9-]+)/", dados_en)} & SLUGS
        self.assertEqual(SLUGS, slugs_en)

    def test_llms_e_sitemap(self):
        llms = ler("llms.txt")
        self.assertIn(f"{TOTAL} séries", llms)
        sitemap = ler("sitemap.xml")
        for slug in SLUGS:
            self.assertIn(f"/indicadores/{slug}/", sitemap, slug)


if __name__ == "__main__":
    unittest.main()
