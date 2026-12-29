"""Fundo decorativo das homes: a rampa de barrinhas (docs/fundo-rampa.js).

Aprovada pelo dono em 29/12/2026 com intensidade 12: canvas fixo atrás
do conteúdo, só nas homes PT e EN, grade de 20px, campo em smoothstep
sobre os 70% da direita do hero, corte em 0,14 (sem pixels ociosos),
faixas nos azuis do site pelos temas claro/escuro e movimento reduzido
respeitado.

    python -m unittest tests.test_fundo_rampa -v
"""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
sys.path.insert(0, str(ROOT / "scripts"))

import sync_nav  # noqa: E402


def home_pt() -> str:
    return (DOCS / "index.html").read_text(encoding="utf-8")


def home_en() -> str:
    return (DOCS / "en" / "index.html").read_text(encoding="utf-8")


def script() -> str:
    return (DOCS / "fundo-rampa.js").read_text(encoding="utf-8")


class PresencaNasHomes(unittest.TestCase):

    def test_canvas_e_script_na_home_pt(self):
        html = home_pt()
        self.assertIn('<canvas id="fundo-rampa" class="fundo-rampa" aria-hidden="true"></canvas>', html)
        self.assertRegex(html, r'<script src="fundo-rampa\.js\?v=[0-9a-f]{10}" defer></script>')

    def test_canvas_e_script_na_home_en(self):
        html = home_en()
        self.assertIn('<canvas id="fundo-rampa" class="fundo-rampa" aria-hidden="true"></canvas>', html)
        self.assertRegex(html, r'<script src="\.\./fundo-rampa\.js\?v=[0-9a-f]{10}" defer></script>')

    def test_so_nas_homes(self):
        # O fundo é das homes: nenhuma outra página carrega o script.
        for pagina in (DOCS / "sobre" / "index.html", DOCS / "indicadores" / "index.html",
                       DOCS / "en" / "indicadores" / "index.html"):
            if pagina.is_file():
                self.assertNotIn("fundo-rampa", pagina.read_text(encoding="utf-8"),
                                 pagina.relative_to(DOCS).as_posix())

    def test_arquivo_versionado_pelo_sync_nav(self):
        self.assertIn("fundo-rampa.js", sync_nav.VERSIONADOS)
        esperado = sync_nav._versao("fundo-rampa.js")
        self.assertIn(f"fundo-rampa.js?v={esperado}", home_pt())
        self.assertIn(f"fundo-rampa.js?v={esperado}", home_en())


class MecanicaAprovada(unittest.TestCase):

    def test_intensidade_12_como_constante(self):
        self.assertRegex(script(), r"var INTENSIDADE = 12;")

    def test_campo_grade_e_corte(self):
        js = script()
        self.assertIn("var CELULA = 20;", js)
        self.assertIn("var CORTE = 0.14;", js)
        self.assertIn("var PASSO = 0.12;", js)
        # A fórmula do campo, termo a termo como aprovada.
        self.assertIn("X * 0.85 + 0.22 * Math.sin(Y * 5 + t * 0.6) + 0.1 * Math.sin(Y * 11 - t)", js)
        self.assertIn("smoothstep(0.05, 1.1,", js)
        # Abaixo do corte, a célula não desenha.
        self.assertIn("if (v <= CORTE) return;", js)

    def test_faixas_e_paleta_dos_dois_temas(self):
        js = script()
        self.assertIn("v > 0.86 ? 3 : v > 0.68 ? 2 : v > 0.5 ? 1 : 0", js)
        for html in (home_pt(), home_en()):
            self.assertIn("--rampa-4:27,111,216", html)          # claro: #1b6fd8
            self.assertIn("--rampa-4:138,184,238", html)         # escuro: #8ab8ee
            self.assertIn(".fundo-rampa{position:fixed;inset:0;", html)
            self.assertIn("pointer-events:none", html)

    def test_acessibilidade_e_desempenho(self):
        js = script()
        self.assertIn("prefers-reduced-motion", js)   # estático e mais discreto
        self.assertIn("visibilitychange", js)         # pausa com a aba oculta
        self.assertIn("var DPR_MAX = 1.5;", js)       # teto de nitidez
        self.assertIn('document.addEventListener("tema"', js)  # acompanha o tema.js


if __name__ == "__main__":
    unittest.main()
