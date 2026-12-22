"""Guias em /guias/: páginas geradas, ligadas ao sitemap e sem lacunas no texto.

    python -m unittest tests.test_guias -v
"""

from __future__ import annotations

import re
import sys
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_guias  # noqa: E402


class _Blocos(HTMLParser):
    """Spans dos elementos pedidos, para recortar sem regex de tag."""

    def __init__(self, fonte: str, tags: set[str]):
        super().__init__(convert_charrefs=False)
        self._fonte = fonte
        self._tags = tags
        self._inicios = [0] + [m.end() for m in re.finditer("\n", fonte)]
        self.spans: list[tuple[int, int]] = []
        self._aberto: int | None = None

    def _pos(self) -> int:
        linha, col = self.getpos()
        return self._inicios[linha - 1] + col

    def handle_starttag(self, tag, attrs):
        if tag in self._tags and self._aberto is None:
            self._aberto = self._pos()

    def handle_startendtag(self, tag, attrs):
        if tag in self._tags:
            ini = self._pos()
            self.spans.append((ini, ini + len(self.get_starttag_text())))

    def handle_endtag(self, tag):
        if tag in self._tags and self._aberto is not None:
            ini = self._pos()
            self.spans.append((self._aberto, self._fonte.index(">", ini) + 1))
            self._aberto = None


def sem_blocos(html: str, *tags: str) -> str:
    """O HTML sem os elementos das tags dadas (script e style, no uso)."""
    p = _Blocos(html, set(tags))
    p.feed(html)
    p.close()
    partes, pos = [], 0
    for ini, fim in p.spans:
        partes.append(html[pos:ini])
        pos = fim
    partes.append(html[pos:])
    return "".join(partes)


class _Texto(HTMLParser):
    """Texto corrido: cada tag vira um espaço, o resto é o texto da página."""

    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.partes: list[str] = []

    def handle_starttag(self, tag, attrs):
        self.partes.append(" ")

    def handle_startendtag(self, tag, attrs):
        self.partes.append(" ")

    def handle_endtag(self, tag):
        self.partes.append(" ")

    def handle_data(self, data):
        self.partes.append(data)

    def handle_entityref(self, name):
        self.partes.append(f"&{name};")

    def handle_charref(self, name):
        self.partes.append(f"&#{name};")

    def handle_comment(self, data):
        self.partes.append(" ")

    def handle_decl(self, decl):
        self.partes.append(" ")


def texto_de(html: str) -> str:
    """O texto da página sem as tags, para conferir frases e palavras."""
    p = _Texto()
    p.feed(html)
    p.close()
    return "".join(p.partes)

SLUGS = ("reajuste-de-aluguel", "ipca-igpm-inpc-igpdi", "como-calcular-acumulado",
         "correcao-monetaria", "selic", "dolar-ptax")


class Guias(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.saida = build_guias.gerar()

    def test_gera_hub_e_seis_guias(self):
        esperado = {"guias/index.html"} | {f"guias/{s}/index.html" for s in SLUGS}
        self.assertEqual(set(self.saida), esperado)

    def test_hub_lista_todos_os_guias(self):
        hub = self.saida["guias/index.html"]
        for s in SLUGS:
            self.assertIn(f'href="{s}/"', hub)

    def test_cada_guia_tem_titulo_faq_e_canonical(self):
        for s in SLUGS:
            html = self.saida[f"guias/{s}/index.html"]
            self.assertIn(f'<link rel="canonical" href="https://observatoriodetaxas.tec.br/guias/{s}/"/>', html)
            self.assertEqual(html.count("<h1>"), 1, s)
            self.assertIn('"@type": "FAQPage"', html)
            self.assertIn("Perguntas e respostas", html)

    def test_texto_sem_valor_faltando(self):
        for rel, html in self.saida.items():
            texto = texto_de(html)
            self.assertNotIn("None", texto, rel)
            self.assertNotIn("nan%", texto, rel)
            self.assertNotIn("{", sem_blocos(html, "style", "script"), rel)

    def test_guias_publicados_estao_no_sitemap(self):
        sitemap = (ROOT / "docs" / "sitemap.xml").read_text(encoding="utf-8")
        self.assertIn("<loc>https://observatoriodetaxas.tec.br/guias/</loc>", sitemap)
        for s in SLUGS:
            self.assertIn(f"<loc>https://observatoriodetaxas.tec.br/guias/{s}/</loc>", sitemap)


if __name__ == "__main__":
    unittest.main()
