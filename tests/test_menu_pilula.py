"""Barra de menu em pílula de vidro flutuante no site todo (16/12/2026).

A pílula é a do protótipo bento Refy, aplicada pelo cabeçalho
compartilhado: partials/nav.html e nav-en.html replicados por
scripts/sync_nav.py, desenho em docs/nav.css. Nenhum item cortado,
nenhum link alterado. Aqui ficam travadas a cobertura, o inventário de
itens e controles e as regras que fazem a pílula sem quebrar o menu
compacto.

    python -m unittest tests.test_menu_pilula -v
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
NAV_CSS = (DOCS / "nav.css").read_text(encoding="utf-8")
TEMA_CSS = (DOCS / "tema.css").read_text(encoding="utf-8")
PARTIAL = (ROOT / "partials" / "nav.html").read_text(encoding="utf-8")
PARTIAL_EN = (ROOT / "partials" / "nav-en.html").read_text(encoding="utf-8")


def itens(partial: str) -> list[tuple[str, str]]:
    return re.findall(r'<a href="([^"]+)" data-nav="[^"]+"[^>]*>([^<]+)</a>', partial)


class Cobertura(unittest.TestCase):

    def test_toda_pagina_com_header_carrega_o_nav_css_versionado(self):
        com_header, sem = [], []
        for p in DOCS.rglob("*.html"):
            html = p.read_text(encoding="utf-8")
            rel = p.relative_to(DOCS).as_posix()
            if "<!-- nav:start -->" in html:
                com_header.append(rel)
                self.assertRegex(html, r'nav\.css\?v=[0-9a-f]{10}"', rel)
                self.assertIn('class="nav-site"', html, rel)
            else:
                sem.append(rel)
        # Só o embed fica fora, de propósito: o header vazaria para o
        # site de terceiros que embute o gráfico.
        self.assertEqual(sem, ["embed.html"])
        self.assertGreaterEqual(len(com_header), 900)
        self.assertTrue(any(r.startswith("en/") for r in com_header))


class Inventario(unittest.TestCase):
    """Itens e controles de antes da pílula, intactos."""

    def test_itens_pt(self):
        self.assertEqual(itens(PARTIAL), [
            ("{{P}}index.html", "Painel"),
            ("{{P}}rebobinar.html", "Rebobinador"),
            ("{{P}}var.html", "Conferir uma afirmação"),
            ("{{P}}indicadores/", "Indicadores"),
            ("{{P}}reajuste/index.html", "Calculadoras"),
            ("{{P}}noticias/", "Notícias"),
        ])

    def test_itens_en(self):
        self.assertEqual(itens(PARTIAL_EN), [
            ("{{P}}en/index.html", "Dashboard"),
            ("{{P}}en/indicadores/", "Indicators"),
            ("{{P}}en/reajuste/index.html", "Calculators"),
            ("{{P}}en/focus/", "Focus survey"),
            ("{{P}}en/dados/", "Open data"),
            ("{{P}}en/mcp/", "MCP"),
        ])

    def test_controles_nos_dois_idiomas(self):
        for partial in (PARTIAL, PARTIAL_EN):
            self.assertIn('class="nav-marca"', partial)
            self.assertIn('class="nav-github"', partial)
            self.assertIn("https://github.com/iosbilario/observatorio-taxas", partial)
            self.assertIn('class="nav-idioma"', partial)
            self.assertIn('class="nav-tema"', partial)
            self.assertIn('data-nav-menu', partial)


class Pilula(unittest.TestCase):

    def test_barra_flutuante_em_vidro(self):
        regra = re.search(r"\.nav-site \{([^}]*)\}", NAV_CSS).group(1)
        for trecho in (
            "position: sticky",
            "top: clamp(.5rem, 1.5vw, 1rem)",
            "width: min(var(--maxw, 1120px), calc(100% - 2 * clamp(1rem, 4vw, 2rem)))",
            "margin: clamp(.5rem, 1.5vw, 1rem) auto 0",
            "background: color-mix(in srgb, var(--nav-fundo) 82%, transparent)",
            "backdrop-filter: blur(18px) saturate(1.6)",
            "border: 1px solid var(--nav-linha)",
            "border-radius: var(--radius-pill, 9999px)",
        ):
            self.assertIn(trecho, regra)
        # A regra do vidro mora num lugar só: tema.css não sobrescreve.
        self.assertNotIn(".nav-site{", TEMA_CSS)
        self.assertNotIn("html[data-theme] .nav-site {", NAV_CSS)

    def test_degradacao_solida(self):
        self.assertIn(
            "@supports not ((backdrop-filter: blur(1px)) or "
            "(-webkit-backdrop-filter: blur(1px)))", NAV_CSS)
        self.assertIn("@media (prefers-reduced-transparency: reduce)", NAV_CSS)
        bloco = NAV_CSS.split("@media (prefers-reduced-transparency: reduce)")[1]
        self.assertIn("background: var(--nav-fundo)", bloco)
        self.assertIn("backdrop-filter: none", bloco)

    def test_menu_compacto_nao_vira_pilula_alta(self):
        compacto = NAV_CSS.split("@media (max-width: 1239px) {", 1)[1]
        self.assertIn(".nav-site { border-radius: 28px; }", compacto)
        self.assertIn(
            ".nav-site.nav-js:not(.nav-aberto) "
            "{ border-radius: var(--radius-pill, 9999px); }", compacto)

    def test_itens_e_marca_no_desenho_do_prototipo(self):
        self.assertIn('font-family: "IBM Plex Serif", Georgia, serif', NAV_CSS)
        self.assertRegex(NAV_CSS, r"\.nav-itens a \{[^}]*border-radius: var\(--radius-pill")
        self.assertRegex(
            NAV_CSS,
            r'\.nav-itens a\[aria-current="page"\] \{[^}]*background: color-mix')
        # Foco visível continua.
        self.assertIn(".nav-site a:focus-visible", NAV_CSS)


if __name__ == "__main__":
    unittest.main()
