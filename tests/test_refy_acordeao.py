"""PR 6 do mapa de ajustes com o Refy: Stat nos blocos de pergunta e
resposta da home e Accordion único para os FAQs do site.

A home monta o número de cada bloco (article.resp) no dialeto da família
Stat que o PR #306 estabeleceu nas séries: rótulo, valor com unidade,
delta com seta fora do texto do valor e descrição, nas classes
stat-rotulo, stat-valor, stat-unidade, stat-delta, stat-seta,
stat-delta-base e stat-desc. O texto do delta continua o mesmo de antes
(a suíte da home confere as saídas de _delta e os rótulos).

Os FAQs de todas as superfícies (home, séries, correção, reajuste por
mês, calculadoras, guias, perguntas, juros, combustíveis, ferramentas e
a página em inglês da correção) usam um acordeão só, emitido por
build_correcao.acordeao_html e estilizado e movido por docs/acordeao.css
e docs/acordeao.js: button dentro de heading, aria-expanded,
aria-controls apontando para a região com aria-labelledby, primeiro item
aberto e os demais fechados quando o JavaScript roda. Sem JavaScript,
todos os painéis nascem visíveis: o acordeão é progressivo e a resposta
nunca depende dele para ser lida. O comportamento (clique, clique no
ícone, setas com volta, Home e End) é exercitado na bancada de
tests/acordeao_harness.js com o acordeao.js de verdade.

    python -m unittest tests.test_refy_acordeao -v
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
sys.path.insert(0, str(ROOT / "scripts"))

import build_correcao as bc  # noqa: E402

PERGUNTAS = [("Pergunta um?", "Resposta um."), ("Pergunta dois?", "Resposta dois."),
             ("Pergunta três?", "Resposta três.")]


class TestAcordeaoHtml(unittest.TestCase):

    def test_estrutura_dos_itens(self):
        html = bc.acordeao_html(PERGUNTAS)
        self.assertTrue(html.startswith('<div class="acordeao" data-acordeao>'))
        for i, (q, _a) in enumerate(PERGUNTAS, start=1):
            self.assertIn(
                f'<h3 class="acordeao-titulo"><button type="button" class="acordeao-botao" '
                f'id="faq-b{i}" aria-expanded="true" aria-controls="faq-p{i}">{q}'
                f'<span class="acordeao-icone" aria-hidden="true"></span></button></h3>'
                f'<div class="acordeao-painel" id="faq-p{i}" role="region" '
                f'aria-labelledby="faq-b{i}">', html)
        self.assertEqual(html.count('class="acordeao-item"'), len(PERGUNTAS))

    def test_sem_javascript_tudo_legivel(self):
        # O estado estático é o verdadeiro sem script: nenhum painel
        # nasce escondido e todos os botões nascem expandidos; quem
        # fecha os demais é o acordeao.js ao carregar.
        html = bc.acordeao_html(PERGUNTAS)
        self.assertNotRegex(html, r'acordeao-painel"[^>]*\shidden')
        self.assertNotIn('aria-expanded="false"', html)

    def test_faq_html_mantem_a_secao_de_sempre(self):
        html = bc.faq_html(PERGUNTAS)
        self.assertTrue(html.startswith(
            '<section class="card faq" aria-labelledby="faq-t">'
            '<h2 id="faq-t">Perguntas e respostas</h2>'))
        self.assertIn('<div class="acordeao" data-acordeao>', html)

    def test_com_acordeao_injeta_uma_vez_so(self):
        pagina = "<html><head><title>x</title></head><body><p>corpo</p></body></html>"
        com = bc.com_acordeao(pagina)
        self.assertIn('<link rel="stylesheet" href="/acordeao.css"/>', com)
        self.assertIn('<script src="/acordeao.js?v=1" defer></script>', com)
        self.assertEqual(bc.com_acordeao(com), com)


class TestPaginasGeradas(unittest.TestCase):
    """Amostra das superfícies com FAQ: todas ligam os mesmos ativos e
    emitem o mesmo acordeão, e a home usa o dialeto Stat nos blocos."""

    AMOSTRA = (
        "index.html",
        "indicadores/meta-selic/index.html",
        "correcao/index.html",
        "reajuste/ipca-janeiro-2026/index.html",
        "comparador-renda-fixa/index.html",
        "darf-em-atraso/index.html",
        "emprestimos-e-financiamentos/index.html",
        "preco-medio/index.html",
        "guias/reajuste-de-aluguel/index.html",
        "qual-a-selic-hoje/index.html",
        "taxas-de-juros/adiantamento-sobre-contratos-de-cambio/index.html",
        "combustiveis/index.html",
        "comparador/index.html",
        "simulador-cdi/index.html",
        "poupanca-mes-a-mes/index.html",
        "ptax-por-data/index.html",
        "ptax/2026/index.html",
        "ipca-e/index.html",
        "indicadores/ipca-por-regiao/index.html",
        "indicadores/ipca-por-grupo/index.html",
        "correcao-monetaria-com-multa-e-juros/index.html",
        "en/correcao/index.html",
    )

    def test_amostra_usa_o_acordeao_unico(self):
        for rel in self.AMOSTRA:
            caminho = DOCS / rel
            self.assertTrue(caminho.is_file(), rel)
            html = caminho.read_text(encoding="utf-8")
            with self.subTest(pagina=rel):
                self.assertIn("acordeao.css", html)
                self.assertIn("acordeao.js?v=1", html)
                self.assertIn('<div class="acordeao" data-acordeao>', html)
                self.assertIn('aria-expanded="true" aria-controls="faq-p1"', html)

    def test_home_sem_details_no_faq_e_com_stat(self):
        html = (DOCS / "index.html").read_text(encoding="utf-8")
        secao = re.search(r'<section class="bloco" id="faq-sec".*?</section>',
                          html, re.S).group(0)
        self.assertNotIn("<details", secao)
        self.assertNotIn("<summary", secao)
        for pergunta in ("De onde vêm os números?",
                         "Com que frequência o site é atualizado?",
                         "O que significam ▲, ▼ e ■?",
                         "Posso usar os números num contrato ou numa matéria?",
                         "O site é gratuito?"):
            self.assertIn(pergunta, secao)
        self.assertEqual(secao.count('class="acordeao-item"'), 5)
        boletim = re.search(r"<!-- boletim:inicio -->(.*?)<!-- boletim:fim -->",
                            html, re.S).group(1)
        for classe in ("stat-rotulo", "stat-valor", "stat-unidade",
                       "stat-delta", "stat-seta", "stat-delta-base", "stat-desc"):
            self.assertIn(f'class="{classe}', boletim)
        self.assertNotIn("num-delta", boletim)
        self.assertNotIn("resp-rot", boletim)
        self.assertNotIn("num-ref", boletim)


class TestBancadaNode(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "node não disponível")
    def test_comportamento_do_acordeao(self):
        bancada = ROOT / "tests" / "acordeao_harness.js"
        r = subprocess.run(
            ["node", str(bancada), str(DOCS / "acordeao.js")],
            capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for nome in (
            "estado inicial abre só o primeiro item",
            "estado inicial fecha os demais itens",
            "clique abre o item sem fechar o que já estava aberto",
            "segundo clique no mesmo botão fecha o item",
            "clique no ícone dentro do botão alterna o item",
            "seta para baixo move o foco ao próximo cabeçalho",
            "seta para baixo no último volta ao primeiro",
            "seta para cima no primeiro volta ao último",
            "Home move o foco ao primeiro cabeçalho",
            "End move o foco ao último cabeçalho",
            "setas têm o comportamento padrão impedido",
            "Enter e Espaço ficam com o clique nativo do botão",
            "página sem acordeão não quebra o script",
        ):
            self.assertIn(f"ok - {nome}", r.stdout)


if __name__ == "__main__":
    unittest.main()
