"""Correções da auditoria pré-revisão do AdSense (16/12/2026)."""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"


class TestAutoriaESitemap(unittest.TestCase):
    def test_sobre_nomeia_autor(self):
        self.assertIn("Leandro Borges Pereira", (DOCS / "sobre/index.html").read_text(encoding="utf-8"))

    def test_noticias_e_guias_com_byline_e_author_person(self):
        noticia = next((DOCS / "noticias").glob("*/index.html")).read_text(encoding="utf-8")
        guia = next((DOCS / "guias").glob("*/index.html")).read_text(encoding="utf-8")
        for html in (noticia, guia):
            self.assertIn("Por Leandro Borges Pereira", html)
            self.assertIn('"@type": "Person"', html)

    def test_sitemap_sem_paginas_ferramenta_fracas(self):
        sitemap = (DOCS / "sitemap.xml").read_text(encoding="utf-8")
        self.assertNotIn("/historico/</loc>", sitemap)
        self.assertNotIn("/retransmissora.html</loc>", sitemap)
        self.assertNotIn("/embed.html</loc>", sitemap)
        # reajuste por mês continua: é o produto e traz tráfego
        self.assertIn("/reajuste/", sitemap)

    def test_home_noticias_e_guias_antes_do_catalogo(self):
        home = (DOCS / "index.html").read_text(encoding="utf-8")
        self.assertLess(home.find('id="noticias-sec"'), home.find('id="catalogo"'))
        self.assertLess(home.find('id="guias-sec"'), home.find('id="catalogo"'))


if __name__ == "__main__":
    unittest.main()
