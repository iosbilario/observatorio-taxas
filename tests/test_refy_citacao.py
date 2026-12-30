"""Citação de fonte no padrão da família Citation do Refy Design (PR piloto).

A especificação veio do MCP do Refy (refy_component da família Citation,
@refy-design/web 1.43.0): marcador [n] junto da afirmação, numerado na
ordem das fontes, com título, trecho e link da fonte ao apontar, focar ou
tocar; Tab foca e abre, Enter ou Espaço fixa ou fecha, Esc fecha.

Este piloto aplica o padrão em dois lugares, e só neles:

  - a seção "Fontes consultadas" da notícia da PNAD de novembro de 2026
    (scripts/build_noticias.py), fontes 1 a 3 (o item 4 é a nota da foto,
    que não é fonte de afirmação e fica sem marcador);
  - a seção "Fontes oficiais" do comparador de renda fixa
    (scripts/build_calculadoras.py), fontes 1 a 6.

O marcador e o cartão são gerados por marca_citacao, em
scripts/build_ferramentas.py; o estilo mora em docs/citacao.css (folha
própria do piloto, ligada só nas duas páginas, para não mudar o hash de
cache da folha compartilhada no site inteiro) e o comportamento de
toque e teclado em docs/citacao.js, exercitado de verdade pela bancada
de Node, tests/citacao_harness.js.

    python -m unittest tests.test_refy_citacao -v
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

DOCS = ROOT / "docs"
NOTICIA = (DOCS / "noticias"
           / "desocupacao-5-por-cento-novembro-2026-menor-serie" / "index.html")
COMPARADOR = DOCS / "comparador-renda-fixa" / "index.html"


class TestMarcaCitacao(unittest.TestCase):
    def test_estrutura_do_marcador_e_do_cartao(self):
        from build_ferramentas import marca_citacao
        html = marca_citacao(2, "Título da fonte", "Trecho que sustenta.",
                             "https://exemplo.org/fonte", "Exemplo")
        self.assertIn('<button type="button" class="cit-marca"', html)
        self.assertIn('aria-expanded="false"', html)
        self.assertIn('aria-label="Fonte 2: Título da fonte"', html)
        self.assertIn(">[2]</button>", html)
        self.assertIn('<span class="cit-titulo">Título da fonte</span>', html)
        self.assertIn('<span class="cit-trecho">Trecho que sustenta.</span>', html)
        self.assertIn('<a class="cit-link" href="https://exemplo.org/fonte">'
                      "Ver a fonte em Exemplo</a>", html)

    def test_sem_link_o_cartao_mostra_titulo_e_trecho(self):
        from build_ferramentas import marca_citacao
        html = marca_citacao(3, "Fonte sem link", "Trecho.")
        self.assertNotIn("cit-link", html)
        self.assertIn("Fonte sem link", html)

    def test_escapa_html_dos_campos(self):
        from build_ferramentas import marca_citacao
        html = marca_citacao(1, 'A <b> & "c"', "x < y")
        self.assertNotIn("<b>", html)
        self.assertIn("&lt;b&gt;", html)
        self.assertIn("&quot;c&quot;", html)


class TestNoticiaPnad(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = NOTICIA.read_text(encoding="utf-8")

    def test_tres_marcadores_na_secao_de_fontes(self):
        fontes = self.html.split("Fontes consultadas", 1)[1]
        self.assertEqual(fontes.count('class="cit-marca"'), 3)
        for n in (1, 2, 3):
            self.assertIn(f">[{n}]</button>", fontes)

    def test_cartoes_tem_titulo_trecho_e_os_links_das_fontes(self):
        for trecho in (
            "PNAD Contínua: taxa de desocupação é de 5,0 por cento",
            "103,8 milhões",
            "SGS, série 24369",
            "SGS, séries 432 e 13522",
            "Ver a fonte em IBGE",
            "Ver a fonte em Banco Central do Brasil",
            "agenciadenoticias.ibge.gov.br",
            "bcdata.sgs.24369",
        ):
            self.assertIn(trecho, self.html)

    def test_nota_da_foto_sem_marcador(self):
        fontes = self.html.split("Fontes consultadas", 1)[1]
        item_foto = fontes.split("<li>Imagem: esta notícia", 1)[1].split("</li>", 1)[0]
        self.assertNotIn("cit-marca", item_foto)

    def test_script_e_folha_da_citacao_carregados(self):
        self.assertIn('<script src="../../citacao.js" defer></script>', self.html)
        self.assertIn('<link rel="stylesheet" href="../../citacao.css"/>', self.html)


class TestComparadorFontes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = COMPARADOR.read_text(encoding="utf-8")

    def test_seis_marcadores_nas_fontes_oficiais(self):
        fontes = self.html.split("Fontes oficiais", 1)[1]
        self.assertEqual(fontes.count('class="cit-marca"'), 6)
        for n in range(1, 7):
            self.assertIn(f">[{n}]</button>", fontes)

    def test_cartoes_das_leis_e_das_series(self):
        for trecho in (
            "Lei nº 11.033/2004, art. 1º: tabela regressiva do IR",
            "Decreto nº 6.306/2007, art. 32 e Anexo: tabela do IOF",
            "Lei nº 15.588/2026, arts. 36 e 38",
            "SGS, série 4389",
            "SGS, série 433",
            "Custódia do Tesouro Direto: 0,20 por cento ao ano",
            "Ver a fonte em Planalto",
            "Ver a fonte em Tesouro Direto",
        ):
            self.assertIn(trecho, self.html)

    def test_script_e_folha_da_citacao_carregados(self):
        self.assertIn('<script src="/citacao.js" defer></script>', self.html)
        self.assertIn('<link rel="stylesheet" href="/citacao.css"/>', self.html)


class TestEstiloEComportamento(unittest.TestCase):
    def test_css_do_padrao_na_folha_propria_do_piloto(self):
        css = (DOCS / "citacao.css").read_text(encoding="utf-8")
        for trecho in (".cit-marca", ".cit-cartao", ".cit:focus-within .cit-cartao",
                       ".cit.aberta .cit-cartao", "prefers-reduced-transparency"):
            self.assertIn(trecho, css)

    @unittest.skipUnless(shutil.which("node"), "node não disponível")
    def test_bancada_do_script(self):
        bancada = ROOT / "tests" / "citacao_harness.js"
        r = subprocess.run(
            ["node", str(bancada), str(DOCS / "citacao.js")],
            capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("ok - Esc devolve o foco ao marcador", r.stdout)


if __name__ == "__main__":
    unittest.main()
