"""Página inicial: perguntas do dia, direcionadores, tema claro/escuro e animação.

    python -m unittest tests.test_home -v
"""

from __future__ import annotations

import re
import sys
import unittest
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
sys.path.insert(0, str(ROOT / "scripts"))

import render_index as ri  # noqa: E402


def home() -> str:
    return (DOCS / "index.html").read_text(encoding="utf-8")


class Direcionador(unittest.TestCase):

    def _pts(self, valores: list[tuple[str, float]]) -> list[dict]:
        return [{"dt": datetime.strptime(d, "%d/%m/%Y"), "v": v} for d, v in valores]

    def test_sobe_cai_e_igual(self):
        sobe = self._pts([("01/09/2026", 4.58), ("01/10/2026", 4.63)])
        self.assertEqual(ri._delta(sobe, 2, ""), ("up", "▲ +0,05 p.p. no mês"))
        cai = self._pts([("01/09/2026", 1.57), ("01/10/2026", 1.47)])
        self.assertEqual(ri._delta(cai, 2, ""), ("down", "▼ -0,10 p.p. no mês"))
        igual = self._pts([("28/10/2026", 13.75), ("04/11/2026", 13.75)])
        self.assertEqual(ri._delta(igual, 2, ""), ("flat", "■ 0,00 p.p. no mês"))

    def test_moeda_em_reais(self):
        pts = self._pts([("30/10/2026", 5.4212), ("24/11/2026", 5.8573)])
        self.assertEqual(ri._delta(pts, 4, "R$ "), ("up", "▲ +R$ 0,4361 no mês"))


class PaginaInicial(unittest.TestCase):

    def test_cinco_perguntas_com_resposta_valor_e_direcionador(self):
        html = home()
        for anchor, pergunta in (("selic", "Qual é a Selic hoje?"), ("ipca", "Qual é a inflação acumulada em 12 meses?"),
                                 ("dolar", "Quanto está o dólar hoje?"), ("igpm", "Quanto vai subir o aluguel?"),
                                 ("desemprego", "Qual é a taxa de desemprego?")):
            bloco = re.search(rf'<article class="resp" id="{anchor}">.*?</article>', html, re.S)
            self.assertIsNotNone(bloco, anchor)
            b = bloco.group(0)
            self.assertIn(f"<h2>{pergunta}</h2>", b)
            self.assertRegex(b, r'class="stat-delta (up|down|flat)"><span class="stat-seta" aria-hidden="true">[▲▼■]</span> ')
            self.assertRegex(b, r'class="stat-desc">(competência|trimestre móvel até|cotação de|em vigor desde) ')
            self.assertIn('class="spark" data-cod=', b)

    def test_mais_indicadores_ligam_paginas_que_existem(self):
        html = home()
        bloco = re.search(r"<!-- mais:inicio -->(.*?)<!-- mais:fim -->", html, re.S).group(1)
        links = re.findall(r'class="cat-linha" href="(indicadores/[a-z0-9-]+/)"', bloco)
        self.assertGreaterEqual(len(links), 20)
        for rel in links:
            self.assertTrue((DOCS / rel / "index.html").is_file(), rel)
        self.assertEqual(bloco.count('class="cat-var"'), len(links))

    def test_novidades_destacam_paginas_novas(self):
        html = home()
        bloco = re.search(r"<!-- novidades:inicio -->(.*?)<!-- novidades:fim -->", html, re.S).group(1)
        for href in ("noticias/lci-lca-imposto-de-renda-5-por-cento/", "focus/", "resumo-do-mes/",
                     "tesouro-direto/", "quanto-rende-a-poupanca/"):
            self.assertIn(f'href="{href}"', bloco)
            self.assertTrue((DOCS / href / "index.html").is_file(), href)
        # O cartão de período aponta para o mês fechado mais recente do IPCA.
        ref = ri.load_history(433)[-1]["dt"]
        periodo = f"indicadores/{ri.MESC[ref.month - 1]}-{ref.year}/"
        self.assertIn(f'href="{periodo}"', bloco)
        self.assertTrue((DOCS / periodo / "index.html").is_file(), periodo)
        self.assertIn("Novidades no Observatório", html)

    def test_links_internos_da_home_existem(self):
        html = home()
        corpo = re.split(r'<main id="conteudo"[^>]*>', html, maxsplit=1)[1].split("</main>", 1)[0]
        for href in set(re.findall(r'href="([a-z][a-z0-9/._-]*)"', corpo)):
            alvo = DOCS / href
            ok = alvo.is_file() or (alvo / "index.html").is_file()
            self.assertTrue(ok, href)

    def test_tema_claro_por_padrao_e_botao(self):
        html = home()
        self.assertIn('<html lang="pt-BR" data-theme="light">', html)
        self.assertRegex(html, r'href="refy/tokens\.css\?v=[0-9a-f]{10}"')
        self.assertTrue((DOCS / "refy" / "tokens.css").is_file())
        self.assertIn("data-tema-botao hidden", html)
        self.assertRegex(html, r'<script src="tema\.js\?v=[0-9a-f]{10}"></script>')

    def test_titulo_animado_tem_rotulo_e_respeita_movimento_reduzido(self):
        html = home()
        self.assertIn('<h1 class="titulo" aria-label="Indicadores e preços do Brasil, hoje.">', html)
        self.assertEqual(html.count('class="w" style="--i:'), 6)
        self.assertRegex(html, r"(?s)prefers-reduced-motion: reduce\)\{\s*html\{[^}]*\}\s*\.titulo \.w")

    def test_fontes_novas_existem(self):
        for f in ("ibmplexserif-latin-400", "ibmplexserif-latin-600", "manrope-latin-0", "sourcesans3-latin-0"):
            self.assertTrue((DOCS / "fonts" / f"{f}.woff2").is_file(), f)


if __name__ == "__main__":
    unittest.main()
