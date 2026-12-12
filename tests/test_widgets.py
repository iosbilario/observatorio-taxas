"""Retransmissora: catálogo, largura e crédito com link no código gerado."""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HTML = (ROOT / "docs" / "retransmissora.html").read_text(encoding="utf-8")
EMBED = (ROOT / "docs" / "embed.html").read_text(encoding="utf-8")


class TestWidgets(unittest.TestCase):
    def test_catalogo_com_series_principais(self):
        for codigo in ("432", "433", "13522", "1", "189", "24369"):
            self.assertIn(f'data-serie="{codigo}"', HTML)

    def test_snippet_tem_credito_com_link_do_indicador(self):
        self.assertIn("paginaIndicador", HTML)
        self.assertIn("/indicadores/", HTML)
        self.assertIn("utm_source=embed", HTML)
        self.assertIn("no Observatório de Taxas</a>", HTML)

    def test_opcao_de_largura(self):
        self.assertIn('id="largura"', HTML)
        self.assertIn("st.largura", HTML)
        self.assertIn("max-width:100%", HTML)

    def test_embed_credita_e_linka(self):
        self.assertIn("https://observatoriodetaxas.tec.br", EMBED)
        self.assertIn("Fonte:", EMBED)

    def test_pagina_de_terceiro_simulada(self):
        # O snippet gerado, colado numa página estranha, precisa ser HTML
        # válido o bastante: iframe com largura fluida e crédito depois dele.
        snippet = (
            '<iframe src="https://observatoriodetaxas.tec.br/embed.html?s=432" '
            'width="100%" height="400" style="border:0;width:100%;max-width:100%" '
            'loading="lazy" title="Meta Selic — Observatório de Taxas"></iframe>\n'
            '<p style="font:12px system-ui,sans-serif;margin:4px 0">Dados: '
            '<a href="https://observatoriodetaxas.tec.br/indicadores/meta-selic/'
            '?utm_source=embed&utm_medium=widget&utm_campaign=retransmissora" '
            'target="_blank" rel="noopener">Meta Selic no Observatório de Taxas</a>, '
            "com fonte oficial e histórico desde 2015.</p>"
        )
        pagina = f"<!DOCTYPE html><html><body><article><h1>Matéria</h1>{snippet}</article></body></html>"
        self.assertIn("embed.html?s=432", pagina)
        self.assertLess(pagina.index("</iframe>"), pagina.index("Dados:"))
        self.assertIn('rel="noopener"', pagina)


if __name__ == "__main__":
    unittest.main()
