"""Item 7 do mapa de ajustes com o Refy, parte B: o padrão Callout nos
avisos metodológicos, na adoção parcial do estudo.

A família Callout (@refy-design/web 1.45.1, especificação lida pelo MCP
do Refy) entra como padrão estático em docs/callout.css, com dois tons
apenas: note (metodologia e proveniência) e warn (a ressalva que protege
o leitor). Sem dismissible, sem action e sem os tons success, danger e
upsell. Duas formas, um contrato:

- o componente emitido, .callout.callout-warn com título e role="note",
  na ressalva das páginas de juros por banco (build_juros.py), que era
  um parágrafo comum dentro de um cartão comum;
- o gancho .aviso que já existia no HTML de calculadoras, PTAX,
  calendário e afins e não tinha regra em nenhuma folha do site: nasce
  note pelo CSS, e as ressalvas das calculadoras ganham a classe warn e
  o role="note" no gerador.

Quem liga a folha é o garante_callout de scripts/sync_nav.py, pela
presença do aviso na página, nunca por lista de caminhos. A 404 é a
exceção registrada: página manual, com o único .aviso sendo uma região
de status oculta com estilo próprio deliberado.

Fora do recorte, por decisão do estudo: séries e combustíveis mantêm as
notas em texto apagado, e notícias e guias mantêm as ressalvas em prosa.

    python -m unittest tests.test_refy_callout -v
"""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
sys.path.insert(0, str(ROOT / "scripts"))

import sync_nav  # noqa: E402


class TestFolha(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        bruto = (DOCS / "callout.css").read_text(encoding="utf-8")
        # Sem os comentários: o que conta é a regra, não a prosa que
        # registra o recorte (e cita os tons recusados de propósito).
        cls.css = re.sub(r"/\*.*?\*/", "", bruto, flags=re.S)

    def test_contrato_dos_dois_tons(self):
        for trecho in (".callout", ".callout-warn", ".callout-titulo",
                       ".aviso", ".aviso.warn"):
            with self.subTest(trecho=trecho):
                self.assertIn(trecho, self.css)

    def test_tons_fora_do_recorte_nao_existem(self):
        for proibido in ("dismiss", "success", "danger", "upsell",
                         ".callout-info"):
            with self.subTest(proibido=proibido):
                self.assertNotIn(proibido, self.css)

    def test_cores_vem_dos_tokens_do_tema(self):
        for token in ("var(--papel)", "var(--papel-70)", "var(--linha)",
                      "var(--carimbo)"):
            with self.subTest(token=token):
                self.assertIn(token, self.css)


class TestGaranteCallout(unittest.TestCase):

    def test_pagina_com_aviso_ganha_a_folha(self):
        html = ('<html><head><title>x</title></head>'
                '<body><p class="aviso">nota</p></body></html>')
        saida = sync_nav.garante_callout(html, "ptax/index.html", "../")
        self.assertIn('<link rel="stylesheet" href="../callout.css" />', saida)

    def test_pagina_com_componente_ganha_a_folha(self):
        html = ('<html><head><title>x</title></head><body>'
                '<div class="callout callout-warn" role="note">'
                "<p>ressalva</p></div></body></html>")
        saida = sync_nav.garante_callout(html, "taxas-de-juros/index.html", "../")
        self.assertIn("callout.css", saida)

    def test_idempotente(self):
        html = ('<html><head><title>x</title></head>'
                '<body><p class="aviso">nota</p></body></html>')
        uma = sync_nav.garante_callout(html, "ptax/index.html", "../")
        self.assertEqual(sync_nav.garante_callout(uma, "ptax/index.html", "../"), uma)
        self.assertEqual(uma.count("callout.css"), 1)

    def test_pagina_sem_aviso_nao_ganha_a_folha(self):
        html = ('<html><head><title>x</title></head>'
                '<body><p>texto comum</p></body></html>')
        self.assertEqual(sync_nav.garante_callout(html, "sobre/index.html", "../"), html)

    def test_404_fica_de_fora(self):
        html = ('<html><head><title>x</title></head><body>'
                '<div class="aviso" id="versao-indisponivel" hidden role="status">'
                "</div></body></html>")
        self.assertEqual(sync_nav.garante_callout(html, "404.html", ""), html)


class TestJurosPublicado(unittest.TestCase):
    """A ressalva das 30 páginas de juros (índice + 29 modalidades) no
    componente, com o texto de sempre."""

    def test_todas_as_paginas_de_juros_com_o_componente(self):
        paginas = sorted((DOCS / "taxas-de-juros").rglob("index.html"))
        self.assertEqual(len(paginas), 30)
        for caminho in paginas:
            html = caminho.read_text(encoding="utf-8")
            with self.subTest(pagina=str(caminho.relative_to(DOCS))):
                self.assertIn('<div class="callout callout-warn" role="note">', html)
                self.assertIn('<p class="callout-titulo">Antes de ler a tabela</p>', html)
                self.assertIn("ela não é oferta nem cotação", html)
                self.assertIn("O Observatório não recomenda instituição nem "
                              "operação de crédito.", html)
                self.assertIn("callout.css", html)


class TestAvisosPublicados(unittest.TestCase):
    """Varredura do docs/ commitado: toda página com .aviso (fora a 404)
    liga a folha, e as ressalvas das calculadoras estão em warn."""

    def test_toda_pagina_com_aviso_liga_a_folha(self):
        ignoradas = {"embed.html", "embed-correcao.html", "embed-indice.html",
                     "admin/index.html", "404.html"}
        com_aviso = []
        for caminho in sorted(DOCS.rglob("*.html")):
            rel = caminho.relative_to(DOCS).as_posix()
            if rel in ignoradas:
                continue
            html = caminho.read_text(encoding="utf-8")
            if 'class="aviso"' in html or 'class="callout' in html:
                com_aviso.append(rel)
                with self.subTest(pagina=rel):
                    self.assertIn("callout.css", html)
        # O inventário do estudo: 81 avisos em 60 páginas; sem a 404,
        # 59 páginas ligadas, no mínimo as famílias contadas lá.
        self.assertGreaterEqual(len(com_aviso), 59)

    def test_ressalvas_das_calculadoras_em_warn(self):
        esperadas = {
            "comparador-renda-fixa/index.html":
                "Não é consultoria fiscal\nnem recomendação de investimento.",
            "darf-em-atraso/index.html":
                "O cálculo oficial é o do Sicalc, da Receita Federal",
            "emprestimos-e-financiamentos/index.html":
                "Não é oferta\nde crédito, não é análise de crédito",
            "preco-medio/index.html":
                "A apuração oficial de renda variável é o ReVar, da Receita Federal com a B3.",
            "calculadoras/index.html":
                "e não\nconsultoria fiscal nem apuração oficial.",
        }
        for rel, trecho in esperadas.items():
            html = (DOCS / rel).read_text(encoding="utf-8")
            with self.subTest(pagina=rel):
                self.assertIn('<p class="aviso warn" role="note">', html)
                self.assertIn(trecho, html)
        # São exatamente as cinco ressalvas marcadas no gerador.
        total = 0
        for caminho in DOCS.rglob("*.html"):
            total += caminho.read_text(encoding="utf-8").count('class="aviso warn"')
        self.assertEqual(total, 5)


if __name__ == "__main__":
    unittest.main()
