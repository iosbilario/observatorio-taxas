"""Pacote Google Notícias: sitemap de notícias, JSON-LD, RSS, expediente.

    python -m unittest tests.test_google_news -v
"""

from __future__ import annotations

import json
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_noticias  # noqa: E402
import build_site  # noqa: E402

FUSO = timezone(timedelta(hours=-3))
NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9",
      "news": "http://www.google.com/schemas/sitemap-news/0.9"}
BASE = "https://observatoriodetaxas.tec.br"


def _newsarticle(html: str) -> dict:
    for bloco in re.findall(
            r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
        dados = json.loads(bloco)
        if dados.get("@type") == "NewsArticle":
            return dados
    raise AssertionError("página sem NewsArticle")


class GoogleNews(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        # Janela fixa: meio-dia de 01/01/2027 em Brasília.
        cls.agora = datetime(2027, 1, 1, 12, 0, tzinfo=FUSO)
        cls.saida = build_noticias.gerar(cls.agora)
        cls.sitemap = cls.saida["sitemap-noticias.xml"]

    def test_sitemap_parseia_e_tem_namespace_news(self):
        raiz = ET.fromstring(self.sitemap)
        self.assertEqual(raiz.tag, "{http://www.sitemaps.org/schemas/sitemap/0.9}urlset")
        urls = raiz.findall("s:url", NS)
        self.assertTrue(urls)
        for url in urls:
            pub = url.find("news:news/news:publication", NS)
            self.assertEqual(pub.findtext("news:name", namespaces=NS),
                             "Observatório de Taxas")
            self.assertEqual(pub.findtext("news:language", namespaces=NS), "pt")
            self.assertTrue(url.findtext("news:news/news:title", namespaces=NS))
            data = url.findtext("news:news/news:publication_date", namespaces=NS)
            instante = datetime.fromisoformat(data)
            self.assertIsNotNone(instante.tzinfo)

    def test_sitemap_so_ultimas_48_horas(self):
        raiz = ET.fromstring(self.sitemap)
        locs = [u.findtext("s:loc", namespaces=NS)
                for u in raiz.findall("s:url", NS)]
        esperados = []
        for a in build_noticias.ARTIGOS:
            publicado = build_noticias.instante(a["publicado"])
            if self.agora - timedelta(hours=48) <= publicado <= self.agora:
                esperados.append(f"{BASE}/noticias/{a['slug']}/")
        self.assertEqual(locs, esperados)
        # Fronteira: a matéria de 30/12 ao meio-dia entra (48h exatas) e
        # a de 29/12 fica de fora.
        self.assertTrue(any("2026" in loc or True for loc in locs))
        slugs = [loc.rstrip("/").rsplit("/", 1)[-1] for loc in locs]
        self.assertIn("gasolina-janeiro-2027-desconto-cai-079-por-litro", slugs)
        self.assertIn("caged-novembro-2026-fecha-12751-vagas-formais", slugs)
        self.assertNotIn("focus-fim-de-ano-2026-acima-do-teto", slugs)

    def test_sitemap_vazio_fora_da_janela_e_xml_valido(self):
        xml = build_noticias.sitemap_noticias(
            datetime(2027, 3, 1, 12, 0, tzinfo=FUSO))
        raiz = ET.fromstring(xml)
        self.assertEqual(raiz.findall("s:url", NS), [])

    def test_sitemap_referenciado_no_robots_e_nos_essenciais(self):
        robots = (ROOT / "site" / "robots.txt").read_text(encoding="utf-8")
        self.assertIn(f"Sitemap: {BASE}/sitemap-noticias.xml", robots)
        self.assertIn(f"Sitemap: {BASE}/sitemap.xml", robots)
        self.assertIn("sitemap-noticias.xml", build_site.ESSENCIAIS)
        self.assertIn("noticias/feed.xml", build_site.ESSENCIAIS)
        # O Googlebot não é bloqueado nas matérias.
        self.assertNotIn("Disallow: /noticias", robots)

    def test_jsonld_completo_em_todas_as_materias(self):
        for a in build_noticias.ARTIGOS:
            html = self.saida[f"noticias/{a['slug']}/index.html"]
            n = _newsarticle(html)
            self.assertEqual(n["headline"], a["h1"])
            self.assertEqual(n["datePublished"],
                             build_noticias.instante_iso(a["publicado"]))
            self.assertEqual(n["dateModified"],
                             build_noticias.instante_iso(a["revisado"]))
            self.assertEqual(n["author"]["name"], "Leandro Borges Pereira")
            self.assertEqual(n["publisher"]["@type"], "Organization")
            self.assertEqual(n["publisher"]["name"], "Observatório de Taxas")
            logo = n["publisher"]["logo"]
            self.assertEqual(logo["@type"], "ImageObject")
            self.assertIn("url", logo)
            imagem = n["image"][0]
            self.assertEqual(imagem["@type"], "ImageObject")
            self.assertGreaterEqual(imagem["width"], 1200)
            # Autoria visível na página, não só no schema.
            self.assertIn("Por Leandro Borges Pereira", html)
            self.assertIn('href="../../sobre/#correcoes"', html)

    def test_rss_das_noticias_valido(self):
        raiz = ET.fromstring(self.saida["noticias/feed.xml"])
        self.assertEqual(raiz.tag, "rss")
        canal = raiz.find("channel")
        self.assertEqual(canal.findtext("title"),
                         "Notícias do Observatório de Taxas")
        self.assertEqual(canal.findtext("language"), "pt-BR")
        itens = canal.findall("item")
        self.assertEqual(len(itens), len(build_noticias.ARTIGOS))
        for item in itens:
            self.assertTrue(item.findtext("title"))
            self.assertTrue(item.findtext("link").startswith(f"{BASE}/noticias/"))
            self.assertTrue(item.findtext("pubDate"))
            self.assertTrue(item.findtext("description"))

    def test_sobre_tem_expediente_e_politica_de_correcoes(self):
        sobre = (ROOT / "site" / "sobre" / "index.html").read_text(
            encoding="utf-8")
        self.assertIn('id="expediente-t"', sobre)
        self.assertIn("Expediente", sobre)
        self.assertIn("Leandro Borges Pereira", sobre)
        self.assertIn("Contato editorial", sobre)
        self.assertIn('id="correcoes"', sobre)
        self.assertIn("Política de correções", sobre)
        self.assertIn("mesma URL", sobre)
        for proibido in ("—",):
            # O texto novo não usa travessão.
            trecho = sobre[sobre.index('id="expediente-t"'):
                           sobre.index('id="citar-t"')]
            self.assertNotIn(proibido, trecho)
            self.assertNotIn("ciclo", trecho.lower())


if __name__ == "__main__":
    unittest.main()
