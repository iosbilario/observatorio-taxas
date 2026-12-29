"""Home bento em vidro Refy: apresentação muda, conteúdo não some.

A grade bento reorganiza a home em blocos de tamanhos variados, mas
todas as seções, títulos e links de antes continuam na página, na
mesma ordem do documento. Notícias e Guias seguem antes do catálogo,
como ficou no ajuste do AdSense. A home em inglês acompanha.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOME = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
HOME_EN = (ROOT / "docs" / "en" / "index.html").read_text(encoding="utf-8")

SECOES = [
    # Ordem do estudo de navegação de 28/12/2026: Notícias (com o par
    # Guias, 8+4 colunas) e Indicadores por tema sobem para logo depois
    # das respostas rápidas e da lateral; o restante mantém a ordem.
    "noticias-sec", "guias-sec", "catalogo",
    "divulgacoes-sec", "novidades-sec", "reajuste-sec", "rebobinar-sec",
    "retransmissora-sec", "faq-sec", "redacoes",
]

TITULOS = [
    "Qual é a Selic hoje?", "Qual é a inflação acumulada em 12 meses?",
    "Quanto está o dólar hoje?", "Quanto vai subir o aluguel?",
    "Qual é a taxa de desemprego?", "Quanto está o salário mínimo?",
    "Quanto está o CDI?", "Calculadoras", "Explore",
    "Pergunte no ChatGPT ou no Claude", "Últimas divulgações",
    "Notícias com conta aberta", "Guias para usar os números",
    "Indicadores por tema", "Quanto reajustar um aluguel ou contrato",
    "Volte no tempo e confira afirmações", "Use nossos gráficos no seu site",
    "Perguntas frequentes", "Para redações e newsletters",
]

LINKS = [
    "reajuste/", "correcao/", "simulador-cdi/", "comparador/",
    "guias/reajuste-de-aluguel/", "guias/", "rebobinar.html", "var.html",
    "retransmissora.html", "focus/", "resumo-do-mes/", "indicadores/",
    "divulgacoes/", "calendario/", "noticias/", "feed.xml",
    "reajuste/evolucao/", "sobre/", "data/series.json",
    "mailto:leandro.data.eng+observatorio@gmail.com",
]


class TestHomeBento(unittest.TestCase):
    def test_grade_bento_presente(self):
        self.assertIn('<main id="conteudo" class="bento-home">', HOME)
        self.assertIn("grid-template-columns:repeat(12", HOME)
        self.assertIn(".bento-home #selic{grid-column:span 5", HOME)
        self.assertIn(".bento-home>#noticias-sec{grid-column:span 8", HOME)
        self.assertIn(".bento-home>#guias-sec{grid-column:span 4", HOME)

    def test_nenhuma_secao_some_e_ordem_se_mantem(self):
        posicoes = []
        for secao in SECOES:
            m = re.search(rf'id="{secao}"', HOME)
            self.assertIsNotNone(m, secao)
            posicoes.append(m.start())
        self.assertEqual(posicoes, sorted(posicoes))

    def test_titulos_e_links_continuam(self):
        for titulo in TITULOS:
            self.assertIn(titulo, HOME)
        for link in LINKS:
            self.assertIn(f'href="{link}', HOME)

    def test_trio_desemprego_salario_cdi(self):
        # Desemprego não é mais bloco largo sozinho: trio com salário
        # mínimo e CDI, cada um com link para a página do indicador.
        self.assertNotIn(".bento-home #desemprego{grid-column:span 12}", HOME)
        for anchor, link in (("desemprego", "indicadores/desemprego/"),
                             ("salario-minimo", "indicadores/salario-minimo/"),
                             ("cdi", "indicadores/cdi/")):
            self.assertIn(f'id="{anchor}"', HOME)
            self.assertIn(f'href="{link}"', HOME)

    def test_noticias_e_guias_antes_do_catalogo(self):
        self.assertLess(HOME.index('id="noticias-sec"'), HOME.index('id="catalogo"'))
        self.assertLess(HOME.index('id="guias-sec"'), HOME.index('id="catalogo"'))

    def test_vidro_com_degradacao_e_menos_transparencia(self):
        self.assertIn("backdrop-filter:blur(16px) saturate(1.5)", HOME)
        self.assertIn("@supports not ((backdrop-filter:blur(1px))", HOME)
        self.assertIn("prefers-reduced-transparency: reduce", HOME)
        self.assertIn("prefers-reduced-motion: reduce", HOME)

    def test_celular_coluna_unica(self):
        self.assertIn("@media(max-width:900px)", HOME)
        bloco = HOME.split("@media(max-width:900px)")[1]
        self.assertIn("grid-column:span 12", bloco)

    def test_home_en_acompanha_sem_perder_secoes(self):
        self.assertIn('class="bento-en"', HOME_EN)
        self.assertIn("bento-numeros", HOME_EN)
        self.assertIn("bento-ferramentas", HOME_EN)
        for texto in ("Today's numbers", "Tools", "indicadores/", "reajuste/",
                      "dados/", "mcp/"):
            self.assertIn(texto, HOME_EN)
        self.assertIn("prefers-reduced-transparency: reduce", HOME_EN)


if __name__ == "__main__":
    unittest.main()
