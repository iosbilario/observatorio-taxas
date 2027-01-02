"""Notícias em /noticias/: hub, texto piloto, feed próprio e menu.

    python -m unittest tests.test_noticias -v
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import unittest
from html.parser import HTMLParser
from urllib.parse import parse_qs, unquote, urlparse
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
sys.path.insert(0, str(ROOT / "scripts"))


class _Blocos(HTMLParser):
    """Spans dos elementos pedidos, para recortar sem regex de tag."""

    def __init__(self, fonte: str, tags: set[str]):
        super().__init__(convert_charrefs=False)
        self._fonte = fonte
        self._tags = tags
        self._inicios = [0] + [m.end() for m in re.finditer("\n", fonte)]
        self.spans: list[tuple[int, int]] = []
        self._aberto: int | None = None

    def _pos(self) -> int:
        linha, col = self.getpos()
        return self._inicios[linha - 1] + col

    def handle_starttag(self, tag, attrs):
        if tag in self._tags and self._aberto is None:
            self._aberto = self._pos()

    def handle_startendtag(self, tag, attrs):
        if tag in self._tags:
            ini = self._pos()
            self.spans.append((ini, ini + len(self.get_starttag_text())))

    def handle_endtag(self, tag):
        if tag in self._tags and self._aberto is not None:
            ini = self._pos()
            self.spans.append((self._aberto, self._fonte.index(">", ini) + 1))
            self._aberto = None


def sem_blocos(html: str, *tags: str) -> str:
    """O HTML sem os elementos das tags dadas (script e style, no uso)."""
    p = _Blocos(html, set(tags))
    p.feed(html)
    p.close()
    partes, pos = [], 0
    for ini, fim in p.spans:
        partes.append(html[pos:ini])
        pos = fim
    partes.append(html[pos:])
    return "".join(partes)


class _Texto(HTMLParser):
    """Texto corrido: cada tag vira um espaço, o resto é o texto da página."""

    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.partes: list[str] = []

    def handle_starttag(self, tag, attrs):
        self.partes.append(" ")

    def handle_startendtag(self, tag, attrs):
        self.partes.append(" ")

    def handle_endtag(self, tag):
        self.partes.append(" ")

    def handle_data(self, data):
        self.partes.append(data)

    def handle_entityref(self, name):
        self.partes.append(f"&{name};")

    def handle_charref(self, name):
        self.partes.append(f"&#{name};")

    def handle_comment(self, data):
        self.partes.append(" ")

    def handle_decl(self, decl):
        self.partes.append(" ")


def texto_de(html: str) -> str:
    """O texto da página sem as tags, para conferir frases e palavras."""
    p = _Texto()
    p.feed(html)
    p.close()
    return "".join(p.partes)

import build_noticias  # noqa: E402

SLUG = "lci-lca-imposto-de-renda-5-por-cento"
SLUG_FOCUS = "focus-ipca-2026-5-20-por-cento"
SLUG_SALARIO = "salario-minimo-2027-1743-reais"
SLUG_IGP10 = "igp-10-dezembro-2026-atacado-alivia-consumo-nao"
SLUG_CESTA = "nova-cesta-ipca-2027-plano-de-saude-maior-peso"
SLUG_PTAX = "ptax-dezembro-2026-dolar-do-contrato"
SLUG_ESCALA = "escala-5x2-42-horas-valor-da-hora"
SLUG_IPCS = "ipc-s-dezembro-2026-conta-de-luz"
SLUG_RPM = "rpm-dezembro-2026-ipca-acima-do-teto-em-2027"
SLUG_PAF = "paf-2027-divida-federal-11-5-trilhoes"
SLUG_ONIBUS = "onibus-sao-paulo-escala-5x2-1-bilhao-sptrans"
SLUG_ELNINO = "el-nino-19-bilhoes-prejuizo-prevencao"
SLUG_FOCUS21 = "focus-ipca-2027-5-38-pib-0-60"
SLUG_IPCA15 = "ipca-15-dezembro-2026-fecha-2026-em-5-08"
SLUG_CUBA = "ataque-dos-eua-a-cuba-dolar-e-combustiveis"
SLUG_CREDITO = "inadimplencia-recorde-novembro-2026-juros-50-por-cento"
SLUG_DIVIDA = "divida-bruta-pico-92-1-por-cento-2031-tesouro"
SLUG_INDUSTRIA = "confianca-da-industria-dezembro-2026-estoques"
SLUG_DATASET = "dataset-aberto-nove-analises"
SLUG_IGPM = "igp-m-dezembro-2026-fecha-ano-6-73-por-cento"
SLUG_ICMS = "icms-gasolina-diesel-glp-sobe-fevereiro-2027"
SLUG_FOCUSFIM = "focus-fim-de-ano-2026-acima-do-teto"
SLUG_TESOURO = "deficit-governo-central-novembro-2026-cai-55-por-cento"
SLUG_PNAD = "desocupacao-5-por-cento-novembro-2026-menor-serie"
SLUG_DIVIDABRUTA = "divida-bruta-novembro-2026-83-6-por-cento"
SLUG_CAGED = "caged-novembro-2026-fecha-12751-vagas-formais"
SLUG_RMD = "divida-federal-novembro-2026-juros-95-por-cento-da-alta"
SLUG_IR = "imposto-de-renda-2027-isencao-ate-60-mil-no-ano"
SLUG_GASOLINA = "gasolina-janeiro-2027-desconto-cai-079-por-litro"
URL = f"https://observatoriodetaxas.tec.br/noticias/{SLUG}/"


class Noticias(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.saida = build_noticias.gerar()
        cls.hub = cls.saida["noticias/index.html"]
        cls.artigo = cls.saida[f"noticias/{SLUG}/index.html"]
        cls.feed = cls.saida["noticias/feed.xml"]
        cls.focus = cls.saida[f"noticias/{SLUG_FOCUS}/index.html"]
        cls.salario = cls.saida[f"noticias/{SLUG_SALARIO}/index.html"]
        cls.igp10 = cls.saida[f"noticias/{SLUG_IGP10}/index.html"]
        cls.cesta = cls.saida[f"noticias/{SLUG_CESTA}/index.html"]
        cls.ptax = cls.saida[f"noticias/{SLUG_PTAX}/index.html"]
        cls.escala = cls.saida[f"noticias/{SLUG_ESCALA}/index.html"]
        cls.ipcs = cls.saida[f"noticias/{SLUG_IPCS}/index.html"]
        cls.rpm = cls.saida[f"noticias/{SLUG_RPM}/index.html"]
        cls.paf = cls.saida[f"noticias/{SLUG_PAF}/index.html"]
        cls.onibus = cls.saida[f"noticias/{SLUG_ONIBUS}/index.html"]
        cls.elnino = cls.saida[f"noticias/{SLUG_ELNINO}/index.html"]
        cls.focus21 = cls.saida[f"noticias/{SLUG_FOCUS21}/index.html"]
        cls.ipca15 = cls.saida[f"noticias/{SLUG_IPCA15}/index.html"]
        cls.cuba = cls.saida[f"noticias/{SLUG_CUBA}/index.html"]
        cls.credito = cls.saida[f"noticias/{SLUG_CREDITO}/index.html"]
        cls.divida = cls.saida[f"noticias/{SLUG_DIVIDA}/index.html"]
        cls.industria = cls.saida[f"noticias/{SLUG_INDUSTRIA}/index.html"]
        cls.dataset = cls.saida[f"noticias/{SLUG_DATASET}/index.html"]
        cls.igpm = cls.saida[f"noticias/{SLUG_IGPM}/index.html"]
        cls.icms = cls.saida[f"noticias/{SLUG_ICMS}/index.html"]
        cls.focusfim = cls.saida[f"noticias/{SLUG_FOCUSFIM}/index.html"]
        cls.tesouro = cls.saida[f"noticias/{SLUG_TESOURO}/index.html"]
        cls.pnad = cls.saida[f"noticias/{SLUG_PNAD}/index.html"]
        cls.rmd = cls.saida[f"noticias/{SLUG_RMD}/index.html"]
        cls.ir = cls.saida[f"noticias/{SLUG_IR}/index.html"]
        cls.gasolina = cls.saida[f"noticias/{SLUG_GASOLINA}/index.html"]

    def paginas_do_arquivo(self):
        """As páginas do arquivo paginado (30/12/2026): a página 1 em
        noticias/index.html e as demais em noticias/pagina/N/."""
        paginas = {1: self.saida["noticias/index.html"]}
        for chave, html in self.saida.items():
            m = re.fullmatch(r"noticias/pagina/(\d+)/index\.html", chave)
            if m:
                paginas[int(m.group(1))] = html
        return paginas

    def test_gera_hub_texto_e_feed(self):
        esperado = {
            "noticias/index.html",
            f"noticias/{SLUG}/index.html",
            f"noticias/{SLUG_FOCUS}/index.html",
            f"noticias/{SLUG_SALARIO}/index.html",
            f"noticias/{SLUG_IGP10}/index.html",
            f"noticias/{SLUG_CESTA}/index.html",
            f"noticias/{SLUG_PTAX}/index.html",
            f"noticias/{SLUG_ESCALA}/index.html",
            f"noticias/{SLUG_IPCS}/index.html",
            f"noticias/{SLUG_RPM}/index.html",
            f"noticias/{SLUG_PAF}/index.html",
            f"noticias/{SLUG_ONIBUS}/index.html",
            f"noticias/{SLUG_ELNINO}/index.html",
            f"noticias/{SLUG_FOCUS21}/index.html",
            f"noticias/{SLUG_IPCA15}/index.html",
            f"noticias/{SLUG_CUBA}/index.html",
            f"noticias/{SLUG_CREDITO}/index.html",
            f"noticias/{SLUG_DIVIDA}/index.html",
            f"noticias/{SLUG_INDUSTRIA}/index.html",
            f"noticias/{SLUG_DATASET}/index.html",
            f"noticias/{SLUG_IGPM}/index.html",
            f"noticias/{SLUG_ICMS}/index.html",
            f"noticias/{SLUG_FOCUSFIM}/index.html",
            f"noticias/{SLUG_TESOURO}/index.html",
            f"noticias/{SLUG_PNAD}/index.html",
            f"noticias/{SLUG_DIVIDABRUTA}/index.html",
            f"noticias/{SLUG_CAGED}/index.html",
            f"noticias/{SLUG_RMD}/index.html",
            f"noticias/{SLUG_IR}/index.html",
            f"noticias/{SLUG_GASOLINA}/index.html",
            "noticias/feed.xml",
            "sitemap-noticias.xml",
        }
        # O arquivo paginado (30/12/2026): uma página nova a cada
        # POR_PAGINA matérias, a primeira no próprio hub.
        total = build_noticias._total_paginas()
        esperado.update(
            f"noticias/pagina/{n}/index.html"
            for n in range(2, total + 1))
        self.assertEqual(set(self.saida), esperado)
        # A matéria mais recente abre a página 1 do arquivo.
        recente = build_noticias.ARTIGOS[0]
        self.assertIn(f'href="{recente["slug"]}/"', self.hub)
        self.assertIn('href="feed.xml"', self.hub)

    def test_arquivo_paginado_contrato(self):
        # Paginação de 30/12/2026: 10 matérias por página, página 1 em
        # /noticias/, as demais em /noticias/pagina/N/, canonical
        # própria por página, rel prev/next no cabeçalho, navegação
        # numerada sob a lista e cada matéria em uma página só.
        por = build_noticias.POR_PAGINA
        self.assertEqual(por, 10)
        total = build_noticias._total_paginas()
        paginas = self.paginas_do_arquivo()
        self.assertEqual(sorted(paginas), list(range(1, total + 1)))
        # Página 1: só as mais recentes, com os hrefs relativos de
        # sempre; nada das páginas seguintes vaza para ela.
        for a in build_noticias.ARTIGOS[:por]:
            self.assertIn(f'href="{a["slug"]}/"', paginas[1])
        for a in build_noticias.ARTIGOS[por:]:
            self.assertNotIn(f'href="{a["slug"]}/"', paginas[1])
        self.assertIn(
            f'<link rel="canonical" href="{build_noticias.URL_HUB}"/>',
            paginas[1])
        self.assertIn(
            f'<link rel="next" href="{build_noticias.URL_HUB}pagina/2/"/>',
            paginas[1])
        self.assertNotIn('rel="prev"', paginas[1])
        self.assertIn('href="pagina/2/"', paginas[1])
        self.assertIn('aria-current="page">1</span>', paginas[1])
        # Página do meio: prev e next, nos dois formatos (absoluto no
        # cabeçalho, relativo na navegação).
        meio = paginas[2]
        self.assertIn(
            f'<link rel="canonical" '
            f'href="{build_noticias.URL_HUB}pagina/2/"/>', meio)
        self.assertIn(
            f'<link rel="prev" href="{build_noticias.URL_HUB}"/>', meio)
        self.assertIn(
            f'<link rel="next" '
            f'href="{build_noticias.URL_HUB}pagina/3/"/>', meio)
        self.assertIn('href="../../"', meio)
        self.assertIn('href="../3/"', meio)
        self.assertIn('aria-current="page">2</span>', meio)
        self.assertIn(f"Página 2 de {total}", meio)
        # Última página: prev sem next, canonical própria.
        ultima = paginas[total]
        self.assertIn(
            f'<link rel="canonical" '
            f'href="{build_noticias.URL_HUB}pagina/{total}/"/>', ultima)
        self.assertIn('rel="prev"', ultima)
        self.assertNotIn('rel="next"', ultima)
        # Cada matéria aparece em exatamente uma página do arquivo.
        for a in build_noticias.ARTIGOS:
            links = 0
            for n, html in paginas.items():
                prefixo = "" if n == 1 else "../../"
                links += html.count(f'href="{prefixo}{a["slug"]}/"')
            self.assertEqual(links, 1, a["slug"])
        # O sitemap publicado lista as páginas do arquivo.
        sitemap = (DOCS / "sitemap.xml").read_text(encoding="utf-8")
        for n in range(2, total + 1):
            self.assertIn(f"{build_noticias.URL_HUB}pagina/{n}/", sitemap)
        # O estilo da navegação mora no CSS da notícia.
        self.assertIn(".noticia .paginacao{", build_noticias.NOTICIA_CSS)

    def test_metadados_do_texto(self):
        titulo = re.search(r"<title>([^<]+)</title>", self.artigo).group(1)
        self.assertLessEqual(len(titulo), 70)
        self.assertIn(f'<link rel="canonical" href="{URL}"/>', self.artigo)
        self.assertIn('<meta property="og:type" content="article"/>', self.artigo)
        self.assertIn('<meta property="article:published_time" content="2026-12-14"/>', self.artigo)
        self.assertIn('<meta property="article:modified_time" content="2026-12-17"/>', self.artigo)
        self.assertIn('href="https://observatoriodetaxas.tec.br/noticias/feed.xml"', self.artigo)
        self.assertEqual(self.artigo.count("<h1>"), 1)

    def test_dados_estruturados_de_noticia(self):
        blocos = re.findall(r'<script type="application/ld\+json">(.*?)</script>', self.artigo, re.S)
        tipos = [json.loads(b)["@type"] for b in blocos]
        self.assertIn("NewsArticle", tipos)
        noticia = next(json.loads(b) for b in blocos if json.loads(b)["@type"] == "NewsArticle")
        self.assertEqual(noticia["datePublished"], "2026-12-14T12:00:00-03:00")
        self.assertEqual(noticia["dateModified"], "2026-12-17T12:00:00-03:00")
        self.assertEqual(noticia["url"], URL)

    def test_situacao_conta_fontes_e_aviso(self):
        for trecho in (
            "Situação em 17 de dezembro de 2026",
            "sancionada sem vetos",
            "Lei nº 15.588",
            "emitidos e",
            "integralizados até 31 de dezembro de 2026 continuam isentos",
            "85,5 por cento do CDI",
            "94,7 por cento do CDI",
            "CRI, CRA e LIG",
            "não é recomendação de investimento",
            "Fontes consultadas",
            "lucascanuto.adv.br",
            "bittarantunes.com",
            "modusconsultoria.com.br",
            "planalto.gov.br",
        ):
            self.assertIn(trecho, self.artigo)

    def test_links_internos_relacionados_existem(self):
        for href in (
            "../../indicadores/cdi/",
            "../../simulador-cdi/",
            "../../comparador/",
            "../../guias/selic/",
            "../../quanto-rende-a-poupanca/",
            "../../tesouro-direto/",
        ):
            self.assertIn(f'href="{href}"', self.artigo)
            alvo = (DOCS / "noticias" / SLUG / href).resolve()
            self.assertTrue((alvo / "index.html").is_file(), href)

    def test_texto_sem_marcas_proibidas(self):
        corpo = sem_blocos(self.artigo, "style", "script")
        texto = texto_de(corpo)
        self.assertNotIn("—", texto)
        self.assertNotRegex(texto.lower(), r"\bciclo\b")
        self.assertNotIn("None", texto)
        self.assertNotIn("{", corpo)

    def test_feed_proprio_valido(self):
        raiz = ET.fromstring(self.feed)
        itens = raiz.findall("./channel/item")
        self.assertEqual(len(itens), 29)
        self.assertEqual(itens[0].findtext("link"),
                         f"https://observatoriodetaxas.tec.br/noticias/{SLUG_GASOLINA}/")
        self.assertEqual(itens[1].findtext("link"),
                         f"https://observatoriodetaxas.tec.br/noticias/{SLUG_IR}/")
        self.assertEqual(itens[2].findtext("link"),
                         f"https://observatoriodetaxas.tec.br/noticias/{SLUG_RMD}/")
        self.assertEqual(itens[3].findtext("link"),
                         f"https://observatoriodetaxas.tec.br/noticias/{SLUG_CAGED}/")
        self.assertEqual(itens[4].findtext("link"),
                         f"https://observatoriodetaxas.tec.br/noticias/{SLUG_DIVIDABRUTA}/")
        self.assertEqual(itens[5].findtext("link"),
                         f"https://observatoriodetaxas.tec.br/noticias/{SLUG_FOCUSFIM}/")
        self.assertEqual(itens[6].findtext("link"),
                         f"https://observatoriodetaxas.tec.br/noticias/{SLUG_ICMS}/")
        self.assertEqual(itens[7].findtext("link"),
                         f"https://observatoriodetaxas.tec.br/noticias/{SLUG_TESOURO}/")
        self.assertEqual(itens[8].findtext("link"),
                         f"https://observatoriodetaxas.tec.br/noticias/{SLUG_PNAD}/")
        self.assertEqual(itens[9].findtext("link"),
                         f"https://observatoriodetaxas.tec.br/noticias/{SLUG_DATASET}/")
        self.assertEqual(itens[10].findtext("link"),
                         f"https://observatoriodetaxas.tec.br/noticias/{SLUG_IGPM}/")
        self.assertEqual(itens[11].findtext("link"),
                         f"https://observatoriodetaxas.tec.br/noticias/{SLUG_DIVIDA}/")
        self.assertEqual(itens[12].findtext("link"),
                         f"https://observatoriodetaxas.tec.br/noticias/{SLUG_INDUSTRIA}/")
        self.assertEqual(itens[13].findtext("link"),
                         f"https://observatoriodetaxas.tec.br/noticias/{SLUG_CREDITO}/")
        self.assertEqual(itens[14].findtext("link"),
                         f"https://observatoriodetaxas.tec.br/noticias/{SLUG_CUBA}/")
        self.assertEqual(itens[15].findtext("link"),
                         f"https://observatoriodetaxas.tec.br/noticias/{SLUG_IPCA15}/")
        self.assertEqual(itens[16].findtext("link"),
                         f"https://observatoriodetaxas.tec.br/noticias/{SLUG_FOCUS21}/")
        self.assertEqual(itens[17].findtext("link"),
                         f"https://observatoriodetaxas.tec.br/noticias/{SLUG_ELNINO}/")
        self.assertEqual(itens[18].findtext("link"),
                         f"https://observatoriodetaxas.tec.br/noticias/{SLUG_ONIBUS}/")
        self.assertEqual(itens[19].findtext("link"),
                         f"https://observatoriodetaxas.tec.br/noticias/{SLUG_PAF}/")
        self.assertEqual(itens[20].findtext("link"),
                         f"https://observatoriodetaxas.tec.br/noticias/{SLUG_RPM}/")
        self.assertEqual(itens[21].findtext("link"),
                         f"https://observatoriodetaxas.tec.br/noticias/{SLUG_IPCS}/")
        self.assertEqual(itens[22].findtext("link"),
                         f"https://observatoriodetaxas.tec.br/noticias/{SLUG_ESCALA}/")
        self.assertEqual(itens[23].findtext("link"),
                         f"https://observatoriodetaxas.tec.br/noticias/{SLUG_PTAX}/")
        self.assertEqual(itens[24].findtext("link"),
                         f"https://observatoriodetaxas.tec.br/noticias/{SLUG_CESTA}/")
        self.assertEqual(itens[25].findtext("link"),
                         f"https://observatoriodetaxas.tec.br/noticias/{SLUG_IGP10}/")
        self.assertEqual(itens[26].findtext("link"),
                         f"https://observatoriodetaxas.tec.br/noticias/{SLUG_SALARIO}/")
        self.assertEqual(itens[27].findtext("link"),
                         f"https://observatoriodetaxas.tec.br/noticias/{SLUG_FOCUS}/")
        self.assertEqual(itens[28].findtext("link"), URL)
        self.assertIn("31 Dec 2026", itens[1].findtext("pubDate"))
        self.assertIn("31 Dec 2026", itens[2].findtext("pubDate"))
        self.assertIn("30 Dec 2026", itens[3].findtext("pubDate"))
        self.assertIn("30 Dec 2026", itens[4].findtext("pubDate"))
        self.assertIn("29 Dec 2026", itens[5].findtext("pubDate"))

    def test_el_nino_com_embed_ipca_e_conta_corrigida(self):
        for trecho in (
            "Situação em 20 de dezembro de 2026",
            "ultrapassam 19 bilhões de reais em cinco meses",
            "46 mortes",
            "15,9 milhões de pessoas afetadas",
            "1.734 municípios com decreto",
            "142.762",
            "13,4 bilhões de reais são perdas privadas",
            "8,3 bilhões de reais",
            "S2ID",
            "Não é uma medição independente",
            "código a cada Plano Plurianual",
            "6,54 bilhões de reais",
            "409 milhões de reais por",
            "584 milhões de reais por ano em valores de novembro de 2026",
            "cerca de 32 anos",
            "cerca de 27 vezes",
            "7,7 anos do programa inteiro",
            "8,87 bilhões de reais aplicados em prevenção",
            "sem restos a pagar",
            "Correlação não é causalidade",
            "Lei 12.608 de 2012",
            "s=433",
            "indicadores/ipca/",
            "cnm.org.br",
            "BOLETIM%20JULHO-NOVEMBRO%20%281%29.pdf",
            "siop.planejamento.gov.br",
            "portal.tcu.gov.br",
            "portaldalegislacao.presidencia.gov.br",
            "não é recomendação de política pública",
            "Fontes consultadas",
        ):
            self.assertIn(trecho, self.elnino)
        # Foto licenciada da seca de Sobradinho: figura com crédito e link
        # da licença na página, e miniatura no cartão dela no arquivo
        # paginado (a matéria é de 20/12 e mora além da página 1).
        self.assertIn('class="foto"', self.elnino)
        self.assertIn('src="foto-seca.jpg"', self.elnino)
        self.assertIn("Marcello Casal Jr, da Agência Brasil", self.elnino)
        self.assertIn("https://creativecommons.org/licenses/by/3.0/br/deed.pt",
                      self.elnino)
        arquivo = "".join(self.paginas_do_arquivo().values())
        self.assertIn(f'{SLUG_ELNINO}/foto-seca.jpg', arquivo)

    def test_onibus_sptrans_com_embed_e_pedido(self):
        for trecho in (
            "Situação em 19 de dezembro de 2026",
            "8,5 mil profissionais a mais",
            "6,34 reais",
            "19,6%",
            "7,6%",
            "960 milhões",
            "117,6 mil reais por profissional ao ano",
            "13,1 bilhões de reais",
            "13,6 bilhões",
            "enviou à Assessoria de Imprensa da SPTrans, em 19 de dezembro de 2026",
            "o pedido ainda não teve",
            "Se não chegar, o silêncio",
            "Fontes consultadas",
        ):
            self.assertIn(trecho, self.onibus)
        self.assertIn("../../embed.html?s=1619", self.onibus)
        self.assertIn("frame-src 'self'", self.onibus)
        for href in ("../../indicadores/salario-minimo/",
                     "../../indicadores/empregos-formais/",
                     "../../noticias/escala-5x2-42-horas-valor-da-hora/",
                     "../../noticias/salario-minimo-2027-1743-reais/",
                     "../../reajuste/", "../../retransmissora.html"):
            self.assertIn(f'href="{href}"', self.onibus)
            alvo = (DOCS / "noticias" / SLUG_ONIBUS / href).resolve()
            esperado = alvo if alvo.suffix == ".html" else alvo / "index.html"
            self.assertTrue(esperado.is_file(), href)

    def test_focus_com_embed_da_serie_historica(self):
        for trecho in (
            "Situação em 14 de dezembro de 2026",
            "5,20 por cento",
            "quarta alta seguida",
            "4,82 por cento",
            "teto de 4,50 por cento",
            "não é recomendação de investimento",
            "Fontes consultadas",
            "API Olinda",
            "Leonardo Sá, da Agência Senado",
            "CC BY 2.0",
        ):
            self.assertIn(trecho, self.focus)
        self.assertIn("../../embed.html?s=13522", self.focus)
        self.assertIn("frame-src 'self'", self.focus)
        self.assertIn('<figure class="foto">', self.focus)
        self.assertIn('src="foto-banco-central.jpg"', self.focus)
        self.assertTrue((DOCS / "noticias" / SLUG_FOCUS / "foto-banco-central.jpg").is_file())
        foto_url = f"https://observatoriodetaxas.tec.br/noticias/{SLUG_FOCUS}/foto-banco-central.jpg"
        self.assertIn(f'<meta property="og:image" content="{foto_url}"/>', self.focus)
        self.assertIn('<meta property="og:image:width" content="1200"/>', self.focus)
        self.assertIn('<meta property="og:image:height" content="675"/>', self.focus)
        self.assertIn(f'"image": [{{"@type": "ImageObject", "url": "{foto_url}", "width": 1200, "height": 675}}]', self.focus)
        for href in ("../../indicadores/ipca/", "../../indicadores/ipca-12-meses/",
                     "../../focus/", "../../copom/"):
            self.assertIn(f'href="{href}"', self.focus)
            alvo = (DOCS / "noticias" / SLUG_FOCUS / href).resolve()
            self.assertTrue((alvo / "index.html").is_file(), href)
        corpo = sem_blocos(self.focus, "style", "script")
        texto = texto_de(corpo)
        self.assertNotIn("—", texto)
        self.assertNotRegex(texto.lower(), r"\bciclo\b")

    def test_focus_21_12_com_foto_embed_e_conta_aberta(self):
        for trecho in (
            "Situação em 21 de dezembro de 2026",
            "estatística de 18 de dezembro",
            "5,38 por cento",
            "0,60 por cento",
            "0,88 ponto percentual acima do teto",
            "1,41 por cento",
            "12,75 por cento",
            "5,6807 reais",
            "6,99 por cento",
            "4,73 por cento",
            "não é recomendação de investimento",
            "Fontes consultadas",
            "API Olinda",
            "foto-bcb.jpg",
            "Banco Central do Brasil, via Wikimedia Commons",
            "creativecommons.org/licenses/by/2.0",
        ):
            self.assertIn(trecho, self.focus21)
        self.assertIn("../../embed.html?s=13522", self.focus21)
        self.assertIn("frame-src 'self'", self.focus21)
        self.assertIn('class="ouvir"', self.focus21)
        self.assertIn("9 min 2 s", self.focus21)
        for href in ("../../focus/", "../../indicadores/ipca-12-meses/",
                     "../../copom/", "../../juro-real-hoje/",
                     "../../quanto-vale-o-dolar-hoje/"):
            self.assertIn(f'href="{href}"', self.focus21)
            alvo = (DOCS / "noticias" / SLUG_FOCUS21 / href).resolve()
            self.assertTrue((alvo / "index.html").is_file(), href)
        corpo = sem_blocos(self.focus21, "style", "script")
        texto = texto_de(corpo)
        self.assertNotIn("—", texto)
        self.assertNotRegex(texto.lower(), r"\bciclo\b")

    def test_ir_2027_com_embed_conta_aberta_e_audio(self):
        for trecho in (
            "Situação em 31 de dezembro de 2026",
            "Lei 15.270, de 26 de novembro de 2025",
            "60.000 reais",
            "88.200 reais",
            "2.694,15",
            "8.429,73",
            "0,095575",
            "17.640 reais",
            "29.145,60",
            "1.870,09",
            "4.495,34",
            "1.739,48",
            "2.755,86",
            "8.455,34",
            "19,13",
            "8.436,21",
            "600.000 reais",
            "50.000 reais num mesmo mês",
            "não publicou as regras da declaração",
            "não coleta nenhuma série de Imposto de Renda",
            "não é orientação jurídica nem contábil",
            "Fontes consultadas",
            "planalto.gov.br",
            "gov.br/receitafederal",
            "Pillar Pedreira, da Agência Senado",
            "Creative Commons Atribuição 2.0",
        ):
            self.assertIn(trecho, self.ir)
        self.assertIn("../../embed.html?s=1619", self.ir)
        self.assertIn("frame-src 'self'", self.ir)
        self.assertIn('<figure class="foto">', self.ir)
        self.assertIn('src="foto-fazenda.jpg"', self.ir)
        self.assertTrue((DOCS / "noticias" / SLUG_IR / "foto-fazenda.jpg").is_file())
        foto_url = f"https://observatoriodetaxas.tec.br/noticias/{SLUG_IR}/foto-fazenda.jpg"
        self.assertIn(f'<meta property="og:image" content="{foto_url}"/>', self.ir)
        self.assertIn('<meta property="og:image:width" content="1200"/>', self.ir)
        self.assertIn('<meta property="og:image:height" content="675"/>', self.ir)
        self.assertIn(f'"image": [{{"@type": "ImageObject", "url": "{foto_url}", "width": 1200, "height": 675}}]', self.ir)
        # Narração no ar com a matéria: player, duração de 810 segundos
        # (13 min 30 s) e o arquivo na pasta da notícia.
        self.assertIn('<audio preload="none" src="audio.mp3"', self.ir)
        self.assertIn(f'data-ouvir="{SLUG_IR}"', self.ir)
        self.assertIn("13 min 30 s", self.ir)
        self.assertTrue((DOCS / "noticias" / SLUG_IR / "audio.mp3").is_file())
        for href in ("../../indicadores/salario-minimo/",
                     "../../calculadoras/",
                     "../../darf-em-atraso/",
                     f"../{SLUG_SALARIO}/",
                     f"../{SLUG}/"):
            self.assertIn(f'href="{href}"', self.ir)
            alvo = (DOCS / "noticias" / SLUG_IR / href).resolve()
            self.assertTrue((alvo / "index.html").is_file(), href)
        corpo = sem_blocos(self.ir, "style", "script")
        texto = texto_de(corpo)
        self.assertNotIn("—", texto)
        self.assertNotRegex(texto.lower(), r"\bciclo\b")

    def test_salario_minimo_com_embed_e_conta_aberta(self):
        for trecho in (
            "Situação em 24 de dezembro de 2026",
            "confirmou esse valor em 11 de dezembro",
            "o Congresso aprovou o Orçamento de 2027",
            "Decreto 13.219, de 23 de dezembro de 2026",
            "edição extra do Diário Oficial da União",
            "58,10 reais",
            "8,30 reais",
            "8,72 reais",
            "planalto.gov.br",
            "1.743 reais",
            "122 reais a mais",
            "7,53 por cento",
            "4,89 por cento em 12 meses",
            "1.700,27",
            "1.742,77",
            "435,75 reais",
            "não é orientação jurídica",
            "Fontes consultadas",
            "agenciadenoticias.ibge.gov.br",
            "contabeis.com.br",
            "Marcello Casal Jr, da Agência Brasil",
            "CC BY 3.0 Brasil",
        ):
            self.assertIn(trecho, self.salario)
        self.assertIn("../../embed.html?s=1619", self.salario)
        self.assertIn("frame-src 'self'", self.salario)
        self.assertIn('<figure class="foto">', self.salario)
        self.assertIn('src="foto-carteira.jpg"', self.salario)
        self.assertTrue((DOCS / "noticias" / SLUG_SALARIO / "foto-carteira.jpg").is_file())
        foto_url = f"https://observatoriodetaxas.tec.br/noticias/{SLUG_SALARIO}/foto-carteira.jpg"
        self.assertIn(f'<meta property="og:image" content="{foto_url}"/>', self.salario)
        self.assertIn('<meta property="og:image:width" content="1200"/>', self.salario)
        self.assertIn('<meta property="og:image:height" content="675"/>', self.salario)
        self.assertIn(f'"image": [{{"@type": "ImageObject", "url": "{foto_url}", "width": 1200, "height": 675}}]', self.salario)
        for href in ("../../indicadores/salario-minimo/", "../../indicadores/inpc/",
                     "../../reajuste/", "../../qual-o-salario-minimo-hoje/"):
            self.assertIn(f'href="{href}"', self.salario)
            alvo = (DOCS / "noticias" / SLUG_SALARIO / href).resolve()
            self.assertTrue((alvo / "index.html").is_file(), href)
        corpo = sem_blocos(self.salario, "style", "script")
        texto = texto_de(corpo)
        self.assertNotIn("—", texto)
        self.assertNotRegex(texto.lower(), r"\bciclo\b")


    def test_igp10_com_embed_do_igpm_e_conta_aberta(self):
        for trecho in (
            "Situação em 15 de dezembro de 2026",
            "0,65 por cento",
            "6,27 por cento",
            "0,71 por cento",
            "2,01 por cento",
            "0,648",
            "não coleta o IGP-10",
            "2.125,20 reais",
            "não é recomendação financeira",
            "Fontes consultadas",
            "reuters.com",
            "Gisele Porcaro, via Wikimedia Commons",
            "CC BY 2.0",
        ):
            self.assertIn(trecho, self.igp10)
        self.assertIn("../../embed.html?s=189", self.igp10)
        self.assertIn("frame-src 'self'", self.igp10)
        self.assertIn('<figure class="foto">', self.igp10)
        self.assertIn('src="foto-ceasa.jpg"', self.igp10)
        self.assertTrue((DOCS / "noticias" / SLUG_IGP10 / "foto-ceasa.jpg").is_file())
        foto_url = f"https://observatoriodetaxas.tec.br/noticias/{SLUG_IGP10}/foto-ceasa.jpg"
        self.assertIn(f'<meta property="og:image" content="{foto_url}"/>', self.igp10)
        self.assertIn('<meta property="og:image:width" content="1200"/>', self.igp10)
        self.assertIn('<meta property="og:image:height" content="675"/>', self.igp10)
        self.assertIn(f'"image": [{{"@type": "ImageObject", "url": "{foto_url}", "width": 1200, "height": 675}}]', self.igp10)
        for href in ("../../indicadores/igp-m/", "../../indicadores/igp-di/",
                     "../../reajuste/", "../../guias/ipca-igpm-inpc-igpdi/"):
            self.assertIn(f'href="{href}"', self.igp10)
            alvo = (DOCS / "noticias" / SLUG_IGP10 / href).resolve()
            self.assertTrue((alvo / "index.html").is_file(), href)
        corpo = sem_blocos(self.igp10, "style", "script")
        texto = texto_de(corpo)
        self.assertNotIn("—", texto)
        self.assertNotRegex(texto.lower(), r"\bciclo\b")


    def test_cesta_ipca_com_embed_e_conta_aberta(self):
        for trecho in (
            "Situação em 16 de dezembro de 2026",
            "5,95 por cento",
            "3,63 para 5,95",
            "4,97 por cento",
            "3,85 para 4,64",
            "0,595 ponto",
            "0,232 ponto a mais",
            "POF 2024-2025",
            "77.231 domicílios",
            "desde janeiro de 2020",
            "não é recomendação financeira",
            "Fontes consultadas",
            "agenciadenoticias.ibge.gov.br",
            "Maycon Corazza, via Wikimedia Commons",
            "CC BY-SA 4.0",
        ):
            self.assertIn(trecho, self.cesta)
        self.assertIn("../../embed.html?s=433", self.cesta)
        self.assertIn("frame-src 'self'", self.cesta)
        self.assertIn('<figure class="foto">', self.cesta)
        self.assertIn('src="foto-hospital.jpg"', self.cesta)
        self.assertTrue((DOCS / "noticias" / SLUG_CESTA / "foto-hospital.jpg").is_file())
        foto_url = f"https://observatoriodetaxas.tec.br/noticias/{SLUG_CESTA}/foto-hospital.jpg"
        self.assertIn(f'<meta property="og:image" content="{foto_url}"/>', self.cesta)
        self.assertIn('<meta property="og:image:width" content="1200"/>', self.cesta)
        self.assertIn('<meta property="og:image:height" content="675"/>', self.cesta)
        self.assertIn(f'"image": [{{"@type": "ImageObject", "url": "{foto_url}", "width": 1200, "height": 675}}]', self.cesta)
        for href in ("../../indicadores/ipca/", "../../indicadores/ipca-12-meses/",
                     "../../reajuste/", "../../guias/ipca-igpm-inpc-igpdi/",
                     "../focus-ipca-2026-5-20-por-cento/"):
            self.assertIn(f'href="{href}"', self.cesta)
            alvo = (DOCS / "noticias" / SLUG_CESTA / href).resolve()
            self.assertTrue((alvo / "index.html").is_file(), href)
        corpo = sem_blocos(self.cesta, "style", "script")
        texto = texto_de(corpo)
        self.assertNotIn("—", texto)
        self.assertNotRegex(texto.lower(), r"\bciclo\b")


    def test_lci_lca_com_foto_licenciada(self):
        for trecho in (
            "Roosevelt Pinheiro, da Agência Brasil",
            "CC BY 3.0 Brasil",
        ):
            self.assertIn(trecho, self.artigo)
        self.assertIn('<figure class="foto">', self.artigo)
        self.assertIn('src="foto-colheita.jpg"', self.artigo)
        self.assertTrue((DOCS / "noticias" / SLUG / "foto-colheita.jpg").is_file())
        foto_url = f"https://observatoriodetaxas.tec.br/noticias/{SLUG}/foto-colheita.jpg"
        self.assertIn(f'<meta property="og:image" content="{foto_url}"/>', self.artigo)
        self.assertIn('<meta property="og:image:width" content="1200"/>', self.artigo)
        self.assertIn('<meta property="og:image:height" content="675"/>', self.artigo)
        self.assertIn(f'"image": [{{"@type": "ImageObject", "url": "{foto_url}", "width": 1200, "height": 675}}]', self.artigo)

    def test_ptax_com_foto_embed_e_conta_aberta(self):
        for trecho in (
            "Situação em 17 de dezembro de 2026, depois do fechamento",
            "5,6771",
            "1,72 por cento",
            "5,7256 reais",
            "0,75 por cento",
            "3,16 por cento",
            "5,5501",
            "43,50 reais",
            "175,50 reais",
            "48,50 reais",
            "5,9708 reais em 23 de novembro",
            "não é recomendação de investimento",
            "Fontes consultadas",
            "Pratikxox, via Pexels",
            "licença do Pexels",
        ):
            self.assertIn(trecho, self.ptax)
        self.assertIn("../../embed.html?s=1", self.ptax)
        self.assertIn("frame-src 'self'", self.ptax)
        self.assertIn('src="foto-dolar.jpg"', self.ptax)
        self.assertTrue((DOCS / "noticias" / SLUG_PTAX / "foto-dolar.jpg").is_file())
        foto_url = f"https://observatoriodetaxas.tec.br/noticias/{SLUG_PTAX}/foto-dolar.jpg"
        self.assertIn(f'<meta property="og:image" content="{foto_url}"/>', self.ptax)
        self.assertIn('<meta property="og:image:width" content="1200"/>', self.ptax)
        self.assertIn('<meta property="og:image:height" content="675"/>', self.ptax)
        self.assertIn(f'"image": [{{"@type": "ImageObject", "url": "{foto_url}", "width": 1200, "height": 675}}]', self.ptax)
        for href in ("../../indicadores/dolar/", "../../indicadores/dolar-compra/",
                     "../../guias/dolar-ptax/", "../../reajuste/"):
            self.assertIn(f'href="{href}"', self.ptax)
            alvo = (DOCS / "noticias" / SLUG_PTAX / href).resolve()
            self.assertTrue((alvo / "index.html").is_file(), href)
        corpo = sem_blocos(self.ptax, "style", "script")
        texto = texto_de(corpo)
        self.assertNotIn("—", texto)
        self.assertNotRegex(texto.lower(), r"\bciclo\b")


    def test_escala_5x2_com_foto_embed_e_conta_da_hora(self):
        for trecho in (
            "Situação em 16 de dezembro de 2026",
            "Emenda Constitucional 141 de 2026",
            "42 horas semanais",
            "8 horas e 24 minutos",
            "15 de dezembro de 2027",
            "divisor 210",
            "7,72 reais",
            "4,76 por cento",
            "8,11 reais",
            "11,58 reais",
            "1.743 reais",
            "8,30 reais",
            "não é orientação jurídica ou trabalhista",
            "Fontes consultadas",
            "Meshack Emmanuel Kazanshyi, via Pexels",
            "licença do Pexels",
        ):
            self.assertIn(trecho, self.escala)
        self.assertIn("../../embed.html?s=1619", self.escala)
        self.assertIn("frame-src 'self'", self.escala)
        self.assertIn('src="foto-relogio.jpg"', self.escala)
        self.assertTrue((DOCS / "noticias" / SLUG_ESCALA / "foto-relogio.jpg").is_file())
        foto_url = f"https://observatoriodetaxas.tec.br/noticias/{SLUG_ESCALA}/foto-relogio.jpg"
        self.assertIn(f'<meta property="og:image" content="{foto_url}"/>', self.escala)
        self.assertIn(f'"image": [{{"@type": "ImageObject", "url": "{foto_url}", "width": 1200, "height": 675}}]', self.escala)
        for href in ("../../indicadores/salario-minimo/", "../../indicadores/inpc/",
                     "../../noticias/salario-minimo-2027-1743-reais/", "../../reajuste/"):
            self.assertIn(f'href="{href}"', self.escala)
            alvo = (DOCS / "noticias" / SLUG_ESCALA / href).resolve()
            self.assertTrue((alvo / "index.html").is_file(), href)
        corpo = sem_blocos(self.escala, "style", "script")
        texto = texto_de(corpo)
        self.assertNotIn("—", texto)
        self.assertNotRegex(texto.lower(), r"\bciclo\b")



    def test_ipc_s_com_foto_embed_e_conta_da_luz(self):
        for trecho in (
            "Situação em 23 de dezembro de 2026",
            "Ainda não é o fechamento de dezembro",
            "coleta até 22 de dezembro",
            "0,82 por cento",
            "0,76 por cento na segunda e 0,66 por cento",
            "4,91 por cento",
            "4,85 por cento na leitura anterior",
            "não\nmede a inflação de sete dias",
            "Cinco dos oito grupos",
            "De 1,12 para 1,46 por cento",
            "de 1,94 para 1,59 por cento",
            "maior taxa entre os oito grupos",
            "De 5,54 para 6,68 por cento",
            "De 30,65 para 18,07 por cento",
            "De 6,30 para 8,77 por cento",
            "De 19,29 para 14,69 por cento",
            "De 9,72 para 10,62 por cento",
            "213,36 reais",
            "320,04 reais",
            "533,40 reais",
            "não coleta o IPC-S",
            "0,36 por cento no mês e acumula 4,82 por cento em",
            "1 a 33 salários mínimos em sete capitais",
            "3,95 para 3,99 por cento",
            "0,264 ponto percentual",
            "0,267 ponto",
            "não é recomendação financeira",
            "Fontes consultadas",
            "terceira quadrissemana de dezembro de 2026",
            "Pok Rie, via Pexels",
            "licença do Pexels",
        ):
            self.assertIn(trecho, self.ipcs)
        self.assertIn("../../embed.html?s=433&amp;de=2023-01", self.ipcs)
        self.assertIn("frame-src 'self'", self.ipcs)
        self.assertIn('src="foto-energia.jpg"', self.ipcs)
        self.assertTrue((DOCS / "noticias" / SLUG_IPCS / "foto-energia.jpg").is_file())
        foto_url = f"https://observatoriodetaxas.tec.br/noticias/{SLUG_IPCS}/foto-energia.jpg"
        self.assertIn(f'<meta property="og:image" content="{foto_url}"/>', self.ipcs)
        self.assertIn('<meta property="og:image:width" content="1200"/>', self.ipcs)
        self.assertIn('<meta property="og:image:height" content="675"/>', self.ipcs)
        self.assertIn(f'"image": [{{"@type": "ImageObject", "url": "{foto_url}", "width": 1200, "height": 675}}]', self.ipcs)
        for href in ("../../indicadores/ipca/", "../../indicadores/ipca-12-meses/",
                     "../ipca-15-dezembro-2026-fecha-2026-em-5-08/",
                     "../nova-cesta-ipca-2027-plano-de-saude-maior-peso/",
                     "../igp-10-dezembro-2026-atacado-alivia-consumo-nao/",
                     "../../reajuste/", "../../guias/ipca-igpm-inpc-igpdi/",
                     "../../guias/reajuste-de-aluguel/"):
            self.assertIn(f'href="{href}"', self.ipcs)
            alvo = (DOCS / "noticias" / SLUG_IPCS / href).resolve()
            self.assertTrue((alvo / "index.html").is_file(), href)
        corpo = sem_blocos(self.ipcs, "style", "script")
        texto = texto_de(corpo)
        self.assertNotIn("—", texto)
        self.assertNotRegex(texto.lower(), r"\bciclo\b")

    def test_ipca15_com_foto_embed_da_propria_serie_e_conta_aberta(self):
        for trecho in (
            "Situação em 23 de dezembro de 2026",
            "0,67 por cento, depois de 0,22 por cento em novembro",
            "fechou o ano de\n2026 com alta de 5,08 por cento",
            "0,58 ponto percentual acima do teto",
            "0,66 por cento no mês e\n5,07 por cento no ano",
            "série 7478 do Banco Central",
            "exatamente 5,08 por cento",
            "cerca de 82 por cento do resultado do mês",
            "impacto de 0,30 ponto percentual",
            "16,52 por cento",
            "15,76 por cento",
            "11,81 por cento",
            "12,47 por cento",
            "1,39 por cento",
            "1,28 por cento",
            "6,29 por cento",
            "2,54 por cento",
            "perto de 0,70 por cento",
            "acumulado de janeiro a\nnovembro está em 4,47 por cento",
            "não é recomendação de investimento",
            "Fontes consultadas",
            "49166-o-ipca-15-e-de-0-67-em-dezembro",
            "Wilfredor, via Wikimedia Commons",
            "CompartilhaIgual 4.0",
        ):
            self.assertIn(trecho, self.ipca15)
        self.assertIn("../../embed.html?s=7478&amp;de=2023-01", self.ipca15)
        self.assertIn("frame-src 'self'", self.ipca15)
        self.assertIn('src="foto-feira.jpg"', self.ipca15)
        self.assertTrue((DOCS / "noticias" / SLUG_IPCA15 / "foto-feira.jpg").is_file())
        self.assertTrue((DOCS / "noticias" / SLUG_IPCA15 / "audio.mp3").is_file())
        foto_url = f"https://observatoriodetaxas.tec.br/noticias/{SLUG_IPCA15}/foto-feira.jpg"
        self.assertIn(f'<meta property="og:image" content="{foto_url}"/>', self.ipca15)
        self.assertIn('<meta property="og:image:width" content="1200"/>', self.ipca15)
        self.assertIn('<meta property="og:image:height" content="675"/>', self.ipca15)
        self.assertIn("10 min", self.ipca15)
        for href in ("../../indicadores/ipca-15/", "../../indicadores/ipca/",
                     "../../indicadores/ipca-12-meses/",
                     "../ipc-s-dezembro-2026-conta-de-luz/",
                     "../focus-ipca-2027-5-38-pib-0-60/",
                     "../salario-minimo-2027-1743-reais/",
                     "../../reajuste/", "../../retransmissora.html"):
            self.assertIn(f'href="{href}"', self.ipca15)
            if href.startswith("../../"):
                alvo = (DOCS / "noticias" / SLUG_IPCA15 / href).resolve()
                self.assertTrue((alvo / "index.html").is_file() or alvo.is_file(), href)
        corpo = sem_blocos(self.ipca15, "style", "script")
        texto = texto_de(corpo)
        self.assertNotIn("—", texto)
        self.assertNotRegex(texto.lower(), r"\bciclo\b")

    def test_rpm_com_foto_embed_e_conta_aberta(self):
        for trecho in (
            "Situação em 17 de dezembro de 2026",
            "Copom de 8 e 9 de dezembro",
            "IPCA-15 de novembro, de 4,64 por cento",
            "5,1 por cento",
            "3,9 por cento projetados em setembro",
            "1,2 ponto percentual",
            "1,4 para 0,7 por cento",
            "4,82 por cento em",
            "três meses seguidos acima do teto",
            "5,18 por cento em 2026 e de 5,32 por cento em 2027",
            "5,5 por cento",
            "5,8 por cento no primeiro trimestre",
            "primeiro trimestre de 2028, com 4,1 por cento",
            "3,6 por",
            "3,2 por cento no segundo trimestre de 2029",
            "acima do centro da meta",
            "4,1 para 5,2 por",
            "3,5 para 4,9 por cento",
            "67 por cento, contra 33 por cento em",
            "não é a probabilidade",
            "seis meses",
            "13,75 por cento até agosto de 2027",
            "13,00 por cento",
            "não é uma promessa do Banco Central",
            "6,3 por cento",
            "5,00 por cento",
            "0,5 para 0,0 por cento",
            "1,5 para 0,5 por cento",
            "El Niño",
            "menos 0,6 por cento",
            "5,70 reais por dólar, contra 5,15 reais em setembro",
            "8,8 para 7,1 por cento",
            "assimetria para cima",
            "2.102 reais",
            "2.090 reais",
            "504 reais em um ano",
            "cerca de 1,9 por cento",
            "não é recomendação de investimento",
            "Fontes consultadas",
            "rpm202612p.pdf",
            "rpm202609p.pdf",
            "João Pavese, via Pexels",
            "licença do Pexels",
            "Não é a sede do Banco Central",
        ):
            self.assertIn(trecho, self.rpm)
        self.assertIn("../../embed.html?s=13522&amp;de=2023-01", self.rpm)
        self.assertIn("frame-src 'self'", self.rpm)
        self.assertIn('src="foto-brasilia.jpg"', self.rpm)
        self.assertTrue((DOCS / "noticias" / SLUG_RPM / "foto-brasilia.jpg").is_file())
        foto_url = f"https://observatoriodetaxas.tec.br/noticias/{SLUG_RPM}/foto-brasilia.jpg"
        self.assertIn(f'<meta property="og:image" content="{foto_url}"/>', self.rpm)
        self.assertIn('<meta property="og:image:width" content="1200"/>', self.rpm)
        self.assertIn('<meta property="og:image:height" content="675"/>', self.rpm)
        self.assertIn(f'"image": [{{"@type": "ImageObject", "url": "{foto_url}", "width": 1200, "height": 675}}]', self.rpm)
        for href in ("../../indicadores/ipca-12-meses/", "../../indicadores/ipca/",
                     "../../indicadores/meta-selic/", "../../copom/", "../../focus/",
                     "../focus-ipca-2026-5-20-por-cento/",
                     "../escala-5x2-42-horas-valor-da-hora/",
                     "../nova-cesta-ipca-2027-plano-de-saude-maior-peso/",
                     "../../reajuste/", "../../guias/reajuste-de-aluguel/"):
            self.assertIn(f'href="{href}"', self.rpm)
            alvo = (DOCS / "noticias" / SLUG_RPM / href).resolve()
            self.assertTrue((alvo / "index.html").is_file(), href)
        corpo = sem_blocos(self.rpm, "style", "script")
        texto = texto_de(corpo)
        self.assertNotIn("—", texto)
        self.assertNotRegex(texto.lower(), r"\bciclo\b")

    def test_paf_com_foto_embed_e_conta_aberta(self):
        for trecho in (
            "Situação em 18 de dezembro de 2026",
            "Plano Anual de Financiamento (PAF)",
            "Daniel Cardoso Leal",
            "não é o resultado de 2026",
            "10,9 e 11,5 trilhões de reais",
            "9,896 trilhões",
            "10,1 por cento a mais",
            "16,2 por cento a mais",
            "9,5 trilhões de reais, em nível recorde",
            "2,171 trilhões de reais",
            "2,047 trilhões de reais",
            "27,6 bilhões de reais",
            "131,3 bilhões de reais",
            "1,217 trilhão de reais e cobre 6,6 meses",
            "47 e 51 por cento do estoque",
            "51,3 por cento",
            "51,9 por cento",
            "35 por cento em prefixados, 35 por cento",
            "23 por cento em Selic e 7 por cento em câmbio",
            "56,7 por cento são",
            "1,161 trilhão de reais",
            "5,077 trilhões de reais atrelados à taxa",
            "50,8 bilhões de reais em juros",
            "1.375 reais brutos em um ano",
            "13,75 por cento ao ano, decidida pelo Copom",
            "13,65 por cento ao ano",
            "entre 15 e 19 por cento do estoque",
            "20,1 por cento",
            "3,7 e 4,1 anos",
            "LTN de 72 meses",
            "nove prazos, de 3 a",
            "não coleta o estoque da dívida pública federal",
            "83,28 por cento do PIB em outubro de 2026",
            "não é recomendação de investimento",
            "Fontes consultadas",
            "gov.br",
            "reuters.com",
            "economia.uol.com.br",
            "série 13762",
            "Geraldo Magela, da Agência Senado, via Wikimedia Commons",
            "Creative Commons Atribuição 2.0",
            "A imagem foi recortada para o formato da página",
        ):
            self.assertIn(trecho, self.paf)
        self.assertIn("../../embed.html?s=432&amp;de=2023-01", self.paf)
        self.assertIn("frame-src 'self'", self.paf)
        self.assertIn('src="foto-esplanada.jpg"', self.paf)
        self.assertTrue((DOCS / "noticias" / SLUG_PAF / "foto-esplanada.jpg").is_file())
        foto_url = f"https://observatoriodetaxas.tec.br/noticias/{SLUG_PAF}/foto-esplanada.jpg"
        self.assertIn(f'<meta property="og:image" content="{foto_url}"/>', self.paf)
        self.assertIn('<meta property="og:image:width" content="1200"/>', self.paf)
        self.assertIn('<meta property="og:image:height" content="675"/>', self.paf)
        self.assertIn(f'"image": [{{"@type": "ImageObject", "url": "{foto_url}", "width": 1200, "height": 675}}]', self.paf)
        for href in ("../../indicadores/meta-selic/", "../../indicadores/divida-bruta/",
                     "../../tesouro-direto/",
                     "../rpm-dezembro-2026-ipca-acima-do-teto-em-2027/",
                     "../../focus/", "../../copom/", "../../retransmissora.html"):
            self.assertIn(f'href="{href}"', self.paf)
            alvo = (DOCS / "noticias" / SLUG_PAF / href).resolve()
            if href.endswith(".html"):
                self.assertTrue(alvo.is_file(), href)
            else:
                self.assertTrue((alvo / "index.html").is_file(), href)
        corpo = sem_blocos(self.paf, "style", "script")
        texto = texto_de(corpo)
        self.assertNotIn("—", texto)
        self.assertNotRegex(texto.lower(), r"\bciclo\b")

    def test_ouvir_no_paf_com_player_duracao_e_arquivo(self):
        self.assertIn('class="ouvir"', self.paf)
        self.assertIn("Ouvir esta notícia", self.paf)
        # Player no padrão AudioPlayer do Refy: o <audio> não tem
        # controles nativos; quem dirige a reprodução é o ouvir.js.
        self.assertIn('<audio preload="none" src="audio.mp3"', self.paf)
        self.assertNotIn("<audio controls", self.paf)
        self.assertIn(f'data-ouvir="{SLUG_PAF}"', self.paf)
        self.assertIn("11 min 37 s", self.paf)
        # Capa da matéria (o artwork da família) à esquerda do título,
        # no recorte quadrado do player; alt vazio porque a mesma foto
        # aparece no corpo com o alt completo e o crédito.
        self.assertIn(
            '<img class="ouvir-capa" src="foto-esplanada.jpg" alt="" '
            'width="56" height="56" loading="lazy">', self.paf)
        # Descrição da família: o que a narração é e a duração por
        # extenso, sob o título.
        self.assertIn(
            '<span class="ouvir-descricao">Narração por voz '
            'sintetizada · 11 min 37 s</span>', self.paf)
        # Controles do padrão: voltar e avançar 15 segundos, tocar e
        # pausar, e a linha do tempo com o total conhecido antes de
        # carregar (697 segundos do audio_segundos, "11:37").
        self.assertIn(
            '<button type="button" class="ouvir-botao" '
            'data-player-voltar aria-label="Voltar 15 segundos">',
            self.paf)
        self.assertIn(
            '<button type="button" class="ouvir-botao ouvir-play" '
            'data-player-play aria-label="Ouvir a narração" '
            'aria-pressed="false">', self.paf)
        self.assertIn(
            '<button type="button" class="ouvir-botao" '
            'data-player-avancar aria-label="Avançar 15 segundos">',
            self.paf)
        self.assertIn(
            '<input type="range" class="ouvir-linha" data-player-linha '
            'min="0" max="697" step="1" value="0" '
            'aria-label="Linha do tempo da narração" '
            'aria-valuetext="0:00 de 11:37">', self.paf)
        self.assertIn(
            '<span class="ouvir-tempo" data-player-decorrido '
            'aria-hidden="true">0:00</span>', self.paf)
        self.assertIn(
            '<span class="ouvir-tempo" data-player-total '
            'aria-hidden="true">11:37</span>', self.paf)
        # Símbolo universal de acessibilidade ao lado do título, para
        # deixar claro que a narração é recurso de acessibilidade com
        # voz sintetizada, e não a voz do autor da foto. Ícone
        # decorativo para tecnologia assistiva (aria-hidden), com o
        # significado no span visualmente oculto e o <title> como dica.
        self.assertIn(
            '<svg class="ouvir-icone" width="19" height="19" '
            'viewBox="0 0 24 24" title="Recurso de acessibilidade" '
            'aria-hidden="true" focusable="false">', self.paf)
        # Sem elemento <title> dentro do SVG: a auditoria de SEO
        # concatena o texto de todo <title> ao título da página.
        inicio = self.paf.index('class="ouvir"')
        secao = self.paf[inicio:self.paf.index("</section>", inicio)]
        self.assertNotIn("<title>", secao)
        self.assertIn(
            '<span class="ouvir-oculto">Recurso de acessibilidade, '
            'narração por voz sintetizada</span>', self.paf)
        capa = DOCS / "noticias" / SLUG_PAF / "foto-esplanada.jpg"
        self.assertTrue(capa.is_file())
        self.assertIn("data-ouvir-taxa", self.paf)
        self.assertNotIn("<select", self.paf)
        self.assertNotIn("data-ouvir-velocidade", self.paf)
        # Pílula única com a taxa atual, no canto da linha do player.
        self.assertIn(
            '<button type="button" class="velocidade-botao" '
            'data-ouvir-botao aria-haspopup="listbox" '
            'aria-expanded="false" '
            'aria-label="Velocidade da narração: 1×">1×</button>', self.paf)
        self.assertIn(
            '<div class="velocidade-menu" role="listbox" '
            'aria-label="Velocidade da narração" hidden>', self.paf)
        for valor, rotulo in (("0.5", "0,5×"), ("0.75", "0,75×"),
                              ("1", "1×"), ("1.25", "1,25×"),
                              ("1.5", "1,5×"), ("1.75", "1,75×"),
                              ("2", "2×")):
            self.assertIn(f'data-ouvir-taxa="{valor}"', self.paf)
            self.assertIn(f'>{rotulo}</button>', self.paf)
        self.assertIn(
            '<button type="button" role="option" data-ouvir-taxa="1" '
            'aria-selected="true">1×</button>', self.paf)
        # Guarda contra o layout antigo (PR #188): a fileira de pílulas
        # empilhadas em largura total não pode voltar ao cartão.
        inicio = self.paf.index('class="ouvir"')
        secao = self.paf[inicio:self.paf.index("</section>", inicio)]
        self.assertNotIn('class="pilulas"', secao)
        self.assertNotIn("velocidade-rotulo", secao)
        self.assertNotIn("ouvir-foto", secao)
        self.assertNotIn("ouvir-duracao", secao)
        # O aria-pressed que a guarda antiga proibia (era da fileira de
        # pílulas) agora é do botão de tocar e pausar do padrão
        # AudioPlayer, e só dele dentro da seção.
        self.assertEqual(secao.count("aria-pressed"), 1)
        self.assertIn('<script src="../../ouvir.js?v=6" defer></script>',
                      self.paf)
        self.assertIn('"@type": "AudioObject"', self.paf)
        self.assertIn('"duration": "PT11M37S"', self.paf)
        self.assertIn(
            f'"contentUrl": "https://observatoriodetaxas.tec.br/noticias/{SLUG_PAF}/audio.mp3"',
            self.paf)
        # No topo do artigo: depois do cabeçalho e antes do texto.
        self.assertLess(self.paf.index('class="ouvir"'),
                        self.paf.index('class="situacao"'))
        arquivo = DOCS / "noticias" / SLUG_PAF / "audio.mp3"
        self.assertTrue(arquivo.is_file())
        # MP3 de verdade (cabeçalho ID3 ou sincronismo de quadro) e com
        # tamanho de narração, não um arquivo vazio ou placeholder.
        with arquivo.open("rb") as fh:
            inicio = fh.read(3)
        self.assertTrue(inicio == b"ID3" or inicio[:2] == b"\xff\xfb")
        self.assertGreater(arquivo.stat().st_size, 1_000_000)

    def test_ouvir_so_aparece_em_quem_tem_audio(self):
        for artigo in build_noticias.ARTIGOS:
            html = self.saida[f"noticias/{artigo['slug']}/index.html"]
            if artigo.get("audio"):
                self.assertIn('class="ouvir"', html, artigo["slug"])
                self.assertIn('class="ouvir-capa"', html, artigo["slug"])
                self.assertIn('class="ouvir-icone"', html, artigo["slug"])
                self.assertIn('class="ouvir-oculto"', html, artigo["slug"])
                self.assertIn("data-player-play", html, artigo["slug"])
                self.assertIn("data-player-linha", html, artigo["slug"])
                self.assertIn("data-player-voltar", html, artigo["slug"])
                self.assertIn("data-player-avancar", html, artigo["slug"])
                self.assertIn("data-ouvir-taxa", html, artigo["slug"])
                self.assertIn('class="velocidade-menu"', html, artigo["slug"])
                self.assertNotIn("data-ouvir-velocidade", html,
                                 artigo["slug"])
                self.assertNotIn("<audio controls", html, artigo["slug"])
                self.assertIn(f'src="{artigo["audio"]}"', html, artigo["slug"])
                self.assertIn('<script src="../../ouvir.js?v=6" defer></script>',
                              html, artigo["slug"])
                self.assertTrue(
                    (DOCS / "noticias" / artigo["slug"] / artigo["audio"]).is_file(),
                    artigo["slug"])
                self.assertGreater(artigo.get("audio_segundos") or 0, 0,
                                   artigo["slug"])
            else:
                self.assertNotIn('class="ouvir"', html, artigo["slug"])
                self.assertNotIn("ouvir.js", html, artigo["slug"])
                self.assertNotIn("AudioObject", html, artigo["slug"])

    def test_ouvir_js_conta_primeiro_play_sem_bloquear(self):
        js = (DOCS / "ouvir.js").read_text(encoding="utf-8")
        self.assertIn("https://reacoes.observatoriodetaxas.tec.br/audio", js)
        self.assertIn('"X-Ouvir": "1"', js)
        self.assertIn('addEventListener("play"', js)
        self.assertIn("keepalive: true", js)
        self.assertIn(".catch(", js)

    def test_ouvir_js_liga_menu_de_velocidade_ao_playback_rate(self):
        js = (DOCS / "ouvir.js").read_text(encoding="utf-8")
        self.assertIn('querySelector(".velocidade-botao")', js)
        self.assertIn('querySelector(".velocidade-menu")', js)
        self.assertIn('menu.querySelectorAll("button[data-ouvir-taxa]")', js)
        self.assertIn('addEventListener("click"', js)
        self.assertIn("audio.playbackRate = taxa", js)
        self.assertNotIn("data-ouvir-velocidade", js)
        # Abrir e fechar o menu: a pílula alterna (aria-expanded), tocar
        # fora do cartão fecha e Escape fecha.
        self.assertIn("menu.hidden = false", js)
        self.assertIn("menu.hidden = true", js)
        self.assertIn('botao.setAttribute("aria-expanded", "true")', js)
        self.assertIn('botao.setAttribute("aria-expanded", "false")', js)
        self.assertIn('document.addEventListener("click"', js)
        self.assertIn("cartao.contains(evento.target)", js)
        self.assertIn('evento.key === "Escape"', js)
        # Escolher troca a seleção, o rótulo da pílula e aplica a taxa.
        self.assertIn('outra.setAttribute("aria-selected"', js)
        self.assertIn("botao.textContent = opcao.textContent", js)
        # A taxa é reaplicada quando a reprodução começa: sem isso o
        # Safari do iPhone, que cria o motor de mídia na hora do play e
        # começa em 1x, descarta a velocidade escolhida antes do play.
        self.assertIn('addEventListener("playing", aplicarTaxa)', js)
        self.assertIn('addEventListener("loadedmetadata", aplicarTaxa)', js)
        self.assertIn("audio.defaultPlaybackRate = taxa", js)

    def test_ouvir_velocidade_css_compacto_e_dourado(self):
        css = build_noticias.NOTICIA_CSS
        # A pílula declara width:auto e margin:0: sem isso a regra
        # genérica de button da base das páginas (width:100% e
        # margin-top:14px) vaza para o controle e empilha os botões em
        # largura total, como no print reprovado depois do PR #188.
        self.assertIn(
            ".noticia .ouvir .velocidade-botao{width:auto;margin:0;", css)
        self.assertIn(
            ".noticia .ouvir .velocidade-menu{position:absolute;", css)
        self.assertIn(
            ".noticia .ouvir .velocidade-menu[hidden]{display:none}", css)
        # Destaque em dourado próprio do componente: o --carimbo das
        # páginas é reapontado pelo tema Vidro (docs/tema.css) para o
        # azul de destaque, então var(--carimbo) pintaria de azul.
        self.assertIn("--ouvir-ouro:#D9B54A", css)
        self.assertIn(
            'button[aria-selected="true"]{background:'
            'color-mix(in srgb,var(--ouvir-ouro) 22%,transparent)', css)
        # A fileira de pílulas antiga não pode voltar.
        self.assertNotIn(".ouvir-velocidade .pilulas{", css)
        self.assertNotIn(".velocidade-rotulo{", css)
        # Capa da matéria: caixa quadrada fixa, com altura máxima
        # declarada e recorte por object-fit, sem esticar.
        self.assertIn(
            ".noticia .ouvir .ouvir-capa{width:56px;height:56px;", css)
        self.assertIn("max-height:56px", css)
        self.assertIn("border-radius:10px;object-fit:cover", css)
        # Ícone de acessibilidade: pequeno, no azul do símbolo, com
        # token próprio do componente (o tema Vidro reaponta tokens
        # genéricos) e variante clara no tema escuro. O span oculto
        # usa o padrão visualmente oculto, sem ocupar layout.
        self.assertIn(
            ".noticia .ouvir .ouvir-icone{width:19px;height:19px;", css)
        self.assertIn("fill:var(--ouvir-azul)", css)
        self.assertIn("--ouvir-azul:#0058B8", css)
        self.assertIn("--ouvir-azul:#7db8ff", css)
        self.assertIn(
            ".noticia .ouvir .ouvir-oculto{position:absolute;"
            "width:1px;height:1px;", css)

    @unittest.skipUnless(shutil.which("node"),
                         "node não disponível para a bancada do player")
    def test_ouvir_js_velocidade_sobrevive_ao_comeco_da_reproducao(self):
        # Bancada executável (tests/ouvir_harness.js): monta o cartão
        # com a pílula e o menu suspenso, carrega o docs/ouvir.js de
        # verdade, abre o menu, escolhe 1,5× e 2×, confere abrir e
        # fechar (pílula, toque fora e Escape) e simula o começo da
        # reprodução como no Safari do iPhone (o motor de mídia volta
        # a 1x no play). A taxa escolhida tem que continuar valendo no
        # elemento de áudio.
        # No código do PR #187 (select que só aplicava no change) este
        # cenário falhava: a velocidade voltava a 1x no play.
        bancada = ROOT / "tests" / "ouvir_harness.js"
        resultado = subprocess.run(
            ["node", str(bancada), str(DOCS / "ouvir.js")],
            capture_output=True, text=True, timeout=60)
        self.assertEqual(resultado.returncode, 0,
                         resultado.stdout + resultado.stderr)

    def test_compartilhar_em_todas_as_noticias(self):
        for artigo in build_noticias.ARTIGOS:
            html = self.saida[f"noticias/{artigo['slug']}/index.html"]
            url = f"https://observatoriodetaxas.tec.br/noticias/{artigo['slug']}/"
            # Topo e fim do texto.
            self.assertEqual(html.count('class="compartilhar"'), 2, artigo["slug"])
            self.assertIn('<script src="../../compartilhar.js" defer></script>', html)
            hrefs = re.findall(
                r'href="([^"]+)"[^>]*aria-label="Compartilhar no (WhatsApp|Facebook|X)"',
                html)
            por_rede = {}
            for href, rede in hrefs:
                por_rede.setdefault(rede, href.replace("&amp;", "&"))
            self.assertEqual(set(por_rede), {"WhatsApp", "Facebook", "X"})
            wa = urlparse(por_rede["WhatsApp"])
            self.assertEqual((wa.netloc, wa.path), ("wa.me", "/"))
            texto_wa = parse_qs(wa.query)["text"][0]
            self.assertIn(artigo["titulo"], texto_wa)
            self.assertIn("utm_source=whatsapp", texto_wa)
            self.assertIn("utm_campaign=compartilhar-noticia", texto_wa)
            fb = urlparse(por_rede["Facebook"])
            self.assertEqual(fb.netloc + fb.path, "www.facebook.com/sharer/sharer.php")
            alvo_fb = parse_qs(fb.query)["u"][0]
            self.assertTrue(alvo_fb.startswith(url + "?utm_source=facebook"))
            x = urlparse(por_rede["X"])
            self.assertEqual(x.netloc + x.path, "twitter.com/intent/tweet")
            qs_x = parse_qs(x.query)
            self.assertEqual(qs_x["text"][0], artigo["titulo"])
            self.assertTrue(qs_x["url"][0].startswith(url + "?utm_source=x"))
            # Instagram sem endereço web: botão nativo com fallback no JS.
            self.assertIn("data-compartilhar-nativo", html)
            self.assertIn("utm_source=instagram", html)
            self.assertIn("data-copiar-link", html)
            self.assertIn("utm_source=copiar-link", html)
            self.assertIn('aria-live="polite"', html)
            self.assertNotIn("instagram.com/sharer", html)
            # Linha compacta: ícone e nome da rede, sem o rótulo comprido.
            # O nome vai inteiro ("Instagram", não "Insta") porque o nome
            # acessível precisa conter o texto visível palavra por palavra
            # (WCAG 2.5.3; remedição do AccessMonitor de 19/12/2026).
            for rotulo in ("<span>WhatsApp</span>", "<span>Instagram</span>",
                           "<span>Facebook</span>", "<span>X</span>",
                           "<span>Copiar</span>"):
                self.assertEqual(html.count(rotulo), 2, rotulo)
            self.assertNotIn('<span class="rotulo">Compartilhar</span>', html)
            # 10 ícones de compartilhar (5 redes x 2 barras) + 1
            # símbolo de acessibilidade + 4 ícones dos controles do
            # player "Ouvir esta notícia" (tocar, pausar, voltar e
            # avançar) quando a notícia tem narração, todos
            # decorativos com o mesmo par de atributos. Sem narração,
            # são só os 10 do compartilhamento.
            esperado = 15 if artigo.get("audio") else 10
            self.assertEqual(html.count('aria-hidden="true" focusable="false"'),
                             esperado, artigo["slug"])
        css = build_noticias.NOTICIA_CSS
        # O botão genérico da base tem width:100% e margin-top; a pílula
        # precisa cancelar os dois para não virar bloco gigante no celular.
        self.assertIn("flex:0 0 auto", css)
        self.assertIn("width:auto;min-width:44px;min-height:44px;margin:0", css)
        self.assertIn("padding:.35rem .55rem", css)
        self.assertIn("font-size:.78rem", css)
        self.assertIn("@media (max-width:420px)", css)
        self.assertIn("font-size:.72rem", css)
        js = (DOCS / "compartilhar.js").read_text(encoding="utf-8")
        self.assertIn("navigator.share", js)
        self.assertIn("navigator.clipboard.writeText", js)
        self.assertIn("Link copiado. Cole no Instagram", js)
        self.assertNotIn("http://", js)
        self.assertNotIn("https://", js)

    def test_reacoes_em_todas_as_noticias(self):
        for artigo in build_noticias.ARTIGOS:
            html = self.saida[f"noticias/{artigo['slug']}/index.html"]
            self.assertEqual(html.count('class="reacoes"'), 1, artigo["slug"])
            self.assertIn(f'data-reacoes="{artigo["slug"]}"', html)
            for emoji, nome in build_noticias.REACOES:
                self.assertIn(f'data-emoji="{emoji}"', html)
                # O data-nome é a fonte do nome da reação para o
                # reacoes.js remontar o aria-label com a contagem.
                self.assertIn(f'data-nome="{nome}"', html)
                self.assertIn(f'aria-label="Reagir com {nome}"', html)
            self.assertIn('<script src="../../reacoes.js" defer></script>', html)
            self.assertIn("https://reacoes.observatoriodetaxas.tec.br", html)
        self.assertIn("min-width:48px;min-height:48px",
                      build_noticias.NOTICIA_CSS)
        js = (DOCS / "reacoes.js").read_text(encoding="utf-8")
        self.assertIn("localStorage", js)
        self.assertNotIn("document.cookie", js)
        # O nome acessível acompanha a contagem pintada na tela
        # (WCAG 2.5.3; remedição do AccessMonitor de 19/12/2026).
        self.assertIn('getAttribute("data-nome")', js)
        self.assertIn('" reação"', js)
        self.assertIn('" reações"', js)
        self.assertIn('setAttribute("aria-label", nome)', js)

    @unittest.skipUnless(shutil.which("node"),
                         "node não disponível para a bancada das reações")
    def test_reacoes_nome_acessivel_acompanha_a_contagem(self):
        # Bancada executável (tests/reacoes_harness.js): monta a
        # seção de reações, carrega o docs/reacoes.js de verdade com
        # contagens de mentira e confere os nomes depois da pintura:
        # "Reagir com surpresa, 1 reação" com a contagem na tela, o
        # nome puro sem contagem, e a ida e volta de reagir e retirar.
        # No script anterior à correção, o nome ficava sem o número e
        # a bancada falhava nos cenários de nome.
        bancada = ROOT / "tests" / "reacoes_harness.js"
        resultado = subprocess.run(
            ["node", str(bancada), str(DOCS / "reacoes.js")],
            capture_output=True, text=True, timeout=60)
        self.assertEqual(resultado.returncode, 0,
                         resultado.stdout + resultado.stderr)

    def test_cuba_fato_atribuido_dois_canais_e_frase_honesta(self):
        for trecho in (
            "Situação em 28 de dezembro de 2026, no fechamento",
            "bombardearam uma instalação militar e um estaleiro naval no\nporto de Havana",
            "programa ofensivo\ncubano de drones e mísseis",
            "caças F-35 executaram os ataques",
            "32 bombas guiadas de precisão",
            "uma pessoa ficou ferida",
            "ato de agressão injustificado",
            "O Itamaraty também condenou o ataque",
            "0,19 por cento, a 90,97\ndólares o barril",
            "6,45 reais o\nlitro na média nacional",
            "4.289 postos",
            "5,6829 reais às 9h02",
            "5,6796 reais, alta de 0,57 por cento no dia",
            "5,6691 reais na venda",
            "5,6779 reais de 24 de dezembro",
            "5.669,10 reais",
            "5.677,90 reais",
            "8,80 reais a menos",
            "Texto atualizado em 28 de dezembro de 2026, no fechamento",
            "nenhuma série coletada pelo Observatório mostra\nefeito do ataque",
            "não é recomendação de investimento",
            "Fontes consultadas",
            "esta notícia não tem foto do evento",
            "ilustrada pela imagem gerada por inteligência artificial",
            "Ilustração: Observatório de Taxas, gerada por inteligência "
            "artificial (Muse Image, modelo de\ngeração de imagens da Meta)",
            "US strikes on Cuba: What we know so far",
        ):
            self.assertIn(trecho, self.cuba)
        # Voz neutra: as palavras fortes só aparecem atribuídas.
        texto = texto_de(sem_blocos(self.cuba, "style", "script"))
        self.assertNotIn("—", texto)
        self.assertNotRegex(texto.lower(), r"\bciclo\b")
        self.assertIn("porta-voz da chancelaria do Irã\nchamou a ação de crime", self.cuba)
        self.assertIn("chamou a ação de ato de agressão injustificado", self.cuba)
        self.assertEqual(texto.count("crime"), 1)
        # Embed da própria coleta (PTAX) e seção de combustíveis da casa.
        self.assertIn("../../embed.html?s=1&amp;de=2026-11", self.cuba)
        self.assertIn("frame-src 'self'", self.cuba)
        self.assertIn('href="../../combustiveis/"', self.cuba)
        self.assertIn('href="../../indicadores/dolar/"', self.cuba)
        # Sem foto do evento: a matéria é ilustrada pela imagem gerada por
        # IA, com figure e crédito junto, e o og:image é a ilustração.
        self.assertIn('class="foto"', self.cuba)
        self.assertIn('src="ilustracao-cuba.jpg"', self.cuba)
        self.assertIn("não uma foto do ataque", self.cuba)
        self.assertIn('<meta property="og:image" '
                      'content="https://observatoriodetaxas.tec.br/noticias/'
                      'ataque-dos-eua-a-cuba-dolar-e-combustiveis/'
                      'ilustracao-cuba.jpg"/>',
                      self.cuba)
        self.assertTrue(
            (DOCS / "noticias" / SLUG_CUBA / "ilustracao-cuba.jpg").is_file())
        # Narração presente e metadados do dia.
        self.assertIn('<audio preload="none" src="audio.mp3"', self.cuba)
        self.assertTrue((DOCS / "noticias" / SLUG_CUBA / "audio.mp3").is_file())
        self.assertIn('<meta property="article:published_time" content="2026-12-28"/>',
                      self.cuba)

    def test_credito_novembro_recorde_embed_e_narracao(self):
        for trecho in (
            "Situação em 28 de dezembro de 2026",
            "5,2 por cento",
            "6,3 por cento",
            "8,4 por cento",
            "50,4 por cento ao ano",
            "36,4 pontos percentuais",
            "452,4 por cento ao ano",
            "7,517 trilhões de reais",
            "Febraban",
            "7,7 por cento em 12 meses",
            "não um dado oficial",
            "50,1 por cento",
            "série 21082",
            "5,19 por cento",
            "Fontes consultadas",
            "não é recomendação de crédito",
        ):
            self.assertIn(trecho, self.credito)
        self.assertIn("../../embed.html?s=21082&amp;de=2024-01", self.credito)
        self.assertIn('href="../../indicadores/inadimplencia/"', self.credito)
        self.assertIn('href="../../taxas-de-juros/"', self.credito)
        self.assertIn('href="../../correcao/"', self.credito)
        self.assertIn('class="foto"', self.credito)
        self.assertIn('src="foto-cartao.jpg"', self.credito)
        self.assertIn("Nenad Stojković, via Wikimedia Commons", self.credito)
        self.assertIn("creativecommons.org/licenses/by/2.0", self.credito)
        self.assertNotIn("ilustracao-credito.svg", self.credito)
        # Narração presente, como nas demais notícias: a matéria saiu
        # sem áudio no PR #270 e a narração entrou na correção do mesmo
        # dia, com o player e o audio.mp3 na pasta da matéria.
        self.assertIn('<audio preload="none" src="audio.mp3"', self.credito)
        self.assertTrue(
            (DOCS / "noticias" / SLUG_CREDITO / "audio.mp3").is_file())
        self.assertTrue(
            (DOCS / "noticias" / SLUG_CREDITO / "foto-cartao.jpg").is_file())

    def test_divida_bruta_proj_embed_e_narracao(self):
        for trecho in (
            "Situação em 28 de dezembro de 2026",
            "92,1 por cento do PIB em 2031",
            "87,9 por cento em 2029",
            "83,8 por cento do PIB",
            "88,0 por cento do PIB",
            "aproximadamente 4,0 pontos percentuais do PIB, em média",
            "série 13762",
            "83,28 por cento",
            "78,16 por cento",
            "não é recomendação de investimento",
            "Fontes consultadas",
        ):
            self.assertIn(trecho, self.divida)
        self.assertIn("../../embed.html?s=13762&amp;de=2016-01", self.divida)
        self.assertIn('href="../../indicadores/divida-bruta/"', self.divida)
        self.assertIn('href="../../tesouro-direto/"', self.divida)
        self.assertIn('href="../paf-2027-divida-federal-11-5-trilhoes/"',
                      self.divida)
        self.assertIn('class="foto"', self.divida)
        self.assertIn('src="foto-brasilia-aerea.jpg"', self.divida)
        self.assertIn("Agência Brasil, via Wikimedia Commons", self.divida)
        self.assertIn("creativecommons.org/licenses/by/3.0/br", self.divida)
        self.assertNotIn("ilustracao-divida.svg", self.divida)
        self.assertIn('<audio preload="none" src="audio.mp3"',
                      self.divida)
        self.assertTrue(
            (DOCS / "noticias" / SLUG_DIVIDA / "audio.mp3").is_file())
        self.assertTrue(
            (DOCS / "noticias" / SLUG_DIVIDA / "foto-brasilia-aerea.jpg").is_file())


    def test_industria_confianca_estoques_embed_e_narracao(self):
        for trecho in (
            "Situação em 28 de dezembro de 2026",
            "91,1 pontos",
            "92,6 pontos",
            "89,7 pontos",
            "110,0 pontos",
            "95,2 pontos",
            "83,3 por cento",
            "média móvel trimestral estável em 91,2",
            "10 dos 19 segmentos",
            "Stéfano Pacini",
            "estoques indesejados disseminado entre os segmentos",
            "não coleta o Índice de Confiança da Indústria",
            "série 24364",
            "109,95",
            "0,97 por cento",
            "Fontes consultadas",
            "não é recomendação de crédito",
        ):
            self.assertIn(trecho, self.industria)
        self.assertIn("../../embed.html?s=24364&amp;de=2024-01", self.industria)
        self.assertIn('href="../../indicadores/ibc-br-ajustado/"', self.industria)
        self.assertIn('href="../../taxas-de-juros/"', self.industria)
        self.assertIn('href="../../emprestimos-e-financiamentos/"', self.industria)
        self.assertIn('class="foto"', self.industria)
        self.assertIn('src="foto-fabrica.jpg"', self.industria)
        self.assertIn("Paulo RS Menezes, via Wikimedia Commons", self.industria)
        self.assertIn("creativecommons.org/licenses/by-sa/3.0/br", self.industria)
        self.assertNotIn("ilustracao-estoques.svg", self.industria)
        self.assertIn('<audio preload="none" src="audio.mp3"', self.industria)
        self.assertTrue(
            (DOCS / "noticias" / SLUG_INDUSTRIA / "audio.mp3").is_file())
        self.assertTrue(
            (DOCS / "noticias" / SLUG_INDUSTRIA / "foto-fabrica.jpg").is_file())

    def test_dataset_notebooks_analise_graficos_e_narracao(self):
        # Artigo de análise de 29/12/2026, por pedido direto: formato de
        # artigo, sem caixa de situação, reunindo os achados dos nove
        # notebooks públicos do dataset no Kaggle, com os gráficos das
        # saídas dos notebooks e a narração no padrão da casa.
        for trecho in (
            "nove análises em notebooks",
            "estourou o teto em 5 dos 11 anos completos",
            "4,82 por cento",
            "compram hoje 52 reais e 49 centavos",
            "90,51 por cento",
            "ganho real foi de 9,3 por cento",
            "299 dólares em 2015 e",
            "vale 285 dólares em 2026",
            "de 155,2 por cento ao ano",
            "mediana é de 500,8 por cento ao ano",
            "31.511 reais e 42",
            "20.929 reais e 29 centavos",
            "1 real e 68 centavos por litro em julho de",
            "6 reais e 47 centavos em novembro de 2026",
            "4.289 postos pesquisados",
            "correlação entre os níveis das duas séries é de 0,81",
            "menos 0,09",
            "3.318 reais e 77 centavos pelo IGP-M",
            "2.907 reais e 50 centavos pelo",
            "411 reais e 27 centavos por mês",
            "57,16 por cento do PIB em janeiro de",
            "83,28 por cento em outubro de 2026",
            "87,66 por cento",
            "Como reproduzir cada conta",
            "não é recomendação de investimento nem de crédito",
            "Fontes consultadas",
        ):
            self.assertIn(trecho, self.dataset)
        # Artigo, não notícia: nada de caixa de situação de fechamento.
        self.assertNotIn('class="situacao"', self.dataset)
        # Os nove notebooks referenciados com o endereço público exato.
        for endereco in (
            "https://www.kaggle.com/code/iosbilario/em-quantos-anos-o-ipca-estourou-o-teto-da-meta-de",
            "https://www.kaggle.com/code/iosbilario/quanto-r-100-de-2015-compram-hoje",
            "https://www.kaggle.com/code/iosbilario/o-mapa-dos-juros-cheque-especial-e-rotativo-por-b",
            "https://www.kaggle.com/code/iosbilario/r-10-mil-desde-2015-selic-cdi-ou-poupan-a",
            "https://www.kaggle.com/code/iosbilario/gasolina-por-estado-a-hist-ria-desde-2001",
            "https://www.kaggle.com/code/iosbilario/aluguel-de-r-2-000-em-2020-pelo-igp-m-e-pelo-ipca",
            "https://www.kaggle.com/code/iosbilario/sal-rio-m-nimo-em-d-lares-e-em-poder-de-compra",
            "https://www.kaggle.com/code/iosbilario/d-lar-e-gasolina-andam-juntos",
            "https://www.kaggle.com/code/iosbilario/o-custo-da-d-vida-d-vida-bruta-contra-selic",
            "https://www.kaggle.com/datasets/iosbilario/observatorio-de-taxas",
            "https://huggingface.co/datasets/iosbilario/observatorio-de-taxas",
        ):
            self.assertIn(endereco, self.dataset)
        # Capa (foto editorial, correção de 29/12/2026) e os 14 gráficos
        # dos notebooks, todos na pasta do artigo.
        graficos = (
            "foto-servidores.jpg", "graf-ipca-teto.jpg", "graf-ipca-12-meses.jpg",
            "graf-poder-de-compra.jpg", "graf-salario-real.jpg",
            "graf-salario-dolar.jpg", "graf-cheque-especial.jpg",
            "graf-rotativo.jpg", "graf-dez-mil.jpg",
            "graf-gasolina-historia.jpg", "graf-gasolina-estados.jpg",
            "graf-dolar-gasolina-niveis.jpg",
            "graf-dolar-gasolina-variacoes.jpg", "graf-aluguel.jpg",
            "graf-divida-selic.jpg",
        )
        for nome in graficos:
            self.assertIn(f'src="{nome}"', self.dataset)
            self.assertTrue(
                (DOCS / "noticias" / SLUG_DATASET / nome).is_file(), nome)
        self.assertEqual(self.dataset.count('class="foto"'), len(graficos))
        for href in (
            "../../dados/",
            "../../taxas-de-juros/",
            "../../comparador-renda-fixa/",
            "../../combustiveis/",
            "../../reajuste/",
            "../../guias/reajuste-de-aluguel/",
            "../../indicadores/salario-minimo/",
            "../../indicadores/dolar/",
            "../../indicadores/divida-bruta/",
            "../../api/",
            "../divida-bruta-pico-92-1-por-cento-2031-tesouro/",
        ):
            self.assertIn(f'href="{href}"', self.dataset)
        self.assertIn('<audio preload="none" src="audio.mp3"',
                      self.dataset)
        self.assertTrue(
            (DOCS / "noticias" / SLUG_DATASET / "audio.mp3").is_file())

    def test_igpm_dezembro_fecha_ano_embed_e_narracao(self):
        for trecho in (
            "Situação em 29 de dezembro de 2026",
            "0,43 por cento no mês e de 6,73 por cento no acumulado de 2026",
            "1,24 por cento de novembro",
            "queda de 1,05 por cento",
            "0,37 por cento em dezembro",
            "7,23 por cento no ano",
            "matérias-primas brutas caíram 0,94 por cento",
            "0,74 por cento em dezembro",
            "4,89 por cento no ano",
            "0,22 por cento em dezembro",
            "6,78 por cento no ano",
            "André Braz",
            "série 189",
            "6,7322 por cento",
            "dezembro já entrou com os mesmos 0,43 por",
            "2.134,60 reais",
            "2.096,40 reais",
            "38,20 reais por mês",
            "4,82 por cento",
            "série 13522",
            "Fontes consultadas",
            "não é recomendação financeira nem orientação jurídica",
        ):
            self.assertIn(trecho, self.igpm)
        self.assertIn("../../embed.html?s=189&amp;de=2023-01", self.igpm)
        self.assertIn('href="../../indicadores/igp-m/"', self.igpm)
        self.assertIn('href="../../reajuste/"', self.igpm)
        self.assertIn('class="foto"', self.igpm)
        self.assertIn('src="foto-temperos.jpg"', self.igpm)
        self.assertIn("Wilfredo Rodríguez, via Wikimedia Commons", self.igpm)
        self.assertIn("creativecommons.org/licenses/by-sa/4.0", self.igpm)
        self.assertNotIn("ilustracao-igpm.svg", self.igpm)
        self.assertIn('<audio preload="none" src="audio.mp3"', self.igpm)
        self.assertTrue(
            (DOCS / "noticias" / SLUG_IGPM / "audio.mp3").is_file())
        self.assertTrue(
            (DOCS / "noticias" / SLUG_IGPM / "foto-temperos.jpg").is_file())

    def test_icms_combustiveis_fevereiro_2027_embed_e_narracao(self):
        for trecho in (
            "Situação em 29 de dezembro de 2026",
            "1º de fevereiro de 2027",
            "Convênios ICMS nº 127 e nº 128",
            "Despacho\nnº 50",
            "de 1,57 para 1,64 real por litro",
            "de 1,17 para 1,30 real por litro",
            "de 1,47 para 1,54 real por quilo",
            "11,1 por cento",
            "19,11 para 20,02 reais",
            "Lei Complementar nº 192",
            "6,44 reais por litro de",
            "6,73 reais por litro de diesel e 116,00 reais",
            "1,09 por cento",
            "1,93 por cento",
            "0,78 por cento",
            "3,50\nreais",
            "6,50 reais a mais",
            "apuração do UOL",
            "sem decreto publicado até 29 de dezembro de 2026",
            "Fontes consultadas",
            "não é recomendação financeira",
        ):
            self.assertIn(trecho, self.icms)
        self.assertIn('href="../../combustiveis/"', self.icms)
        self.assertIn('href="../../combustiveis/sp/"', self.icms)
        self.assertIn('class="foto"', self.icms)
        self.assertIn('src="foto-bomba.jpg"', self.icms)
        self.assertIn("Harry Wood, via Wikimedia Commons", self.icms)
        self.assertIn("creativecommons.org/licenses/by-sa/2.0", self.icms)
        self.assertNotIn("ilustracao-icms.svg", self.icms)
        self.assertIn('<audio preload="none" src="audio.mp3"', self.icms)
        self.assertTrue(
            (DOCS / "noticias" / SLUG_ICMS / "audio.mp3").is_file())
        self.assertTrue(
            (DOCS / "noticias" / SLUG_ICMS / "foto-bomba.jpg").is_file())
    def test_tesouro_novembro_dois_criterios_embed_e_narracao(self):
        for trecho in (
            "Situação em 29 de dezembro de 2026",
            "9,061 bilhões de",
            "20,148 bilhões em novembro de 2025",
            "queda é de 55,0 por cento",
            "Prisma Fiscal",
            "11,9 bilhões de",
            "193,3 bilhões de reais",
            "10,5 por cento sobre novembro",
            "202,4 bilhões de reais",
            "3,2 por cento",
            "52,268 bilhões de reais",
            "47,042 bilhões de reais",
            "83,8 bilhões de reais",
            "43,9 por cento em",
            "23,8 bilhões de reais",
            "0,18 por cento do PIB",
            "critério da meta fiscal",
            "60,9 bilhões de reais",
            "superávit de 13,8 bilhões de reais",
            "34,3 bilhões de reais",
            "série 5793",
            "0,40 por cento do PIB",
            "0,43 por cento",
            "83,28 por",
            "92,1 por cento do PIB em 2031",
            "Daniel Leal",
            "77\nbilhões de reais",
            "Fontes consultadas",
            "não é recomendação financeira nem orientação jurídica",
        ):
            self.assertIn(trecho, self.tesouro)
        self.assertIn("../../embed.html?s=5793&amp;de=2016-01", self.tesouro)
        self.assertIn('href="../../indicadores/resultado-primario/"', self.tesouro)
        self.assertIn('href="../../indicadores/divida-bruta/"', self.tesouro)
        self.assertIn('href="../divida-bruta-pico-92-1-por-cento-2031-tesouro/"', self.tesouro)
        self.assertIn('class="foto"', self.tesouro)
        self.assertIn('src="foto-congresso.jpg"', self.tesouro)
        self.assertIn("Pedro França/Agência Senado, via Wikimedia Commons", self.tesouro)
        self.assertIn("creativecommons.org/licenses/by/2.0", self.tesouro)
        self.assertNotIn("ilustracao-tesouro.svg", self.tesouro)
        self.assertIn('<audio preload="none" src="audio.mp3"', self.tesouro)
        self.assertTrue(
            (DOCS / "noticias" / SLUG_TESOURO / "audio.mp3").is_file())
        self.assertTrue(
            (DOCS / "noticias" / SLUG_TESOURO / "foto-congresso.jpg").is_file())
    def test_pnad_novembro_menor_serie_embed_e_narracao(self):
        for trecho in (
            "Situação em 29 de dezembro de 2026",
            "caiu para 5,0 por cento, a menor",
            "5,3 por cento no trimestre encerrado em",
            "103,8 milhões de pessoas",
            "3.843 reais",
            "2,8 por cento em um ano, mais 103 reais",
            "394 bilhões de reais por mês",
            "12,7 por cento",
            "14,4 milhões",
            "37,4 por cento",
            "39,4 milhões",
            "William Kratochwill",
            "série 24369",
            "novembro já",
            "entrou com os mesmos 5,0 por cento divulgados pelo IBGE, sem divergência",
            "13,75 por cento ao ano",
            "série 432",
            "4,82 por cento",
            "série 13522",
            "2,2 vezes o salário mínimo de 2027, de 1.743 reais",
            "29 de janeiro de 2027",
            "Fontes consultadas",
            "não é recomendação financeira nem orientação jurídica",
        ):
            self.assertIn(trecho, self.pnad)
        self.assertIn("../../embed.html?s=24369&amp;de=2020-01", self.pnad)
        self.assertIn('href="../../indicadores/desemprego/"', self.pnad)
        self.assertIn('href="../../emprestimos-e-financiamentos/"', self.pnad)
        self.assertIn('class="foto"', self.pnad)
        self.assertIn('src="foto-trabalhador.jpg"', self.pnad)
        self.assertIn("Wilfredo Rodríguez, via Wikimedia Commons", self.pnad)
        self.assertIn("creativecommons.org/licenses/by-sa/4.0", self.pnad)
        self.assertNotIn("ilustracao-pnad.svg", self.pnad)
        self.assertIn('<audio preload="none" src="audio.mp3"', self.pnad)
        self.assertTrue(
            (DOCS / "noticias" / SLUG_PNAD / "audio.mp3").is_file())
        self.assertTrue(
            (DOCS / "noticias" / SLUG_PNAD / "foto-trabalhador.jpg").is_file())

    def test_focus_fim_de_ano_fecha_acima_do_teto_embed_e_narracao(self):
        for trecho in (
            "Situação em 29 de dezembro de 2026",
            "último\nBoletim Focus de 2026, com as estatísticas de 24 de dezembro",
            "5,21 por cento",
            "1,67 por cento",
            "5,38 por cento",
            "0,60 por cento",
            "12,75 por cento",
            "5,68 reais",
            "ExpectativasMercadoAnuais",
            "baseCalculo 0",
            "Não houve\ndivergência",
            "5,6797 reais",
            "6,77 por cento",
            "6,73 por cento",
            "6,99 por cento",
            "1,1275 dividido por 1,0538",
            "4,47 por cento",
            "0,71 por cento",
            "Fontes consultadas",
            "API Olinda",
            "não é recomendação de investimento",
            "foto-bcb.jpg",
            "Banco Central do Brasil, via Wikimedia Commons",
            "creativecommons.org/licenses/by/2.0",
        ):
            self.assertIn(trecho, self.focusfim)
        self.assertIn("../../embed.html?s=13522&amp;de=2023-01", self.focusfim)
        for href in ("../../focus/", "../../indicadores/ipca-12-meses/",
                     "../../copom/", "../../juro-real-hoje/",
                     "../../quanto-vale-o-dolar-hoje/", "../../reajuste/"):
            self.assertIn(f'href="{href}"', self.focusfim)
            alvo = (DOCS / "noticias" / SLUG_FOCUSFIM / href).resolve()
            self.assertTrue((alvo / "index.html").is_file(), href)
        self.assertIn('<audio preload="none" src="audio.mp3"', self.focusfim)
        self.assertTrue(
            (DOCS / "noticias" / SLUG_FOCUSFIM / "audio.mp3").is_file())
        self.assertTrue(
            (DOCS / "noticias" / SLUG_FOCUSFIM / "foto-bcb.jpg").is_file())
        corpo = sem_blocos(self.focusfim, "style", "script")
        texto = texto_de(corpo)
        self.assertNotIn("—", texto)
        self.assertNotRegex(texto.lower(), r"\bciclo\b")
    def test_pnad_novembro_menor_serie_embed_e_narracao(self):
        for trecho in (
            "Situação em 29 de dezembro de 2026",
            "caiu para 5,0 por cento, a menor",
            "5,3 por cento no trimestre encerrado em",
            "103,8 milhões de pessoas",
            "3.843 reais",
            "2,8 por cento em um ano, mais 103 reais",
            "394 bilhões de reais por mês",
            "12,7 por cento",
            "14,4 milhões",
            "37,4 por cento",
            "39,4 milhões",
            "William Kratochwill",
            "série 24369",
            "novembro já",
            "entrou com os mesmos 5,0 por cento divulgados pelo IBGE, sem divergência",
            "13,75 por cento ao ano",
            "série 432",
            "4,82 por cento",
            "série 13522",
            "2,2 vezes o salário mínimo de 2027, de 1.743 reais",
            "29 de janeiro de 2027",
            "Fontes consultadas",
            "não é recomendação financeira nem orientação jurídica",
        ):
            self.assertIn(trecho, self.pnad)
        self.assertIn("../../embed.html?s=24369&amp;de=2020-01", self.pnad)
        self.assertIn('href="../../indicadores/desemprego/"', self.pnad)
        self.assertIn('href="../../emprestimos-e-financiamentos/"', self.pnad)
        self.assertIn('class="foto"', self.pnad)
        self.assertIn('src="foto-trabalhador.jpg"', self.pnad)
        self.assertIn("Wilfredo Rodríguez, via Wikimedia Commons", self.pnad)
        self.assertIn("creativecommons.org/licenses/by-sa/4.0", self.pnad)
        self.assertNotIn("ilustracao-pnad.svg", self.pnad)
        self.assertIn('<audio preload="none" src="audio.mp3"', self.pnad)
        self.assertTrue(
            (DOCS / "noticias" / SLUG_PNAD / "audio.mp3").is_file())
        self.assertTrue(
            (DOCS / "noticias" / SLUG_PNAD / "foto-trabalhador.jpg").is_file())

    def test_rmd_novembro_juros_95_por_cento_embed_e_narracao(self):
        for trecho in (
            "Situação em 31 de dezembro de 2026",
            "9.673,78 bilhões de reais",
            "985,44 bilhões são juros apropriados",
            "94,9 por cento da alta",
            "53,25 bilhões",
            "87,88",
            "85,33 bilhões",
            "Os 95 por cento são a",
            "conta do ano, não a do mês",
            "51,69 por cento da dívida é de taxa flutuante",
            "4.995,99 bilhões",
            "13,75 por cento ao ano",
            "série 432",
            "50 bilhões de reais por ano",
            "12,87 por cento ao ano",
            "não coleta o estoque da DPF",
            "série 13762",
            "83,6 por cento do PIB",
            "1.958,82 bilhões de",
            "3,98 anos",
            "1.182,70 bilhões de reais",
            "5,80 meses de vencimentos",
            "9.700 a 10.300 bilhões de reais",
            "Tesouro Selic é credor deste estoque",
            "Fontes consultadas",
            "não é recomendação de investimento",
        ):
            self.assertIn(trecho, self.rmd)
        self.assertIn("../../embed.html?s=13762&amp;de=2020-01", self.rmd)
        self.assertIn('href="../../indicadores/divida-bruta/"', self.rmd)
        self.assertIn('href="../../indicadores/meta-selic/"', self.rmd)
        self.assertIn('href="../../tesouro-direto/"', self.rmd)
        self.assertIn('href="../divida-bruta-novembro-2026-83-6-por-cento/"',
                      self.rmd)
        self.assertIn('class="foto"', self.rmd)
        self.assertIn('src="foto-esplanada.jpg"', self.rmd)
        self.assertIn("Joehawkins, via Wikimedia Commons", self.rmd)
        self.assertIn("creativecommons.org/licenses/by-sa/4.0", self.rmd)
        self.assertIn('<audio preload="none" src="audio.mp3"', self.rmd)
        self.assertTrue(
            (DOCS / "noticias" / SLUG_RMD / "audio.mp3").is_file())
        self.assertTrue(
            (DOCS / "noticias" / SLUG_RMD / "foto-esplanada.jpg").is_file())
        corpo = sem_blocos(self.rmd, "style", "script")
        texto = texto_de(corpo)
        self.assertNotIn("—", texto)
        self.assertNotRegex(texto.lower(), r"\bciclo\b")


    def test_gasolina_janeiro_2027_desconto_menor_embed_e_narracao(self):
        for trecho in (
            "Situação em 31 de dezembro de 2026",
            "Decreto nº 13.226, de 30 de dezembro de",
            "0,8738",
            "17,81 reais por metro cúbico",
            "82,21 reais por metro cúbico",
            "100,02 reais de tributo federal por mil litros",
            "0,79 real por litro",
            "0,89 para 0,79 real por litro",
            "1,78 bilhão de reais",
            "Decreto nº 13.200, de 9 de dezembro de 2026",
            "Gasolina de aviação fora da regra",
            "Cide-Combustíveis segue zerada",
            "Etanol hidratado segue zerado",
            "Portaria MF nº 3.832",
            "2,12 reais por litro",
            "mistura E32",
            "0,068 real por litro de",
            "3,40 reais num tanque de 50 litros",
            "preço do posto é livre",
            "6,44 reais por litro de gasolina comum, 6,73 reais por litro de diesel e",
            "116,00 reais no botijão de 13 quilos",
            "4,38 reais por litro",
            "1º de fevereiro de 2027",
            "de 1,57 para 1,64 real por litro",
            "Fontes consultadas",
            "não é recomendação financeira",
        ):
            self.assertIn(trecho, self.gasolina)
        self.assertIn('href="../../combustiveis/"', self.gasolina)
        self.assertIn('href="../../combustiveis/indice/"', self.gasolina)
        self.assertIn('href="../icms-gasolina-diesel-glp-sobe-fevereiro-2027/"',
                      self.gasolina)
        self.assertIn('class="foto"', self.gasolina)
        self.assertIn('src="foto-posto.jpg"', self.gasolina)
        self.assertIn("Mariordo (Mario Roberto Duran Ortiz), via Wikimedia Commons",
                      self.gasolina)
        self.assertIn("creativecommons.org/licenses/by-sa/3.0", self.gasolina)
        self.assertIn('<audio preload="none" src="audio.mp3"', self.gasolina)
        self.assertTrue(
            (DOCS / "noticias" / SLUG_GASOLINA / "audio.mp3").is_file())
        self.assertTrue(
            (DOCS / "noticias" / SLUG_GASOLINA / "foto-posto.jpg").is_file())
        corpo = sem_blocos(self.gasolina, "style", "script")
        texto = texto_de(corpo)
        self.assertNotIn("—", texto)
        self.assertNotRegex(texto.lower(), r"\bciclo\b")

    def test_hub_mostra_miniatura_de_todas_as_materias(self):
        # Desde o lote de fotos de 21/12/2026 todas as matérias têm imagem
        # e todos os cartões do arquivo levam miniatura. A matéria do
        # ataque a Cuba, de 28/12/2026, saiu sem foto do evento (nenhuma
        # com licença livre e origem verificada) e fechou a conta no
        # mesmo dia com a ilustração gerada por IA. O comportamento de
        # cartão sem foto segue coberto pelo contrato da home em
        # test_home_sem_foto_na_mais_recente_volta_ao_formato_atual.
        # Desde a paginação de 30/12/2026 os cartões se espalham pelas
        # páginas do arquivo: a conta fecha na soma das páginas, e em
        # cada página o cartão usa o prefixo da profundidade dela.
        com_foto = [a for a in build_noticias.ARTIGOS if a.get("imagem")]
        self.assertEqual(len(com_foto), len(build_noticias.ARTIGOS))
        paginas = self.paginas_do_arquivo()
        tudo = "".join(paginas.values())
        self.assertEqual(tudo.count('class="com-foto"'), len(com_foto))
        self.assertEqual(tudo.count('class="miniatura"'), len(com_foto))
        for a in com_foto:
            numero = next(
                n for n, html in paginas.items()
                if f'href="{"" if n == 1 else "../../"}{a["slug"]}/"'
                in html)
            prefixo = "" if numero == 1 else "../../"
            self.assertIn(
                f'<a class="com-foto" href="{prefixo}{a["slug"]}/">'
                f'<img class="miniatura" src="{prefixo}{a["slug"]}/{a["imagem"]}"',
                paginas[numero])
            self.assertIn(f'alt="{a["imagem_alt"]}" loading="lazy" decoding="async"/>',
                          tudo)
            self.assertTrue(
                (DOCS / "noticias" / a["slug"] / a["imagem"]).is_file(), a["slug"])
        css = build_noticias.NOTICIA_CSS
        self.assertIn("grid-template-columns:112px minmax(0,1fr)", css)
        self.assertIn("aspect-ratio:16/9;object-fit:cover", css)
        self.assertIn("@media (max-width:560px)", css)
        self.assertIn("grid-template-columns:96px minmax(0,1fr)", css)
        # Altura travada: sem ela a miniatura esticava na altura do cartão.
        self.assertIn("width:112px;height:63px;max-height:63px", css)
        self.assertIn("width:96px;height:54px;max-height:54px", css)

    def test_home_destaque_vidro_e_seguintes_com_miniatura(self):
        import render_index
        bloco = render_index.bloco_noticias_home()
        recentes = build_noticias.ARTIGOS[:3]
        # A mais recente é a notícia da desoneração da gasolina de
        # janeiro de 2027 (31/12/2026), com a foto da bomba de posto
        # em São Paulo, então ela vira o destaque de vidro
        # sobre a foto. O formato sem imagem na mais recente segue
        # coberto por
        # test_home_sem_foto_na_mais_recente_volta_ao_formato_atual, e a
        # geometria do destaque segue conferida abaixo.
        self.assertEqual(recentes[0]["slug"], SLUG_GASOLINA)
        self.assertTrue(recentes[0].get("imagem"))
        self.assertTrue(bloco.startswith('<div class="noticias-home">'))
        self.assertIn(
            f'<a class="noticia-destaque" href="noticias/{SLUG_GASOLINA}/">',
            bloco)
        self.assertIn(
            '<img class="noticia-destaque-foto" '
            f'src="noticias/{SLUG_GASOLINA}/{recentes[0]["imagem"]}"', bloco)
        self.assertIn("Desoneração da gasolina é prorrogada até 31 de "
                      "janeiro de 2027 com desconto menor, de 0,79 real "
                      "por litro, e parte do PIS e da Cofins volta a ser "
                      "cobrada", bloco)
        self.assertIn(f'Foto de {recentes[0]["imagem_credito"]}', bloco)
        self.assertNotIn("Ilustração de Banco Central do Brasil", bloco)
        # As seguintes com foto seguem nos cartões com miniatura discreta.
        seguintes = recentes[1:]
        com_foto = [a for a in seguintes if a.get("imagem")]
        self.assertEqual(len(com_foto), 2)
        self.assertEqual(bloco.count("noticia-com-foto"), len(com_foto))
        self.assertEqual(bloco.count('class="miniatura"'), len(com_foto))
        for a in com_foto:
            self.assertIn(f'src="noticias/{a["slug"]}/{a["imagem"]}"', bloco)
        self.assertIn("Dívida pública federal chega a 9,674 trilhões "
                      "de reais em novembro, e os juros apropriados "
                      "explicam 95 por cento da alta acumulada no ano", bloco)
        home = (DOCS / "index.html").read_text(encoding="utf-8")
        self.assertIn("a.guia-card.noticia-com-foto{display:grid;"
                      "grid-template-columns:88px minmax(0,1fr)", home)
        self.assertIn("width:88px;height:50px;max-height:50px", home)
        self.assertIn("width:96px;height:54px;max-height:54px", home)
        # Geometria do destaque: foto cobre, vidro com margem e teto de
        # largura, celular e paisagem com medidas próprias.
        self.assertIn("a.noticia-destaque{position:relative;display:flex;"
                      "align-items:flex-end;min-height:26.25rem;overflow:hidden", home)
        self.assertIn(".noticia-destaque-foto{position:absolute;inset:0", home)
        self.assertIn("object-fit:cover", home)
        self.assertIn("width:calc(100% - 2.75rem);max-width:40rem;margin:1.375rem", home)
        self.assertIn("@media(max-width:560px){a.noticia-destaque{min-height:24rem", home)
        self.assertIn("width:calc(100% - 1.75rem);margin:.875rem;padding:1.25rem", home)
        self.assertIn("@media(max-height:500px) and (orientation:landscape)", home)
        self.assertIn("prefers-reduced-transparency:reduce", home)

    def test_home_destaque_contraste_sobre_foto_clara_e_escura(self):
        def luminancia(rgb):
            def canal(c):
                c /= 255
                return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
            r, g, b = (canal(c) for c in rgb)
            return 0.2126 * r + 0.7152 * g + 0.0722 * b

        def contraste(a, b):
            maior, menor = sorted((luminancia(a), luminancia(b)), reverse=True)
            return (maior + 0.05) / (menor + 0.05)

        def compor(frente, alfa, fundo):
            return tuple(frente[i] * alfa + fundo[i] * (1 - alfa) for i in range(3))

        home = (DOCS / "index.html").read_text(encoding="utf-8")
        self.assertIn("background:rgba(14,18,16,.78)", home)
        for foto in ((255, 255, 255), (0, 0, 0)):
            vidro = compor((14, 18, 16), 0.78, foto)
            self.assertGreaterEqual(contraste((245, 245, 247), vidro), 4.5)
            resumo = compor((245, 245, 247), 0.9, vidro)
            self.assertGreaterEqual(contraste(resumo, vidro), 4.5)
            self.assertGreaterEqual(contraste((217, 181, 74), vidro), 4.5)
            credito = compor((245, 245, 247), 0.82, vidro)
            self.assertGreaterEqual(contraste(credito, vidro), 4.5)

    def test_home_sem_foto_na_mais_recente_volta_ao_formato_atual(self):
        import render_index
        originais = build_noticias.ARTIGOS
        sem_foto = dict(originais[0])
        for campo in ("imagem", "imagem_alt", "imagem_credito",
                      "imagem_largura", "imagem_altura"):
            sem_foto.pop(campo, None)
        try:
            build_noticias.ARTIGOS = [sem_foto] + originais[1:]
            bloco = render_index.bloco_noticias_home()
        finally:
            build_noticias.ARTIGOS = originais
        self.assertNotIn("noticia-destaque", bloco)
        self.assertTrue(bloco.startswith('<div class="guias-grade">'))
        self.assertIn(
            f'<a class="guia-card" href="noticias/{sem_foto["slug"]}/">', bloco)

    def test_menu_troca_embeds_por_noticias_e_rodape_mantem_embeds(self):
        nav = (ROOT / "partials" / "nav.html").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(r'<a href="\{\{P\}\}[^"]*" data-nav=', nav)), 6)
        self.assertIn('<a href="{{P}}noticias/" data-nav="noticias">Notícias</a>', nav)
        self.assertNotIn('data-nav="embeds"', nav)
        rodape = (ROOT / "partials" / "rodape.html").read_text(encoding="utf-8")
        self.assertIn('<a href="{{P}}retransmissora.html">Embeds</a>', rodape)
        self.assertIn('<a href="{{P}}noticias/">Notícias</a>', rodape)

    def test_render_index_regenera_noticias_antes_do_sitemap(self):
        render = (ROOT / "scripts" / "render_index.py").read_text(encoding="utf-8")
        self.assertIn("import build_noticias", render)
        self.assertLess(render.index("build_noticias.main()"), render.index("n = rebuild_sitemap()"))

    def test_noticias_publicadas_estao_no_sitemap(self):
        sitemap = (DOCS / "sitemap.xml").read_text(encoding="utf-8")
        self.assertIn("<loc>https://observatoriodetaxas.tec.br/noticias/</loc>", sitemap)
        self.assertIn(f"<loc>{URL}</loc>", sitemap)


if __name__ == "__main__":
    unittest.main()
