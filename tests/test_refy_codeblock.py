"""CodeBlock do Refy no site estático (Mapa 2, item opcional).

    python -m unittest tests.test_refy_codeblock -v

A família CodeBlock (@refy-design/web 1.51.0) é o bloco de código que
as pessoas copiam: moldura própria, rótulo do que é o trecho e botão
de copiar, com a cópia do conteúdo original (quebras de linha
incluídas) e a confirmação pelo Toast da casa. O porte é estático:
docs/codeblock.css com os tokens do Tema Vidro, ligada pelo sync_nav
só nas páginas que têm o bloco, e a cópia fiel (data-copiar-fiel) na
rotina genérica do docs/toast.js — nenhuma página ganha script novo.

Entraram no padrão: o endereço do servidor em /mcp/ (PT e EN), o
trecho de incorporação da Retransmissora e o da seção dela na home.
Ficaram de fora, pelo critério do que é exemplo para copiar: os
trechos do Swagger UI em /api/ (gerados pelo pacote de terceiros na
hora, com a confirmação já delegada ao Toast pelo api.js), a saída
do Rebobinador (resultado ilustrativo, não código), o <code> dentro
de frase (a alternativa que a própria família indica) e os campos
de cópia que não são código (o Pix do Apoie, os links das páginas).
"""

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
sys.path.insert(0, str(ROOT / "scripts"))


def ler(rel: str) -> str:
    return (DOCS / rel).read_text(encoding="utf-8")


class TestFolhaEComportamento(unittest.TestCase):
    def test_folha_do_padrao_existe_com_tokens(self):
        css = ler("codeblock.css")
        for classe in (".codeblock {", ".codeblock-topo", ".codeblock-rotulo",
                       ".codeblock-copiar", ".codeblock-pre",
                       ".codeblock-quebra .codeblock-pre"):
            self.assertIn(classe, css)
        self.assertIn("var(--line", css)
        self.assertIn("var(--surface-2", css)
        self.assertIn(".codeblock-copiar:focus-visible", css)

    def test_toast_copia_fiel(self):
        js = ler("toast.js")
        self.assertIn("data-copiar-fiel", js)
        # A cópia fiel preserva as quebras; a limpeza antiga continua
        # para quem não pede fidelidade.
        self.assertIn('replace(/^\\n+|\\n+$/g, "")', js)
        self.assertIn('replace(/\\s+/g, " ")', js)

    def test_sync_nav_liga_a_folha_so_onde_tem_bloco(self):
        import sync_nav
        com = ('<html><head></head><body>'
               '<div class="codeblock"></div></body></html>')
        saida = sync_nav.garante_codeblock(com, "mcp/index.html", "../")
        self.assertIn('href="../codeblock.css"', saida)
        self.assertEqual(sync_nav.garante_codeblock(saida, "mcp/index.html", "../"), saida)
        sem = '<html><head></head><body><p>sem bloco</p></body></html>'
        self.assertEqual(sync_nav.garante_codeblock(sem, "sobre/index.html", "../"), sem)

    def test_bancada_do_codeblock(self):
        r = subprocess.run(
            ["node", str(ROOT / "tests" / "codeblock_harness.js"),
             str(DOCS / "toast.js")],
            capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("FALHA", r.stdout)


class TestSuperficies(unittest.TestCase):
    def test_mcp_pt_no_padrao(self):
        html = ler("mcp/index.html")
        self.assertIn('<div class="codeblock">', html)
        self.assertIn('<span class="codeblock-rotulo">Endereço do servidor</span>', html)
        self.assertIn('data-copiar-alvo="cb-endereco"', html)
        self.assertIn('data-copiar-fiel', html)
        self.assertIn('aria-label="Copiar o endereço do servidor"', html)
        self.assertIn('<code id="cb-endereco">https://observatorio-taxas-mcp.onrender.com/mcp</code>', html)
        self.assertIn("codeblock.css", html)

    def test_mcp_en_no_padrao(self):
        html = ler("en/mcp/index.html")
        self.assertIn('<div class="codeblock">', html)
        self.assertIn('<span class="codeblock-rotulo">Server address</span>', html)
        self.assertIn('aria-label="Copy the server address"', html)
        self.assertIn('data-copiar-sucesso="Address copied."', html)
        self.assertIn('<code id="cb-endereco">https://observatorio-taxas-mcp.onrender.com/mcp</code>', html)
        self.assertIn("codeblock.css", html)
        # O gerador produz o mesmo bloco: nada de markup só no HTML.
        fonte = (ROOT / "scripts" / "build_en.py").read_text(encoding="utf-8")
        self.assertIn('<span class="codeblock-rotulo">Server address</span>', fonte)

    def test_retransmissora_no_padrao(self):
        html = ler("retransmissora.html")
        self.assertIn('<div class="codeblock codeblock-quebra">', html)
        self.assertIn('<span class="codeblock-rotulo">HTML</span>', html)
        self.assertIn('<button class="codeblock-copiar" id="copySnippet"', html)
        self.assertIn('<pre class="codeblock-pre snippet" id="snippet"></pre>', html)
        # A cópia continua a da página (o trecho é dinâmico), pelo Toast.
        self.assertIn("ObservatorioToast.copiar(", html)
        # O botão de copiar o link não é código: fica fora do bloco.
        self.assertIn('<button class="copiar ghost" id="copyUrl"', html)
        self.assertIn("codeblock.css", html)

    def test_home_no_padrao(self):
        html = ler("index.html")
        self.assertIn('<div class="codeblock codeblock-quebra">', html)
        self.assertIn('data-copiar-alvo="snip-codigo"', html)
        self.assertIn('data-copiar-fiel', html)
        self.assertIn('aria-label="Copiar o código para incorporar o gráfico"', html)
        self.assertIn('<code id="snip-codigo">', html)
        # O carrossel escreve no <code> do bloco, não no <pre> inteiro:
        # é o texto dele que o botão copia, troca de série incluída.
        self.assertIn('raiz.querySelector("pre.snip code")', html)
        self.assertIn("codigo.textContent", html)
        self.assertIn("codeblock.css", html)

    def test_fora_do_padrao_por_criterio(self):
        # A saída do Rebobinador é resultado ilustrativo, não código
        # para copiar: nenhum bloco do padrão na página.
        self.assertNotIn('class="codeblock"', ler("rebobinar.html"))
        # /api/ é o Swagger UI (pacote de terceiros): os trechos nascem
        # dele na hora, e a confirmação dos botões dele já é o Toast,
        # por delegação no api.js, sem tocar no pacote.
        self.assertNotIn('class="codeblock"', ler("api/index.html"))
        api_js = ler("api/api.js")
        self.assertIn(".copy-to-clipboard", api_js)
        self.assertIn("ObservatorioToast", api_js)
        # A /imprensa/ descreve os embeds e aponta para a
        # Retransmissora; não mostra trecho copiável próprio.
        self.assertNotIn('class="codeblock"', ler("imprensa/index.html"))


if __name__ == "__main__":
    unittest.main()
