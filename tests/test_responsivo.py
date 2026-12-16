"""Regressão da revisão responsiva de 12/12/2026.

Sem teste de navegador no repositório, ficam travadas as regras que
corrigem cada causa: largura única do contêiner, tabela larga rolando
dentro do próprio contêiner (a do Focus espremia em 390px), alvos de
toque de 44px no cabeçalho e rodapé rebalanceado. A checagem visual foi
feita em Chromium headless nos tamanhos 390x844, 844x390, 768x1024,
1280x800 e 1920x1080, claro e escuro.

    python -m unittest tests.test_responsivo -v
"""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMA = (ROOT / "docs" / "tema.css").read_text(encoding="utf-8")
NAV = (ROOT / "docs" / "nav.css").read_text(encoding="utf-8")
RODAPE = (ROOT / "partials" / "rodape.html").read_text(encoding="utf-8")


class LarguraUnica(unittest.TestCase):
    def test_maxw_unico_e_cabecalho_alinhado(self):
        self.assertIn("--maxw:1120px", TEMA)
        # A pílula flutuante usa a mesma largura única, com respiro lateral.
        self.assertIn("width: min(var(--maxw, 1120px), calc(100% - 2 * clamp(1rem, 4vw, 2rem)))", NAV)

    def test_sem_rolagem_horizontal_da_pagina(self):
        self.assertIn("overflow-x:hidden", TEMA)


class CabecalhoDesktop(unittest.TestCase):
    def test_folga_acima_do_breakpoint(self):
        # Acima de 1239px o conteúdo do cabeçalho somava mais que o
        # contêiner e o último link encostava no botão do GitHub.
        # As regras compactas de desktop devolvem a folga. Com o seletor
        # de idioma PT/EN ao lado do tema, os gaps apertaram um pouco mais.
        self.assertIn("@media (min-width: 1240px)", NAV)
        self.assertIn(".nav-caixa { gap: .6rem; }", NAV)
        # Itens em pílula levam padding próprio, então o gap entre eles
        # encolheu para a folga continuar a mesma.
        self.assertIn(".nav-itens { gap: clamp(.15rem, .4vw, .4rem); }", NAV)
        self.assertIn(".nav-idioma {", NAV)


class Tabelas(unittest.TestCase):
    def test_tabela_larga_rola_no_continer(self):
        self.assertIn(".rolagem table{min-width:720px}", TEMA)
        self.assertIn(".tabela-rolagem table{min-width:600px}", TEMA)
        self.assertIn("overflow-x:auto", TEMA)


class AlvosDeToque(unittest.TestCase):
    def test_controles_do_cabecalho_com_44px(self):
        self.assertIn("width: 44px;\n  height: 44px;", NAV)
        self.assertIn("min-height: 44px", NAV)

    def test_pilulas_com_altura_minima(self):
        self.assertIn("min-height:40px", TEMA)


class Rodape(unittest.TestCase):
    def test_colunas_rebalanceadas(self):
        for coluna in ("Produto", "Ferramentas", "Documentação", "Para IAs", "Projeto"):
            self.assertIn(f">{coluna}</h2>", RODAPE)
        produto = RODAPE.split('id="rodape-produto"')[1].split("</nav>")[0]
        self.assertLessEqual(produto.count("<li>"), 8)


if __name__ == "__main__":
    unittest.main()
