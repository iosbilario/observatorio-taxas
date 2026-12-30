"""Guias em /guias/: páginas geradas, ligadas ao sitemap e sem lacunas no texto.

    python -m unittest tests.test_guias -v
"""

from __future__ import annotations

import re
import sys
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_guias  # noqa: E402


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

SLUGS = ("reajuste-de-aluguel", "ipca-igpm-inpc-igpdi", "como-calcular-acumulado",
         "correcao-monetaria", "selic", "dolar-ptax")


class Guias(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.saida = build_guias.gerar()

    def test_gera_hub_e_seis_guias(self):
        esperado = {"guias/index.html"} | {f"guias/{s}/index.html" for s in SLUGS}
        self.assertEqual(set(self.saida), esperado)

    def test_hub_lista_todos_os_guias(self):
        hub = self.saida["guias/index.html"]
        for s in SLUGS:
            self.assertIn(f'href="{s}/"', hub)

    def test_cada_guia_tem_titulo_faq_e_canonical(self):
        for s in SLUGS:
            html = self.saida[f"guias/{s}/index.html"]
            self.assertIn(f'<link rel="canonical" href="https://observatoriodetaxas.tec.br/guias/{s}/"/>', html)
            self.assertEqual(html.count("<h1>"), 1, s)
            self.assertIn('"@type": "FAQPage"', html)
            self.assertIn("Perguntas e respostas", html)

    def test_texto_sem_valor_faltando(self):
        for rel, html in self.saida.items():
            texto = texto_de(html)
            self.assertNotIn("None", texto, rel)
            self.assertNotIn("nan%", texto, rel)
            self.assertNotIn("{", sem_blocos(html, "style", "script"), rel)

    def test_guias_publicados_estao_no_sitemap(self):
        sitemap = (ROOT / "docs" / "sitemap.xml").read_text(encoding="utf-8")
        self.assertIn("<loc>https://observatoriodetaxas.tec.br/guias/</loc>", sitemap)
        for s in SLUGS:
            self.assertIn(f"<loc>https://observatoriodetaxas.tec.br/guias/{s}/</loc>", sitemap)


class AncorasDasSecoes(unittest.TestCase):
    """Adoção parcial do article-01 do Refy (estudo do item 7 do mapa):
    os h2 de conteúdo dos guias ganham id âncora derivado do título, para
    séries, FAQs e calculadoras linkarem a seção exata. Sem sumário
    visível e sem JavaScript: a âncora é o substrato, e o template
    inteiro só volta à mesa num guia longo (gatilho no estudo)."""

    @classmethod
    def setUpClass(cls):
        cls.saida = build_guias.gerar()

    def test_slug_derivado_do_titulo(self):
        casos = {
            "1. Ache o índice e a data no contrato": "ache-o-indice-e-a-data-no-contrato",
            "2. Pegue o acumulado de 12 meses certo": "pegue-o-acumulado-de-12-meses-certo",
            "3. Faça a conta": "faca-a-conta",
            "E se o acumulado for negativo?": "e-se-o-acumulado-for-negativo",
            "Correção não é juros": "correcao-nao-e-juros",
            "De onde vêm os números": "de-onde-vem-os-numeros",
        }
        for titulo, esperado in casos.items():
            with self.subTest(titulo=titulo):
                self.assertEqual(build_guias._slug_secao(titulo), esperado)

    def test_ancorar_repetido_ganha_sufixo(self):
        corpo = "<h2>Qual usar</h2><p>x</p><h2>Qual usar</h2>"
        saida = build_guias.ancorar_secoes(corpo)
        self.assertIn('<h2 id="qual-usar">Qual usar</h2>', saida)
        self.assertIn('<h2 id="qual-usar-2">Qual usar</h2>', saida)

    def test_ids_travados_do_guia_do_aluguel(self):
        html = self.saida["guias/reajuste-de-aluguel/index.html"]
        for ancora in ("ache-o-indice-e-a-data-no-contrato",
                       "pegue-o-acumulado-de-12-meses-certo",
                       "faca-a-conta",
                       "igp-m-ou-ipca-quanto-muda",
                       "e-se-o-acumulado-for-negativo"):
            with self.subTest(ancora=ancora):
                self.assertIn(f'<h2 id="{ancora}">', html)

    def test_ids_travados_do_guia_do_acumulado(self):
        html = self.saida["guias/como-calcular-acumulado/index.html"]
        for ancora in ("exemplo-com-o-ipca",
                       "fator-e-acumulado-sao-a-mesma-informacao",
                       "por-que-o-observatorio-pode-diferir-do-numero-oficial-em-centesimos",
                       "acumulado-negativo",
                       "de-onde-vem-os-numeros"):
            with self.subTest(ancora=ancora):
                self.assertIn(f'<h2 id="{ancora}">', html)

    def test_todo_h2_de_conteudo_tem_id_e_os_ids_sao_unicos(self):
        for s in SLUGS:
            html = self.saida[f"guias/{s}/index.html"]
            with self.subTest(guia=s):
                self.assertNotIn("<h2>", html)
                ids = re.findall(r'<h2 id="([^"]+)">', html)
                # O h2 do FAQ (faq-t) já tinha id e continua lá; os de
                # conteúdo são os demais, sempre em slug puro.
                self.assertIn("faq-t", ids)
                conteudo = [i for i in ids if i != "faq-t"]
                self.assertGreaterEqual(len(conteudo), 4, s)
                self.assertEqual(len(ids), len(set(ids)), s)
                for ancora in conteudo:
                    self.assertRegex(ancora, r"^[a-z0-9]+(-[a-z0-9]+)*$")

    def test_hub_nao_ganha_ancora(self):
        # O hub não tem h2 de conteúdo: nada muda nele.
        self.assertNotIn("<h2", self.saida["guias/index.html"])


if __name__ == "__main__":
    unittest.main()
