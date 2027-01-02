"""Testes da página de links (/links/), a página de bio do site.

    python -m unittest tests.test_links -v

A página é gerada por scripts/build_links.py a cada build: o slot da
última notícia vem de build_noticias.ARTIGOS e nunca fica velho, e a
lista fixa de destinos mora só em LINKS_FIXOS do gerador, na ordem em
que a página mostra. Cada destino é um NavCard do Refy (a portagem
estática de docs/navcard.css) com UTM própria da bio.
"""

from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_links as bl  # noqa: E402
import seo_audit  # noqa: E402

DOCS = ROOT / "docs"
PAGINA = DOCS / "links" / "index.html"
URL = "https://observatoriodetaxas.tec.br/links/"


def html() -> str:
    return PAGINA.read_text(encoding="utf-8")


def cartoes() -> list[dict]:
    """Os NavCards da página, na ordem, com href e textos."""
    saida = []
    for m in re.finditer(
            r'<a class="(navcard[^"]*)" href="([^"]+)"([^>]*)>'
            r'<span class="navcard-leading"[^>]*>(.*?)</span>'
            r'<span class="navcard-texto">(.*?)</span>'
            r'<span class="navcard-seta"', html(), re.S):
        corpo = m.group(5)
        titulo = re.search(r'navcard-titulo">(.*?)</span>', corpo).group(1)
        desc = re.search(r'navcard-desc">(.*?)</span>', corpo).group(1)
        olho = re.search(r'navcard-eyebrow">(.*?)</span>', corpo)
        saida.append({"classes": m.group(1), "href": m.group(2),
                      "attrs": m.group(3), "icone": m.group(4),
                      "titulo": titulo, "desc": desc,
                      "eyebrow": olho.group(1) if olho else ""})
    return saida


