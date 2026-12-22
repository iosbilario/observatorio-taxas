"""Núcleo em inglês (docs/en/, scripts/build_en.py, scripts/nucleo_en.py).

Garante paridade PT/EN do núcleo, hreflang recíproco, seletor de idioma
presente apontando para a página equivalente e nenhum texto pt óbvio
vazando nas páginas EN.

    python -m unittest tests.test_nucleo_en -v
"""

from __future__ import annotations

import re
import sys
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
sys.path.insert(0, str(ROOT / "scripts"))


class _Recortes(HTMLParser):
    """Spans a recortar do corpo: comentários, scripts e atributos href.

    O parser entrega a posição de cada peça no texto original, então o
    recorte é exato e o resto do HTML fica byte a byte igual, sem regex
    de tag. O href é localizado varrendo a lista de atributos do texto
    cru da tag, atributo por atributo.
    """

    def __init__(self, fonte: str):
        super().__init__(convert_charrefs=False)
        self._fonte = fonte
        self._inicios = [0] + [m.end() for m in re.finditer("\n", fonte)]
        self.spans: list[tuple[int, int]] = []
        self._script_aberto: int | None = None

    def _pos(self) -> int:
        linha, col = self.getpos()
        return self._inicios[linha - 1] + col

    def handle_comment(self, data):
        ini = self._pos()
        if self._fonte.startswith("<!--", ini):
            self.spans.append((ini, self._fonte.index("-->", ini) + 3))

    def handle_starttag(self, tag, attrs):
        if tag == "script":
            if self._script_aberto is None:
                self._script_aberto = self._pos()
            return
        self._href(tag, attrs)

    def handle_startendtag(self, tag, attrs):
        if tag != "script":
            self._href(tag, attrs)

    def handle_endtag(self, tag):
        if tag == "script" and self._script_aberto is not None:
            ini = self._pos()
            self.spans.append((self._script_aberto, self._fonte.index(">", ini) + 1))
            self._script_aberto = None

    def _href(self, tag, attrs):
        if not any(nome == "href" for nome, _ in attrs):
            return
        bruto = self.get_starttag_text()
        base = self._pos()
        i, n = 1 + len(tag), len(bruto)
        while i < n:
            while i < n and bruto[i] in " \t\r\n/":
                i += 1
            if i >= n or bruto[i] == ">":
                break
            ini_nome = i
            while i < n and bruto[i] not in "= \t\r\n/>":
                i += 1
            nome = bruto[ini_nome:i].lower()
            j = i
            while j < n and bruto[j] in " \t\r\n":
                j += 1
            if j < n and bruto[j] == "=":
                j += 1
                while j < n and bruto[j] in " \t\r\n":
                    j += 1
                if j < n and bruto[j] in "\"'":
                    fim_valor = bruto.index(bruto[j], j + 1) + 1
                else:
                    fim_valor = j
                    while fim_valor < n and bruto[fim_valor] not in " \t\r\n>":
                        fim_valor += 1
                if nome == "href":
                    self.spans.append((base + ini_nome, base + fim_valor))
                i = fim_valor
            else:
                i = j


def sem_ruido(corpo: str) -> str:
    """O corpo sem comentários, sem scripts e sem os href das âncoras."""
    p = _Recortes(corpo)
    p.feed(corpo)
    p.close()
    partes, pos = [], 0
    for ini, fim in sorted(p.spans):
        partes.append(corpo[pos:ini])
        pos = fim
    partes.append(corpo[pos:])
    return "".join(partes)

import nucleo_en  # noqa: E402
import sync_nav  # noqa: E402

BASE = "https://observatoriodetaxas.tec.br"
NUCLEO = sync_nav.NUCLEO

# Palavras pt que não podem aparecer no corpo visível das páginas EN.
# (Nomes próprios e siglas ficam de fora: Observatório, Selic, IPCA, Tesouro.)
VAZAMENTOS = ["Indicadores", "Calculadoras", "correção", "reajuste", "página",
              "série histórica", "última", "coleta", "histórico desde",
              "Dados abertos", "Painel", "Estrela", "janeiro", "fevereiro",
              "março", "abril", "maio", "junho", "julho", "agosto",
              "setembro", "outubro", "novembro", "dezembro", "milhões"]


