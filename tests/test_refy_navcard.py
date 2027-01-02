"""Padrão NavCard do Refy na página de links.

A família NavCard (@refy-design/web 1.59.0, especificação lida pelo MCP
do Refy) entra como padrão estático em docs/navcard.css: destino como
cartão acionável, com título, descrição, rótulo curto opcional acima do
título (eyebrow), seta de avanço à direita e a variante de destaque
`current`. Quem liga a folha é o garante_navcard de
scripts/sync_nav.py, pela presença do componente na página, nunca por
lista de caminhos, como o Callout e o CodeBlock.

O slot `leading` (ícone à esquerda) entrou em 02/01/2027, a pedido do
dono, com um ícone por destino da página de links. Fora do recorte,
registrado na folha: a variante `dashed` (criar novo), porque nenhum
destino é ação de criação.
A família não tem tokens próprios na folha vendorizada, então a folha
usa os tokens de cartão e de superfície do Refy na leitura do Tema
Vidro (tema.css).

    python -m unittest tests.test_refy_navcard -v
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


class TestFolha(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        bruto = (DOCS / "navcard.css").read_text(encoding="utf-8")
        cls.css = re.sub(r"/\*.*?\*/", "", bruto, flags=re.S)

    def test_contrato_da_familia(self):
        for trecho in (".navcard", ".navcard-titulo", ".navcard-desc",
                       ".navcard-eyebrow", ".navcard-seta", ".navcard-atual",
                       ".navcard-leading"):
            with self.subTest(trecho=trecho):
                self.assertIn(trecho, self.css)

    def test_fora_do_recorte_nao_existe(self):
        for proibido in (".navcard-dashed",):
            with self.subTest(proibido=proibido):
                self.assertNotIn(proibido, self.css)

    def test_cores_e_raio_vem_dos_tokens(self):
        for token in ("var(--card-radius", "var(--card-background",
                      "var(--linha", "var(--papel"):
            with self.subTest(token=token):
                self.assertIn(token, self.css)

    def test_alvo_de_toque_grande(self):
        m = re.search(r"\.navcard\s*\{([^}]*)\}", self.css)
        self.assertIn("min-height: 64px", m.group(1))


class TestGaranteNavCard(unittest.TestCase):
    def test_pagina_com_cartao_ganha_a_folha(self):
        html = ('<html><head><title>x</title></head>'
                '<body><a class="navcard" href="/">x</a></body></html>')
        saida = sync_nav.garante_navcard(html, "links/index.html", "../")
        self.assertIn('<link rel="stylesheet" href="../navcard.css" />', saida)

    def test_pagina_sem_cartao_nao_ganha_a_folha(self):
        html = ('<html><head><title>x</title></head>'
                '<body><p>sem cartão</p></body></html>')
        saida = sync_nav.garante_navcard(html, "sobre/index.html", "../")
        self.assertNotIn("navcard.css", saida)

    def test_idempotente(self):
        html = ('<html><head><title>x</title></head>'
                '<body><a class="navcard" href="/">x</a></body></html>')
        uma = sync_nav.garante_navcard(html, "links/index.html", "../")
        self.assertEqual(uma, sync_nav.garante_navcard(uma, "links/index.html", "../"))


class TestPaginaDeLinksUsaOPadrao(unittest.TestCase):
    def test_folha_ligada_e_cartoes_no_html(self):
        corpo = (DOCS / "links" / "index.html").read_text(encoding="utf-8")
        self.assertRegex(corpo, r'href="(?:\.\./)?navcard\.css\?v=[0-9a-f]{10}"'
                         r'|href="(?:\.\./)?navcard\.css"')
        self.assertIn('class="navcard', corpo)


if __name__ == "__main__":
    unittest.main()
