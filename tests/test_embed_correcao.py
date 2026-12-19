"""Embed da calculadora de correção (docs/embed-correcao.html).

A página é o produto de incorporação da calculadora para parceiros (a
99Contratos pediu a calculadora dentro da plataforma dela em 19/12/2026):
enxuta, sem menu nem rodapé, SEM a trava anti-frame das páginas de
/correcao/, com ?indice= (padrão igpm) e ?tema= (padrão escuro), CSP
própria sem frame-ancestors e o mesmo cálculo da calculadora do site
(CALC_JS de scripts/build_correcao.py).

    python -m unittest tests.test_embed_correcao -v
"""

import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
PAGINA = DOCS / "embed-correcao.html"

sys.path.insert(0, str(ROOT / "scripts"))


def _rgb(valor: str) -> tuple[float, float, float]:
    valor = valor.strip()
    if valor.startswith("#"):
        h = valor.lstrip("#")
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    m = re.fullmatch(r"rgba?\(([^)]*)\)", valor)
    partes = [p.strip() for p in m.group(1).split(",")]
    r, g, b = (float(partes[i]) for i in range(3))
    alfa = float(partes[3]) if len(partes) > 3 else 1.0
    return (r, g, b, alfa)


def _composto(fg: str, bg: str) -> tuple[float, float, float]:
    """Cor efetiva de um token (possível rgba) sobre o fundo dado."""
    c = _rgb(fg)
    if len(c) == 3:
        return c
    base = _rgb(bg)
    return tuple(c[i] * c[3] + base[i] * (1 - c[3]) for i in range(3))


def _luminancia(rgb: tuple[float, float, float]) -> float:
    def f(c: float) -> float:
        c = c / 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = rgb
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def _razao(fg: str, bg: str) -> float:
    la = _luminancia(_composto(fg, bg))
    lb = _luminancia(_rgb(bg))
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def _tokens(css: str, seletor: str) -> dict[str, str]:
    bloco = re.search(re.escape(seletor) + r"\s*\{([^}]*)\}", css).group(1)
    return dict(re.findall(r"(--[a-z-]+):\s*([^;]+);", bloco))


class TestEmbedCorrecao(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = PAGINA.read_text(encoding="utf-8")
        cls.css = re.search(r"<style>(.*?)</style>", cls.html, re.S).group(1)

    def test_pagina_sem_trava_anti_frame_e_sem_chrome_do_site(self):
        # O oposto das páginas de /correcao/: incorporar é o produto.
        self.assertNotIn("top !== self", self.html)
        self.assertNotIn("top.location", self.html)
        self.assertNotIn("<!-- nav:start -->", self.html)
        self.assertNotIn("nav-site", self.html)
        self.assertNotIn("tema.css", self.html)
        self.assertIn('<meta name="robots" content="noindex, follow" />', self.html)

    def test_sync_nav_ignora_o_embed(self):
        # Sem a entrada em IGNORADAS, o sync_nav injetaria header e rodapé
        # do site dentro do iframe do parceiro.
        import sync_nav
        self.assertIn("embed-correcao.html", sync_nav.IGNORADAS)

    def test_csp_sem_frame_ancestors_e_com_self(self):
        m = re.search(r'Content-Security-Policy" content="([^"]*)"', self.html)
        self.assertIsNotNone(m)
        csp = m.group(1)
        self.assertNotIn("frame-ancestors", csp)
        script_src = [d for d in csp.split(";") if d.strip().startswith("script-src")][0]
        self.assertIn("'self'", script_src)

    def test_parametros_indice_e_tema(self):
        self.assertIn('qs.get("indice")', self.html)
        self.assertIn('qs.get("tema")', self.html)
        self.assertIn('classList.add("claro")', self.html)
        # Padrão do produto: IGP-M pré-selecionado (comunicado de aluguel).
        self.assertIn('<option value="igpm" selected>IGP-M</option>', self.html)
        self.assertIn('const DEFAULT_KEY = "igpm";', self.html)
        for chave in ("ipca", "igpm", "inpc", "igpdi"):
            self.assertIn(f'<option value="{chave}"', self.html)
            self.assertIn(f'"{chave}": {{"nome":', self.html)

    def test_mesmo_calculo_da_calculadora_do_site(self):
        # O bloco CALC_JS compartilhado, com o demonstrativo.js da raiz.
        self.assertIn('<script src="demonstrativo.js"></script>', self.html)
        self.assertIn("ObsDemo.parseValor", self.html)
        self.assertIn('id="calc-form"', self.html)

    def test_acessibilidade_rotulos_live_e_foco(self):
        for campo in ("indice", "valor", "de", "ate"):
            self.assertIn(f'<label for="{campo}">', self.html)
        self.assertIn('<p class="res" id="res" aria-live="polite"></p>', self.html)
        self.assertIn(":focus-visible", self.css)
        self.assertIn("outline: 2px solid var(--foco)", self.css)

    def test_marca_e_fonte_dos_dados(self):
        self.assertIn('<span class="fonte" id="fonte">', self.html)
        self.assertIn("via SGS/Banco Central do Brasil", self.html)
        self.assertIn(
            '<a class="plaq" href="https://observatoriodetaxas.tec.br/correcao/"',
            self.html)
        self.assertIn("dados: <strong>Observatório de Taxas</strong>", self.html)

    def test_contraste_dos_dois_temas_na_regua_da_auditoria(self):
        # WCAG 1.4.3 (texto >= 4,5:1) e 1.4.11 (borda que identifica o
        # campo >= 3:1 contra fundo e contra o próprio campo), a mesma
        # régua do G2 da auditoria de 19/12/2026.
        for seletor in (":root", "body.claro"):
            t = _tokens(self.css, seletor)
            self.assertGreaterEqual(_razao(t["--tx"], t["--bg"]), 4.5, seletor)
            self.assertGreaterEqual(_razao(t["--mut"], t["--bg"]), 4.5, seletor)
            self.assertGreaterEqual(_razao(t["--linha"], t["--bg"]), 3.0, seletor)
            self.assertGreaterEqual(_razao(t["--linha"], t["--campo"]), 3.0, seletor)
            self.assertGreaterEqual(_razao(t["--foco"], t["--bg"]), 3.0, seletor)
            self.assertGreaterEqual(_razao(t["--destaque"], t["--bg"]), 3.0, seletor)
        # O botão é o mesmo nos dois temas: dourado com texto sala-cofre.
        self.assertGreaterEqual(_razao("#0E1210", "#D9B54A"), 4.5)

    @unittest.skipUnless(shutil.which("node"),
                         "node não disponível para a bancada do embed da calculadora")
    def test_bancada_executa_os_parametros_e_a_conta(self):
        # Bancada executável (tests/embed_correcao_harness.js): roda os
        # scripts reais da página num DOM mínimo, nos cenários com e sem
        # parâmetros, e confere a conta contra data/433_history.json.
        bancada = ROOT / "tests" / "embed_correcao_harness.js"
        resultado = subprocess.run(
            ["node", str(bancada), str(PAGINA)],
            capture_output=True, text=True, timeout=60)
        self.assertEqual(resultado.returncode, 0,
                         resultado.stdout + resultado.stderr)


if __name__ == "__main__":
    unittest.main()