class TestPaginaLinks(unittest.TestCase):
    def test_metadados_e_canonical(self):
        pg = seo_audit.analisar_pagina(PAGINA, DOCS)
        self.assertEqual(pg["canonicals"], [URL])
        self.assertEqual(pg["og_url"], URL)
        self.assertEqual(pg["h1"], ["Observatório de Taxas"])
        self.assertTrue(pg["indexavel"])
        self.assertIn("Links", pg["title"])

    def test_topo_com_marca_nome_e_descricao_da_bio(self):
        corpo = html()
        self.assertIn('class="marca-logo"', corpo)
        self.assertIn(bl.DESCRICAO, corpo)
        self.assertEqual(
            bl.DESCRICAO,
            "Indicadores econômicos e preços de fontes oficiais brasileiras.")

    def test_no_sitemap_e_ligada_pelo_rodape_e_pela_busca(self):
        locs = [u["loc"] for u in seo_audit.sitemap_urls(DOCS)]
        self.assertIn(URL, locs)
        for rel in ("index.html", "sobre/index.html", "imprensa/index.html"):
            pg = seo_audit.analisar_pagina(DOCS / rel, DOCS)
            self.assertIn(URL, seo_audit.links_internos(pg), rel)
            self.assertIn(">Links</a>", (DOCS / rel).read_text(encoding="utf-8"), rel)
        indice = json.loads((DOCS / "data" / "busca.json").read_text(encoding="utf-8"))
        entradas = [i for i in indice["itens"] if i.get("u") == "links/"]
        self.assertEqual(len(entradas), 1)
        self.assertEqual(entradas[0]["n"], "Links")

    def test_sem_espelho_en_como_as_institucionais(self):
        self.assertFalse((DOCS / "en" / "links").exists())

    def test_ordem_e_lista_fixa_num_ponto_so(self):
        cs = cartoes()
        self.assertEqual(len(cs), len(bl.LINKS_FIXOS) + 1)
        self.assertEqual([c["titulo"] for c in cs[1:]],
                         [x["titulo"] for x in bl.LINKS_FIXOS])
        for c, x in zip(cs[1:], bl.LINKS_FIXOS):
            with self.subTest(destino=x["chave"]):
                self.assertTrue(c["href"].startswith(
                    x["href"].replace("&", "&amp;")), c["href"])
                self.assertEqual(c["desc"], x["descricao"])
                if x["externo"]:
                    self.assertIn('target="_blank"', c["attrs"])
                    self.assertIn('rel="noopener noreferrer"', c["attrs"])
                else:
                    self.assertNotIn('target="_blank"', c["attrs"])

    def test_slot_da_ultima_noticia_bate_com_os_dados(self):
        noticia = bl.ultima_noticia()
        primeiro = cartoes()[0]
        self.assertEqual(primeiro["eyebrow"], "Última notícia")
        self.assertEqual(primeiro["titulo"], noticia["titulo"])
        self.assertIn(f"/noticias/{noticia['slug']}/", primeiro["href"])
        self.assertIn("navcard-atual", primeiro["classes"])
        self.assertTrue((DOCS / "noticias" / noticia["slug"] / "index.html").is_file())
        # E é mesmo a mais recente: nenhuma outra passa dela em data.
        import build_noticias as bn
        self.assertEqual(noticia["publicado"],
                         max(a["publicado"] for a in bn.ARTIGOS))

    def test_utm_propria_por_destino(self):
        cs = cartoes()
        conteudos = []
        for c in cs:
            with self.subTest(titulo=c["titulo"]):
                self.assertIn("utm_source=instagram", c["href"])
                self.assertIn("utm_medium=bio", c["href"])
                self.assertIn("utm_campaign=links", c["href"])
                m = re.search(r"utm_content=([a-z0-9-]+)", c["href"])
                self.assertIsNotNone(m, c["href"])
                conteudos.append(m.group(1))
        self.assertEqual(len(conteudos), len(set(conteudos)))
        self.assertEqual(conteudos[0], "ultima-noticia")
        self.assertEqual(conteudos[1:], [x["chave"] for x in bl.LINKS_FIXOS])

    def test_destinos_externos_sao_os_que_o_site_ja_divulga(self):
        cs = {c["titulo"]: c["href"] for c in cartoes()}
        self.assertIn("https://flipboard.com/@obsdetaxas", cs["Revista no Flipboard"])
        self.assertIn("https://www.linkedin.com/company/observatorio-de-taxas/",
                      cs["LinkedIn"])
        import build_dados
        self.assertIn(build_dados.KAGGLE_URL, cs["Dataset no Kaggle"])
        rodape = (ROOT / "partials" / "rodape.html").read_text(encoding="utf-8")
        self.assertIn("https://www.linkedin.com/company/observatorio-de-taxas/", rodape)
        self.assertIn("https://flipboard.com/@obsdetaxas", rodape)

    def test_pagina_leve_e_sem_javascript_proprio(self):
        corpo = html()
        scripts = re.findall(r'<script[^>]*src="([^"]+)"', corpo)
        proprios = [s for s in scripts if "links" in s]
        self.assertEqual(proprios, [])
        self.assertLess(len(corpo.encode("utf-8")), 60_000)

    def test_pagina_limpa_sem_chrome_do_site(self):
        # Pedido do dono em 02/01/2027: /links/ não renderiza o menu
        # do cabeçalho nem os links do rodapé. Ficam só o bloco
        # próprio (marca, nome e descrição), os cartões e o rodapé
        # próprio com a linha informativa curta. A página entra em
        # SEM_CHROME do sync_nav, com os marcadores vazios.
        import sync_nav
        self.assertIn("links/index.html", sync_nav.SEM_CHROME)
        corpo = html()
        self.assertNotIn('class="nav-site"', corpo)
        self.assertNotIn("nav-itens", corpo)
        self.assertNotIn("Navegação principal", corpo)
        self.assertNotIn('class="rodape-site"', corpo)
        self.assertNotIn("rodape-coluna", corpo)
        self.assertNotIn("rodape-redes", corpo)
        bloco_nav = corpo.split("<!-- nav:start -->")[1].split("<!-- nav:end -->")[0]
        self.assertNotIn("<header", bloco_nav)
        self.assertNotIn("<a ", bloco_nav)
        rodape = re.search(r"<footer\b.*?</footer>", corpo, re.S).group(0)
        self.assertIn("Conteúdo informativo, sem caráter de "
                      "recomendação financeira.", rodape)
        self.assertNotIn("<a ", rodape)
        # E as outras páginas continuam com cabeçalho e rodapé.
        for rel in ("index.html", "sobre/index.html"):
            outra = (DOCS / rel).read_text(encoding="utf-8")
            self.assertIn('class="nav-site"', outra, rel)
            self.assertIn('class="rodape-site"', outra, rel)

    def test_cada_cartao_tem_o_seu_icone_no_slot_leading(self):
        cs = cartoes()
        self.assertEqual(len(cs), len(bl.LINKS_FIXOS) + 1)
        icones = []
        for c in cs:
            with self.subTest(titulo=c["titulo"]):
                self.assertIn("<svg", c["icone"])
                self.assertIn('viewBox="0 0 24 24"', c["icone"])
                icones.append(c["icone"])
        # Um ícone por destino, todos distintos.
        self.assertEqual(len(icones), len(set(icones)))
        por_titulo = {c["titulo"]: c["icone"] for c in cs}
        # Marcas com o mesmo caminho do conjunto social do rodapé.
        rodape = (ROOT / "partials" / "rodape.html").read_text(encoding="utf-8")
        for titulo in ("Revista no Flipboard", "LinkedIn"):
            caminho = re.search(r'<path d="([^"]+)"', por_titulo[titulo]).group(1)
            self.assertIn(f'<path d="{caminho}"/>', rodape, titulo)
        # O Kaggle leva a marca K (caminho em preenchimento próprio).
        self.assertIn('fill="currentColor"', por_titulo["Dataset no Kaggle"])
        self.assertIn("<path", por_titulo["Dataset no Kaggle"])

    def test_voz_do_projeto(self):
        corpo = html().split('<ul class="links-lista">')[1].split("</ul>")[0]
        self.assertNotIn("—", corpo)
        self.assertNotRegex(corpo.lower(), r"\bciclo\b")


if __name__ == "__main__":
    unittest.main()
