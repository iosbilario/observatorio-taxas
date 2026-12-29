"""Animação da marca: a linha dourada do logo se desenha no carregamento.

Aprovada pelo dono em 29/12/2026 a partir do protótipo validado: a
polilinha dourada do logo da navegação se desenha da esquerda para a
direita em 1,1s a cada carregamento de página, com o ponto dourado
correndo na ponta e sumindo ao completar. CSS puro nos partials de
navegação (fonte única propagada pelo sync_nav) e no nav.css; quem
pede movimento reduzido vê a marca completa e parada. O favicon não
muda e o estado final da marca é idêntico ao de antes.

    python -m unittest tests.test_logo_animacao -v
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"

TRACO = 'class="nav-marca-traco" pathLength="1" points="6,21 12.5,14.5 18,18 26,8"'
PONTO = '<circle class="nav-marca-ponto" cx="6" cy="21" r="2.1" fill="#D9B54A">'
MOTION = '<animateMotion dur="1.1s" begin="0.15s" fill="freeze" path="M6,21 L12.5,14.5 L18,18 L26,8"/>'


def nav_css() -> str:
    return (DOCS / "nav.css").read_text(encoding="utf-8")


class FonteUnicaNosPartials(unittest.TestCase):

    def test_partials_pt_e_en_com_traco_e_ponto(self):
        for nome in ("nav.html", "nav-en.html"):
            parcial = (ROOT / "partials" / nome).read_text(encoding="utf-8")
            self.assertIn(TRACO, parcial, nome)
            self.assertIn(PONTO, parcial, nome)
            self.assertIn(MOTION, parcial, nome)
            # A marca continua decorativa.
            self.assertIn('class="nav-marca-logo" viewBox="0 0 32 32" width="22" height="22" '
                          'aria-hidden="true" focusable="false"', parcial, nome)


class CssDaAnimacao(unittest.TestCase):

    def test_traco_desliza_o_dashoffset(self):
        css = nav_css()
        self.assertIn("stroke-dasharray: 1;", css)
        self.assertIn("stroke-dashoffset: 1;", css)
        self.assertIn("animation: nav-marca-desenha 1.1s cubic-bezier(.4,0,.2,1) .15s forwards;", css)
        bloco = re.search(r"@keyframes nav-marca-desenha \{([^}]*)\}", css).group(1)
        self.assertIn("stroke-dashoffset: 0", bloco)  # termina na marca completa

    def test_ponto_some_ao_completar(self):
        css = nav_css()
        self.assertIn("animation: nav-marca-ponto 1.1s linear .15s forwards;", css)
        bloco = re.search(r"@keyframes nav-marca-ponto \{(.*?)\n\}", css, re.S).group(1)
        self.assertIn("100% { opacity: 0; }", bloco)

    def test_movimento_reduzido_ve_marca_parada(self):
        css = nav_css()
        bloco = re.search(r"@media \(prefers-reduced-motion:reduce\) \{\n"
                          r"  \.nav-marca-traco \{([^}]*)\}\n"
                          r"  \.nav-marca-ponto \{([^}]*)\}", css)
        self.assertIsNotNone(bloco)
        self.assertIn("stroke-dashoffset: 0", bloco.group(1))
        self.assertIn("animation: none", bloco.group(1))
        self.assertIn("display: none", bloco.group(2))


class PropagacaoESuperficies(unittest.TestCase):

    def test_toda_pagina_com_a_marca_tem_a_animacao(self):
        paginas = 0
        for html_path in DOCS.rglob("*.html"):
            html = html_path.read_text(encoding="utf-8")
            if "nav-marca-logo" in html:
                paginas += 1
                self.assertIn("nav-marca-traco", html, html_path.relative_to(DOCS).as_posix())
                self.assertIn("nav-marca-ponto", html, html_path.relative_to(DOCS).as_posix())
        self.assertGreater(paginas, 500)  # a marca é de todo o site

    def test_favicon_nao_muda(self):
        favicon = (DOCS / "favicon.svg").read_text(encoding="utf-8")
        self.assertNotIn("nav-marca-traco", favicon)
        self.assertNotIn("animateMotion", favicon)


if __name__ == "__main__":
    unittest.main()
