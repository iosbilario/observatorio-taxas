"""Testes da conferência estática do site (scripts/verificar_site.py).

Um site mínimo num diretório temporário cobre cada tipo de quebra; um teste
final roda a conferência sobre o docs/ gerado, quando ele existe, do mesmo
jeito que o validate.yml e o deploy.yml rodam.
"""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import verificar_site as vs  # noqa: E402

SITEMAP = """<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
{urls}
</urlset>"""


def escrever(raiz: Path, rel: str, texto: str) -> None:
    alvo = raiz / rel
    alvo.parent.mkdir(parents=True, exist_ok=True)
    alvo.write_text(texto, encoding="utf-8")


def sitemap(*caminhos: str) -> str:
    return SITEMAP.format(urls="\n".join(
        f"  <url><loc>https://{vs.DOMINIO}{c}</loc></url>" for c in caminhos))


class SiteMinimo(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.raiz = Path(self._tmp.name)
        escrever(self.raiz, "index.html", """<!doctype html><html><head>
            <link rel="stylesheet" href="/estilo.css?v=abc">
            <link rel="preconnect" href="https://fonts.exemplo">
            <script src="app.js"></script></head><body>
            <a href="/indicadores/selic/#grafico">Selic</a>
            <a href="rebobinar.html">Rebobinar</a>
            <a href="#topo" id="topo">Topo</a>
            <a href="https://outro.site/x">fora</a>
            <a href="mailto:x@exemplo">mail</a>
            <img srcset="/img/a.png 1x, /img/a.png 2x" src="/img/a.png">
            </body></html>""")
        escrever(self.raiz, "indicadores/selic/index.html",
                 '<html><body><div id="grafico"></div><a href="../../">início</a></body></html>')
        escrever(self.raiz, "rebobinar.html", "<html><body>ok</body></html>")
        escrever(self.raiz, "estilo.css", "@font-face{src:url('/fonts/f.woff2')} .x{background:url(data:image/png;base64,AA)}")
        escrever(self.raiz, "fonts/f.woff2", "")
        escrever(self.raiz, "img/a.png", "")
        escrever(self.raiz, "app.js", 'fetch("/data/meta.json"); fetch("/data/" + codigo + "_history.json");')
        escrever(self.raiz, "data/meta.json", "{}")
        escrever(self.raiz, "sitemap.xml", sitemap("/", "/indicadores/selic/", "/rebobinar.html"))

    def tearDown(self):
        self._tmp.cleanup()

    def problemas(self):
        return vs.conferir(self.raiz)[0]

    def test_site_integro_passa(self):
        problemas, contagem = vs.conferir(self.raiz)
        self.assertEqual(problemas, [])
        self.assertEqual(contagem, {"sitemap": 3, "paginas": 3})

    def test_url_do_sitemap_sem_pagina(self):
        escrever(self.raiz, "sitemap.xml", sitemap("/", "/sumiu/"))
        self.assertEqual(self.problemas(), [f"sitemap: https://{vs.DOMINIO}/sumiu/ não existe no build"])

    def test_sitemap_com_url_repetida(self):
        escrever(self.raiz, "sitemap.xml", sitemap("/", "/"))
        self.assertIn(f"sitemap: URL repetida https://{vs.DOMINIO}/", self.problemas())

    def test_link_interno_quebrado(self):
        escrever(self.raiz, "rebobinar.html", '<a href="/var.html">VAR</a>')
        self.assertEqual(self.problemas(), ["rebobinar.html: <a> aponta para /var.html, que não existe"])

    def test_link_absoluto_do_proprio_dominio_quebrado(self):
        escrever(self.raiz, "rebobinar.html", f'<a href="https://{vs.DOMINIO}/nada/">x</a>')
        self.assertEqual(len(self.problemas()), 1)

    def test_ancora_que_nao_existe(self):
        escrever(self.raiz, "rebobinar.html", '<a href="/indicadores/selic/#tabela">x</a>')
        self.assertEqual(self.problemas(),
                         ["rebobinar.html: âncora /indicadores/selic/#tabela não existe em indicadores/selic/index.html"])

    def test_asset_quebrado(self):
        (self.raiz / "img/a.png").unlink()
        self.assertTrue(all("img/a.png" in p for p in self.problemas()))
        self.assertEqual(len(self.problemas()), 3)  # src e os dois do srcset

    def test_url_de_css_quebrada(self):
        (self.raiz / "fonts/f.woff2").unlink()
        self.assertEqual(self.problemas(), ["estilo.css: url(/fonts/f.woff2) não existe"])

    def test_arquivo_de_data_citado_no_js(self):
        (self.raiz / "data/meta.json").unlink()
        self.assertEqual(self.problemas(), ["app.js: busca /data/meta.json, que não existe"])

    def test_caminho_que_sobe_da_raiz_nao_passa(self):
        escrever(self.raiz, "rebobinar.html", '<a href="/../../etc/passwd">x</a>')
        self.assertEqual(len(self.problemas()), 1)

    def test_main_sai_com_1_quando_ha_problema(self):
        (self.raiz / "rebobinar.html").unlink()
        self.assertEqual(vs.main(["--raiz", str(self.raiz)]), 1)

    def test_main_sem_build(self):
        self.assertEqual(vs.main(["--raiz", str(self.raiz / "nada")]), 1)


@unittest.skipUnless((ROOT / "docs" / "sitemap.xml").is_file(), "docs/ não gerado")
class SiteGerado(unittest.TestCase):
    def test_build_sem_link_quebrado(self):
        problemas, contagem = vs.conferir(ROOT / "docs")
        self.assertEqual(problemas, [], "\n".join(problemas[:50]))
        self.assertGreater(contagem["sitemap"], 1000)


if __name__ == "__main__":
    unittest.main()
