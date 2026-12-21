"""Painel de acessibilidade em todas as páginas (docs/acessibilidade.css,
docs/acessibilidade.js, scripts/sync_nav.py, partials/nav.html e nav-en.html).

Fase 1 do painel próprio: botão flutuante e diálogo de ajustes (texto,
cores e perfis) replicados pelo sync_nav, como o tema claro/escuro.
O comportamento do script é travado pela bancada executável
tests/painel_harness.js, no mesmo espírito da bancada do player.

    python -m unittest tests.test_painel_acessibilidade -v
"""

from __future__ import annotations

import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
FORA = {"embed.html", "embed-correcao.html", "admin/index.html"}


def paginas():
    for p in sorted(DOCS.rglob("*.html")):
        rel = p.relative_to(DOCS).as_posix()
        if rel in FORA or rel.startswith("radar/"):
            continue
        yield rel, p.read_text(encoding="utf-8")


class PainelNasPaginas(unittest.TestCase):

    def test_toda_pagina_tem_botao_painel_e_arquivos(self):
        n = 0
        for rel, html in paginas():
            n += 1
            prefixo = "../" * rel.count("/")
            p = re.escape(prefixo)
            self.assertRegex(html, rf'href="{p}acessibilidade\.css\?v=[0-9a-f]{{10}}"', rel)
            self.assertEqual(len(re.findall(r'<link[^>]*acessibilidade\.css', html)), 1, rel)
            self.assertRegex(html, rf'<script src="{p}acessibilidade\.js\?v=[0-9a-f]{{10}}"></script>', rel)
            # Depois do tema: o CSS ganha dos tokens e o JS aplica os
            # ajustes antes da primeira pintura, como o tema.js.
            self.assertGreater(html.index("acessibilidade.js"), html.index("tema.js"), rel)
            self.assertGreater(html.index("acessibilidade.css"), html.index("tema.css"), rel)
            self.assertIn("data-a11y-botao hidden", html, rel)
            self.assertIn("data-a11y-painel", html, rel)
            self.assertIn('aria-controls="painel-acessibilidade"', html, rel)
            if rel.startswith("en/"):
                self.assertIn('aria-label="Accessibility: open the settings panel"', html, rel)
            else:
                self.assertIn('aria-label="Acessibilidade: abrir o painel de ajustes"', html, rel)
        self.assertGreater(n, 500)

    def test_versao_dos_arquivos_bate_com_o_conteudo(self):
        import hashlib
        for nome in ("acessibilidade.css", "acessibilidade.js"):
            v = hashlib.sha256((DOCS / nome).read_bytes()).hexdigest()[:10]
            for rel, html in paginas():
                for achado in re.findall(rf'{re.escape(nome)}\?v=([0-9a-f]+)"', html):
                    self.assertEqual(achado, v, (rel, nome))

    def test_radar_sem_os_arquivos(self):
        # O Radar tem paleta própria e fica fora do tema; o painel segue
        # a mesma regra. O botão fica no HTML (vem do partial) mas nunca
        # é desocultado, porque o acessibilidade.js não carrega lá.
        for p in (DOCS / "radar").glob("*.html"):
            html = p.read_text(encoding="utf-8")
            self.assertNotIn("acessibilidade.css", html, p.name)
            self.assertNotIn("acessibilidade.js", html, p.name)
            self.assertIn("data-a11y-botao hidden", html, p.name)


class EstruturaDoPainel(unittest.TestCase):

    def test_parciais_trazem_todos_os_controles(self):
        for nome in ("nav.html", "nav-en.html"):
            parcial = (ROOT / "partials" / nome).read_text(encoding="utf-8")
            for gancho in ('data-a11y-botao', 'data-a11y-painel', 'data-a11y-fechar',
                           'data-a11y-restaurar', 'role="dialog"', 'aria-modal="true"'):
                self.assertIn(gancho, parcial, (nome, gancho))
            for perfil in ("baixa-visao", "daltonismo", "tdah", "leitura"):
                self.assertIn(f'data-a11y-perfil="{perfil}"', parcial, (nome, perfil))
            for campo in ("fonte", "letras", "palavras", "linhas"):
                self.assertIn(f'data-a11y-passo="{campo}:-1"', parcial, (nome, campo))
                self.assertIn(f'data-a11y-passo="{campo}:1"', parcial, (nome, campo))
                self.assertIn(f'data-a11y-valor="{campo}"', parcial, (nome, campo))
            for opcao in ("dislexia", "contraste", "cinza", "saturacao", "inverter"):
                self.assertIn(f'data-a11y-opcao="{opcao}"', parcial, (nome, opcao))
            # Opções são botões de alternância, não <input>: página
            # nenhuma ganha campo de formulário por causa do painel
            # (a de apoio, por exemplo, garante não ter <input> algum).
            bloco = parcial.split("data-a11y-painel", 1)[1]
            self.assertNotIn("<input", bloco, nome)
            self.assertNotIn("<form", bloco, nome)

    def test_sync_nav_versiona_e_insere_os_arquivos(self):
        import sys
        sys.path.insert(0, str(ROOT / "scripts"))
        import sync_nav
        self.assertIn("acessibilidade.css", sync_nav.VERSIONADOS)
        self.assertIn("acessibilidade.js", sync_nav.VERSIONADOS)
        fonte = (ROOT / "scripts" / "sync_nav.py").read_text(encoding="utf-8")
        self.assertIn("garante_acessibilidade", fonte)

    def test_css_cobre_todos_os_ajustes(self):
        css = (DOCS / "acessibilidade.css").read_text(encoding="utf-8")
        for trecho in (
            ".a11y-botao", ".a11y-painel", "position:fixed",
            'html[data-a11y-letras="1"]', 'html[data-a11y-letras="3"]',
            'html[data-a11y-palavras="2"]', 'html[data-a11y-linhas="3"]',
            "html[data-a11y-dislexia]", "OpenDyslexic",
            "fonts/opendyslexic-400.woff2", "fonts/opendyslexic-700.woff2",
            'html[data-theme="light"][data-a11y-contraste="alto"]',
            'html[data-theme="dark"][data-a11y-contraste="alto"]',
            "html[data-a11y-cinza] body{filter:grayscale(1)}",
            "html[data-a11y-saturacao] body{filter:saturate(.35)}",
            "html[data-a11y-inverter] body{filter:invert(1)}",
            "#D9B54A", "#0E1210",
        ):
            self.assertIn(trecho, css, trecho)

    def test_fonte_para_dislexia_registrada(self):
        for nome in ("opendyslexic-400.woff2", "opendyslexic-700.woff2"):
            self.assertTrue((DOCS / "fonts" / nome).is_file(), nome)
        licenca = (DOCS / "fonts" / "LICENSE.txt").read_text(encoding="utf-8")
        self.assertIn("opendyslexic", licenca.lower())

    def test_pagina_de_acessibilidade_descreve_o_painel(self):
        html = (DOCS / "acessibilidade" / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="painel-t"', html)
        self.assertIn("painel de ajustes", html)

    @unittest.skipUnless(shutil.which("node"),
                         "node não disponível para a bancada do painel")
    def test_bancada_do_painel(self):
        # Bancada executável (tests/painel_harness.js): monta o painel
        # num DOM mínimo, carrega o docs/acessibilidade.js de verdade e
        # exercita abrir, fechar, prender o foco, aplicar, persistir e
        # restaurar. Trava o comportamento, não só a presença do código.
        bancada = ROOT / "tests" / "painel_harness.js"
        r = subprocess.run(
            ["node", str(bancada), str(DOCS / "acessibilidade.js")],
            capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