def ler(rel: str) -> str:
    return (DOCS / rel).read_text(encoding="utf-8")


def arquivo(caminho: str) -> str:
    return caminho + "index.html" if caminho == "" or caminho.endswith("/") else caminho


class TestParidade(unittest.TestCase):
    def test_toda_pagina_do_nucleo_tem_par_en(self):
        for caminho in sorted(NUCLEO):
            self.assertTrue((DOCS / arquivo(caminho)).is_file(), caminho)
            self.assertTrue((DOCS / "en" / arquivo(caminho)).is_file(), f"en/{caminho}")

    def test_nenhuma_pagina_en_fora_do_nucleo(self):
        for p in (DOCS / "en").rglob("index.html"):
            rel = p.parent.relative_to(DOCS / "en").as_posix()
            caminho = "" if rel == "." else rel + "/"
            self.assertIn(caminho, NUCLEO, caminho)

    def test_lang_e_canonical_en(self):
        for caminho in sorted(NUCLEO):
            html = ler("en/" + arquivo(caminho))
            self.assertIn('<html lang="en"', html, caminho)
            self.assertIn(f'<link rel="canonical" href="{BASE}/en/{caminho}"/>', html, caminho)


class TestHreflang(unittest.TestCase):
    def test_hreflang_reciproco(self):
        for caminho in sorted(NUCLEO):
            for rel in (arquivo(caminho), "en/" + arquivo(caminho)):
                html = ler(rel)
                self.assertIn(f'hreflang="pt-BR" href="{BASE}/{caminho}"', html, rel)
                self.assertIn(f'hreflang="en" href="{BASE}/en/{caminho}"', html, rel)
                self.assertIn(f'hreflang="x-default" href="{BASE}/{caminho}"', html, rel)


class TestSeletor(unittest.TestCase):
    def test_seletor_presente_nas_paginas_do_nucleo(self):
        for caminho in sorted(NUCLEO):
            pt = ler(arquivo(caminho))
            en = ler("en/" + arquivo(caminho))
            self.assertIn('class="nav-idioma"', pt, caminho)
            self.assertIn('class="nav-idioma"', en, caminho)
            self.assertIn('hreflang="en"', pt, caminho)
            self.assertIn('hreflang="pt-BR"', en, caminho)

    def test_seletor_aponta_para_equivalente(self):
        # Página de série: PT -> EN da mesma série e volta.
        pt = ler("indicadores/ipca/index.html")
        m = re.search(r'class="nav-idioma".*?href="([^"]+)"', pt, re.S)
        self.assertTrue(m.group(1).endswith("en/indicadores/ipca/"), m.group(1))
        en = ler("en/indicadores/ipca/index.html")
        m = re.search(r'class="nav-idioma".*?href="([^"]+)"', en, re.S)
        self.assertTrue(m.group(1).endswith("indicadores/ipca/index.html"), m.group(1))


class TestSemVazamentoPt(unittest.TestCase):
    def test_corpo_en_sem_texto_pt(self):
        for caminho in sorted(NUCLEO):
            html = ler("en/" + arquivo(caminho))
            corpo = html.split("</head>", 1)[1]
            # Slugs das URLs espelham o PT por desenho; o que não pode vazar é texto.
            corpo = sem_ruido(corpo)
            for palavra in VAZAMENTOS:
                self.assertNotIn(palavra, corpo, f"{caminho}: {palavra}")


class TestSitemap(unittest.TestCase):
    def test_urls_en_no_sitemap(self):
        sitemap = ler("sitemap.xml")
        for caminho in sorted(NUCLEO):
            self.assertIn(f"<loc>{BASE}/en/{caminho}</loc>", sitemap, caminho)


if __name__ == "__main__":
    unittest.main()
