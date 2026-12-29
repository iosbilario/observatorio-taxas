"""Testes da página /imprensa/ (mesa de dados para jornalistas).

    python -m unittest tests.test_imprensa -v

A página é a vitrine da mesa de dados aprovada em 29/12/2026: o pacote dos
dias de divulgação, os gráficos incorporáveis com a linha de crédito, o
dataset aberto com DOI e o contato. Sem espelho em inglês, como as demais
páginas institucionais fora do núcleo bilíngue (/sobre/, /selos/, /apoie/).
"""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import nucleo_en  # noqa: E402
import seo_audit  # noqa: E402

DOCS = ROOT / "docs"
PAGINA = DOCS / "imprensa" / "index.html"
URL = "https://observatoriodetaxas.tec.br/imprensa/"


def html() -> str:
    return PAGINA.read_text(encoding="utf-8")


def artigo() -> str:
    return html().split("<article>")[1].split("</article>")[0]


def amostra() -> str:
    """A seção de amostra do pacote (cartão com aria-labelledby="amostra-t")."""
    corpo = artigo()
    inicio = corpo.index('aria-labelledby="amostra-t"')
    return corpo[inicio:corpo.index("</section>", inicio)]


class TestPaginaImprensa(unittest.TestCase):
    def test_metadados_e_canonical(self):
        pg = seo_audit.analisar_pagina(PAGINA, DOCS)
        self.assertEqual(pg["canonicals"], [URL])
        self.assertEqual(pg["og_url"], URL)
        self.assertEqual(pg["h1"], ["Imprensa"])
        self.assertTrue(pg["indexavel"])
        self.assertIn("Imprensa", pg["title"])

    def test_no_sitemap_e_ligada_pelo_rodape(self):
        locs = [u["loc"] for u in seo_audit.sitemap_urls(DOCS)]
        self.assertIn(URL, locs)
        for rel in ("index.html", "sobre/index.html", "selos/index.html",
                    "dados/index.html", "reajuste/index.html"):
            pg = seo_audit.analisar_pagina(DOCS / rel, DOCS)
            self.assertIn(URL, seo_audit.links_internos(pg), rel)
            self.assertIn(">Imprensa</a>", (DOCS / rel).read_text(encoding="utf-8"), rel)

    def test_rodape_en_aponta_para_a_pagina_pt(self):
        pg = seo_audit.analisar_pagina(DOCS / "en" / "index.html", DOCS)
        self.assertIn(URL, seo_audit.links_internos(pg))
        self.assertIn("Press (in Portuguese)",
                      (DOCS / "en" / "index.html").read_text(encoding="utf-8"))

    def test_sem_espelho_en_como_as_institucionais(self):
        self.assertFalse((DOCS / "en" / "imprensa").exists())
        self.assertFalse((DOCS / "en" / "press").exists())
        self.assertNotIn("imprensa/", nucleo_en.PAGINAS_NUCLEO)

    def test_pacote_dos_dias_de_divulgacao(self):
        corpo = artigo()
        for termo in ("IPCA", "Copom", "Selic", "PNAD Contínua", "IGP-M",
                      "série histórica completa", "linha de crédito"):
            self.assertIn(termo, corpo)

    def test_embeds_e_linha_de_credito(self):
        corpo = artigo()
        self.assertIn('href="../retransmissora.html"', corpo)
        self.assertIn('href="../embed-correcao.html"', corpo)
        self.assertIn('href="../correcao/"', corpo)
        self.assertIn("com fonte oficial e histórico desde 2015", corpo)
        self.assertIn("manter a linha de crédito", corpo)

    def test_dados_abertos_com_dois_verificados(self):
        corpo = artigo()
        self.assertIn('href="../dados/"', corpo)
        self.assertIn("https://doi.org/10.5281/zenodo.25758473", corpo)
        self.assertIn("10.6084/m9.figshare.35510752", corpo)
        self.assertIn("10.6084/m9.figshare.c.8945494", corpo)
        self.assertIn("https://www.kaggle.com/datasets/iosbilario/observatorio-de-taxas", corpo)
        self.assertIn("https://huggingface.co/datasets/iosbilario/observatorio-de-taxas", corpo)
        # Mendeley segue em moderação, com DOI inativo: fora da página.
        self.assertNotIn("10.17632", corpo)
        self.assertNotIn("mendeley", corpo.lower())

    def test_como_citar_e_contato(self):
        corpo = artigo()
        self.assertIn("Fonte: Observatório de Taxas (observatoriodetaxas.tec.br)", corpo)
        self.assertIn('href="mailto:leandro.data.eng@gmail.com"', corpo)
        self.assertIn("leandro.data.eng@gmail.com", corpo)

    def test_amostra_do_pacote_com_a_divulgacao_de_hoje(self):
        # Amostra datada e real (IGP-M de dezembro de 2026, FGV IBRE,
        # conferido na série 189 do SGS): é um retrato da divulgação do
        # dia em que a seção entrou, não uma promessa de atualização.
        sec = amostra()
        self.assertIn("Amostra: o pacote do IGP-M de hoje, 29 de dezembro de 2026", sec)
        self.assertIn("chega por e-mail a quem está na lista da mesa de dados", sec)
        for termo in ("+0,43%", "1,24%", "6,73%", "FGV IBRE", "série 189"):
            self.assertIn(termo, sec)

    def test_amostra_traz_o_grafico_vivo_e_a_linha_de_credito(self):
        # O gráfico é o embed de verdade (embed.html da série 189, no
        # padrão das páginas de indicador, com data-segue-tema), e a
        # linha de crédito é a que a Retransmissora gera para a série.
        sec = amostra()
        self.assertIn('<iframe data-segue-tema src="/embed.html?s=189&amp;tema=claro&amp;h=320"', sec)
        self.assertIn('title="IGP-M, variação mensal: gráfico dos últimos 24 meses"', sec)
        self.assertIn('href="../indicadores/igp-m/"', sec)
        self.assertIn("IGP-M no Observatório de Taxas</a>, com fonte oficial e histórico desde 2015", sec)
        self.assertIn('href="../noticias/igp-m-dezembro-2026-fecha-ano-6-73-por-cento/"', sec)

    def test_voz_do_projeto(self):
        corpo = artigo()
        self.assertNotIn("—", corpo)
        self.assertNotRegex(corpo.lower(), r"\bciclo\b")


if __name__ == "__main__":
    unittest.main()
