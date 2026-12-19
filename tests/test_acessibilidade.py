"""Acessibilidade: regressões da auditoria de 13/12/2026 (itens 1 a 6).

    python -m unittest tests.test_acessibilidade -v
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"


def ler(rel: str) -> str:
    return (DOCS / rel).read_text(encoding="utf-8")


class TestAcessibilidade(unittest.TestCase):
    def test_home_codigo_embed_focavel_e_cartao_section(self):
        home = ler("index.html")
        self.assertIn('<pre class="snip" tabindex="0" role="region" '
                      'aria-label="Código para incorporar o gráfico">', home)
        self.assertIn('<section class="card plugin" aria-labelledby="plugin-gpt-t">', home)
        self.assertNotIn('<aside class="card plugin"', home)

    def test_indicador_sem_landmark_duplicado_e_com_caption(self):
        pagina = ler("indicadores/meta-selic/index.html")
        self.assertEqual(pagina.count('aria-labelledby="mud-t"'), 1)
        self.assertIn('aria-label="Tabela de mudanças recentes"', pagina)
        self.assertIn("<caption>Mudanças recentes registradas nesta série</caption>", pagina)
        self.assertIn("da série</caption>", pagina)

    def test_dados_links_com_nome_da_serie_e_alvo(self):
        dados = ler("dados/index.html")
        self.assertIn('aria-label="CSV da série Meta Selic"', dados)
        self.assertIn('aria-label="JSON da série Meta Selic"', dados)
        self.assertIn('aria-label="Termos de uso da série Meta Selic"', dados)
        self.assertGreaterEqual(dados.count('class="alvo"'), 81)
        self.assertIn("<caption>Séries de ", dados)
        tema = ler("tema.css")
        self.assertIn("a.alvo", tema)
        self.assertIn("min-height:40px", tema)

    def test_email_longo_quebra_dentro_do_cartao(self):
        self.assertIn("main a{overflow-wrap:anywhere}", ler("tema.css"))

    def test_tabelas_caption_scope_e_cabecalho_de_linha(self):
        self.assertIn("<caption>Projeções medianas do Boletim Focus", ler("focus/index.html"))
        en = ler("en/index.html")
        self.assertNotIn("<th>", en)
        self.assertIn('<th scope="col">Indicator</th>', en)
        self.assertIn("<caption>Latest value of each indicator", en)
        multa = ler("correcao-monetaria-com-multa-e-juros/index.html")
        self.assertIn("<caption>Conta do exemplo, parcela por parcela</caption>", multa)
        self.assertGreaterEqual(multa.count('<th scope="row">'), 15)

    def test_relatar_com_issue_email_e_noticias_faladas(self):
        pagina = ler("acessibilidade/index.html")
        # As duas vias de contato da seção de relato, visíveis e
        # tocáveis: issue no GitHub (sem template no repo, título
        # sugerido no parâmetro) e e-mail com assunto preenchido.
        self.assertIn(
            'href="https://github.com/iosbilario/observatorio-taxas'
            '/issues/new?title=Barreira%20de%20acessibilidade%3A%20',
            pagina)
        self.assertIn(">Abrir uma issue no GitHub</a>", pagina)
        self.assertIn(
            'href="mailto:leandro.data.eng+observatorio@gmail.com'
            '?subject=Barreira%20de%20acessibilidade%20no%20'
            'Observat%C3%B3rio%20de%20Taxas"', pagina)
        self.assertIn(">Enviar e-mail</a>", pagina)
        self.assertIn('class="acoes"', pagina)
        # Destaque para a versão falada das notícias, com link.
        self.assertIn('<h2 id="ouvir-t">Notícias também para ouvir</h2>',
                      pagina)
        self.assertIn("Ouvir esta notícia", pagina)
        self.assertIn("narração completa", pagina)
        self.assertIn('href="../noticias/"', pagina)

    def test_declaracao_de_acessibilidade(self):
        pagina = ler("acessibilidade/index.html")
        self.assertIn("<h1>Acessibilidade</h1>", pagina)
        self.assertIn("WCAG 2.2", pagina)
        self.assertIn('datetime="2026-12-13"', pagina)
        self.assertIn("leandro.data.eng+observatorio@gmail.com", pagina)
        self.assertIn('aria-label="Símbolo de acessibilidade"', pagina)
        self.assertIn("acessibilidade/", ler("index.html"))
        sitemap = ler("sitemap.xml")
        self.assertIn("<loc>https://observatoriodetaxas.tec.br/acessibilidade/</loc>", sitemap)
        # Voz do projeto: sem travessão e sem a palavra proibida na página nova.
        corpo = pagina.split("<article>")[1].split("</article>")[0]
        self.assertNotIn("—", corpo)
        self.assertNotRegex(corpo.lower(), r"\bciclo\b")


if __name__ == "__main__":
    unittest.main()
